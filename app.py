"""Control de llaves. Versión de prueba 0.3; sin dependencias de servicios externos."""
import csv
import functools
import io
import json
import os
import re
from pathlib import Path
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timezone, timedelta

from flask import Flask, abort, flash, g, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from validation import DOCUMENT_LABELS, login_key, validate_document, validate_phone


SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT OR IGNORE INTO meta VALUES ('schema_version', '1');
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL, username TEXT NOT NULL COLLATE NOCASE UNIQUE,
 password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','staff')),
 active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), auth_version INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS properties (
 id INTEGER PRIMARY KEY, position INTEGER NOT NULL CHECK(position BETWEEN 1 AND 99999),
 address TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL, archived_at TEXT, archive_reason TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL DEFAULT 1);
CREATE UNIQUE INDEX IF NOT EXISTS active_position ON properties(position) WHERE active=1;
CREATE TABLE IF NOT EXISTS key_sets (
 id INTEGER PRIMARY KEY, property_id INTEGER NOT NULL REFERENCES properties(id),
 label TEXT NOT NULL, pieces INTEGER CHECK(pieces IS NULL OR pieces BETWEEN 1 AND 100),
 notes TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1,
 UNIQUE(property_id,label));
CREATE TABLE IF NOT EXISTS loans (
 id INTEGER PRIMARY KEY, set_id INTEGER NOT NULL REFERENCES key_sets(id),
 borrower TEXT NOT NULL, document TEXT NOT NULL, phone TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '',
 document_type TEXT NOT NULL DEFAULT 'LEGACY', phone_country TEXT NOT NULL DEFAULT 'LEGACY',
 out_by INTEGER NOT NULL REFERENCES users(id), out_at TEXT NOT NULL,
 position_snapshot INTEGER NOT NULL, address_snapshot TEXT NOT NULL, set_snapshot TEXT NOT NULL,
 pieces_snapshot INTEGER, return_by INTEGER REFERENCES users(id), returned_at TEXT,
 return_notes TEXT NOT NULL DEFAULT '',
 CHECK((returned_at IS NULL AND return_by IS NULL) OR (returned_at IS NOT NULL AND return_by IS NOT NULL)));
CREATE UNIQUE INDEX IF NOT EXISTS one_open_loan_per_set ON loans(set_id) WHERE returned_at IS NULL;
CREATE INDEX IF NOT EXISTS history_date ON loans(out_at);
CREATE TABLE IF NOT EXISTS audit (
 id INTEGER PRIMARY KEY, actor INTEGER REFERENCES users(id), action TEXT NOT NULL,
 detail TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_failures (bucket TEXT NOT NULL, at REAL NOT NULL);
CREATE INDEX IF NOT EXISTS login_failure_time ON login_failures(at);
CREATE TRIGGER IF NOT EXISTS keep_loan_history BEFORE DELETE ON loans BEGIN
 SELECT RAISE(ABORT,'El historial no se puede borrar'); END;
CREATE TRIGGER IF NOT EXISTS keep_loan_identity BEFORE UPDATE ON loans
 WHEN NEW.set_id IS NOT OLD.set_id OR NEW.borrower IS NOT OLD.borrower
 OR NEW.document IS NOT OLD.document OR NEW.phone IS NOT OLD.phone
 OR NEW.notes IS NOT OLD.notes OR NEW.out_by IS NOT OLD.out_by OR NEW.out_at IS NOT OLD.out_at
 OR NEW.document_type IS NOT OLD.document_type OR NEW.phone_country IS NOT OLD.phone_country
 OR NEW.position_snapshot IS NOT OLD.position_snapshot OR NEW.address_snapshot IS NOT OLD.address_snapshot
 OR NEW.set_snapshot IS NOT OLD.set_snapshot OR NEW.pieces_snapshot IS NOT OLD.pieces_snapshot
 OR OLD.returned_at IS NOT NULL
 BEGIN SELECT RAISE(ABORT,'El movimiento original es inalterable'); END;
CREATE TRIGGER IF NOT EXISTS keep_audit_delete BEFORE DELETE ON audit BEGIN
 SELECT RAISE(ABORT,'La auditoría no se puede borrar'); END;
CREATE TRIGGER IF NOT EXISTS keep_audit_update BEFORE UPDATE ON audit BEGIN
 SELECT RAISE(ABORT,'La auditoría no se puede modificar'); END;
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def connect(path):
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('PRAGMA busy_timeout=10000')
    return conn


def backup_database(path, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / ('llaves-' + datetime.now().strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(3) + '.sqlite3')
    with connect(path) as source, sqlite3.connect(target) as dest:
        source.backup(dest)
    return target


def create_app(data_dir=None, demo=False, testing=False):
    app = Flask(__name__)
    directory = Path(data_dir or Path(__file__).parent / 'data' / ('demo' if demo else 'real')).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    secret_path = directory / 'session.key'
    try:
        fd = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        pass
    else:
        with os.fdopen(fd, 'w') as file:
            file.write(secrets.token_hex(32))
    app.config.update(SECRET_KEY=secret_path.read_text(), DB_PATH=directory / 'llaves.sqlite3',
                      DATA_DIR=directory, DEMO=demo, TESTING=testing,
                      MAX_CONTENT_LENGTH=32768, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE='Strict', PERMANENT_SESSION_LIFETIME=timedelta(days=30),
                      SESSION_REFRESH_EACH_REQUEST=False)
    if app.config['DB_PATH'].is_file():
        with connect(app.config['DB_PATH']) as previous:
            meta=previous.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        if meta and int(meta[0])<2:
            backup_database(app.config['DB_PATH'],directory/'backups')
    with connect(app.config['DB_PATH']) as conn:
        conn.executescript(SCHEMA)
        conn.execute('BEGIN IMMEDIATE')
        columns={row['name'] for row in conn.execute('PRAGMA table_info(loans)')}
        for column in ('document_type','phone_country'):
            if column not in columns:
                conn.execute(f"ALTER TABLE loans ADD COLUMN {column} TEXT NOT NULL DEFAULT 'LEGACY'")
        conn.execute('DROP TRIGGER IF EXISTS keep_loan_identity')
        identity='CREATE TRIGGER IF NOT EXISTS keep_loan_identity'+SCHEMA.split('CREATE TRIGGER IF NOT EXISTS keep_loan_identity',1)[1].split('CREATE TRIGGER IF NOT EXISTS keep_audit_delete',1)[0]
        conn.execute(identity)
        conn.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
        marker = conn.execute("SELECT value FROM meta WHERE key='mode'").fetchone()
        expected = 'demo' if demo else 'real'
        if marker and marker['value'] != expected:
            raise RuntimeError('La carpeta corresponde a otro modo. Use carpetas separadas para prueba y real.')
        conn.execute('INSERT OR IGNORE INTO meta VALUES (?,?)', ('mode', expected))
        if demo and not conn.execute("SELECT 1 FROM meta WHERE key='demo_seeded'").fetchone():
            samples = [(1, 'Av. del Parque 1240', [5], 'Portón y puerta principal.'),
                       (7, 'Calle Los Ceibos 580', [3, 3], 'Dos juegos completos.'),
                       (15, 'Pasaje del Sol 230 · Apto. 2', [2], ''),
                       (24, 'Av. de las Flores 910', [4, 4], ''),
                       (32, 'Calle del Molino 460', [1], 'Acceso por entrada lateral.'),
                       (48, 'Bulevar del Lago 1850', [6], '')]
            for position, address, quantities, notes in samples:
                pid = conn.execute('INSERT INTO properties(position,address,notes,created_at) VALUES (?,?,?,?)',
                                   (position, address, notes, now())).lastrowid
                for index, pieces in enumerate(quantities, 1):
                    conn.execute('INSERT INTO key_sets(property_id,label,pieces) VALUES (?,?,?)',
                                 (pid, f'Juego {index}', pieces))
            conn.execute("INSERT INTO meta VALUES ('demo_seeded','1')")

    def db():
        if 'db' not in g:
            g.db = connect(app.config['DB_PATH'])
        return g.db

    @app.teardown_appcontext
    def close_db(error=None):
        conn = g.pop('db', None)
        if conn is not None:
            conn.close()

    def audit(action, detail):
        db().execute('INSERT INTO audit(actor,action,detail,at) VALUES (?,?,?,?)',
                     (g.user['id'] if g.user else None, action, detail, now()))

    def unique_name(name,exclude=None):
        if any(login_key(row['name'])==login_key(name) and row['id']!=exclude
               for row in db().execute('SELECT id,name FROM users')):
            raise ValueError('Ese nombre ya está en uso. Agregá el apellido para diferenciarlo.')

    def start_session(record):
        remember=request.form.get('recordar')=='1'
        session.clear()
        session.update(uid=record['id'],auth_version=record['auth_version'],csrf=secrets.token_urlsafe(32),
                       expires_at=time.time()+(30*86400 if remember else 8*3600),remember=remember)
        session.permanent=remember

    def text(name, maximum=250, required=False):
        value = request.form.get(name, '').strip()
        if len(value) > maximum or (required and not value):
            raise ValueError(f'Revise el campo «{name}».')
        return value

    def number(name, minimum=1, maximum=99999, optional=False):
        value = request.form.get(name, '').strip()
        if not value and optional:
            return None
        try:
            result = int(value)
        except ValueError:
            raise ValueError('Complete los números con valores enteros.')
        if not minimum <= result <= maximum:
            raise ValueError(f'El valor debe estar entre {minimum} y {maximum}.')
        return result

    def protected(admin=False):
        def decorator(fn):
            @functools.wraps(fn)
            def wrapped(*args, **kwargs):
                if not g.user:
                    return redirect(url_for('login'))
                if admin and g.user['role'] != 'admin':
                    abort(403)
                return fn(*args, **kwargs)
            return wrapped
        return decorator

    @app.before_request
    def prepare():
        g.user = None
        if session.get('uid'):
            g.user = db().execute('SELECT id,name,username,role,auth_version FROM users WHERE id=? AND active=1',
                                  (session['uid'],)).fetchone()
            if g.user and g.user['auth_version'] != session.get('auth_version',1):
                g.user = None
            if session.get('expires_at',time.time()+1)<time.time():
                g.user=None
            if not g.user:
                session.clear()
        session.setdefault('csrf', secrets.token_urlsafe(32))
        if request.method == 'POST' and not secrets.compare_digest(session['csrf'], request.form.get('csrf', '')):
            abort(400, 'La sesión del formulario venció. Recargue la página e intente otra vez.')

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        if not request.path.startswith('/static/'):
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.context_processor
    def context():
        return dict(user=g.user, demo=demo, csrf=session.get('csrf'),form=request.form,document_labels=DOCUMENT_LABELS)

    @app.template_filter('date')
    def date_filter(value):
        if not value:
            return '—'
        # Uruguay mantiene UTC-3; los datos se guardan en UTC.
        return datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=-3))).strftime('%d/%m/%Y · %H:%M')

    @app.errorhandler(ValueError)
    def validation_error(error):
        db().rollback()
        return render_template('error.html', message=str(error), title='Revise los datos'), 400

    @app.errorhandler(sqlite3.IntegrityError)
    def conflict(error):
        db().rollback()
        detail=str(error)
        if 'properties.position' in detail:
            message='Ese número ya está ocupado. Elegí otro o usá Mover.'
        elif 'users.username' in detail:
            message='Ese nombre ya está en uso. Probá con nombre y apellido.'
        elif 'key_sets.property_id' in detail:
            message='Ya hay un juego con ese nombre.'
        elif 'loans.set_id' in detail:
            message='Esa llave ya está prestada. Actualizá el tablero.'
        else:
            message='No se pudo guardar. Actualizá la página e intentá de nuevo.'
        return render_template('error.html', message=message, title='No se pudo guardar'), 409

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(409)
    @app.errorhandler(413)
    @app.errorhandler(429)
    def http_error(error):
        messages = {403: 'Su usuario no tiene permiso para esta acción.', 404: 'No encontramos ese registro.',
                    409: 'El registro cambió o ya se completó esta operación. Vuelva a consultarlo.',
                    413: 'El formulario supera el tamaño permitido.', 429: 'Hubo varios intentos fallidos. Espere 15 minutos.'}
        return render_template('error.html', message=messages.get(error.code, str(error.description)), title='No se pudo completar'), error.code

    @app.route('/setup', methods=['GET','POST'])
    def setup():
        if db().execute('SELECT 1 FROM users LIMIT 1').fetchone():
            return redirect(url_for('login'))
        if request.remote_addr not in ('127.0.0.1','::1'):
            abort(403)
        if request.method == 'POST':
            name=' '.join(text('nombre',80,True).split())
            password = text('contrasena', 200, True)
            if len(password) < 10:
                raise ValueError('La contraseña debe tener al menos 10 caracteres.')
            password_hash = generate_password_hash(password, method='scrypt:16384:8:1')
            db().execute('BEGIN IMMEDIATE')
            if db().execute('SELECT 1 FROM users LIMIT 1').fetchone():
                abort(409)
            uid = db().execute('INSERT INTO users(name,username,password_hash,role) VALUES (?,?,?,?)',
                               (name, 'u-'+secrets.token_hex(12), password_hash, 'admin')).lastrowid
            db().execute('INSERT INTO audit(actor,action,detail,at) VALUES (?,?,?,?)', (uid,'usuario','Creación de administrador inicial',now()))
            db().commit()
            start_session(db().execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone())
            flash('Tu acceso está listo.', 'success')
            return redirect(url_for('board'))
        return render_template('auth.html', setup=True, title='Primer acceso')

    @app.route('/login', methods=['GET','POST'])
    def login():
        if not db().execute('SELECT 1 FROM users LIMIT 1').fetchone():
            return redirect(url_for('setup'))
        if g.user:
            return redirect(url_for('board'))
        if request.method == 'POST':
            name, password = text('nombre', 80, True), text('contrasena', 200, True)
            bucket = (request.remote_addr or '') + '|' + login_key(name)
            stamp = time.time()
            db().execute('DELETE FROM login_failures WHERE at<?', (stamp-900,))
            if db().execute('SELECT count(*) FROM login_failures WHERE bucket=?',(bucket,)).fetchone()[0] >= 8:
                db().commit()
                abort(429)
            matches=[row for row in db().execute('SELECT * FROM users WHERE active=1') if login_key(row['name'])==login_key(name)]
            valid=[row for row in matches if check_password_hash(row['password_hash'],password)]
            if len(valid)>1:
                raise ValueError('Hay dos personas con ese nombre. Pedile al administrador que cambie uno.')
            found=valid[0] if valid else None
            if found:
                db().execute('DELETE FROM login_failures WHERE bucket=?',(bucket,))
                db().commit()
                start_session(found)
                return redirect(url_for('board'))
            db().execute('INSERT INTO login_failures VALUES (?,?)', (bucket,stamp))
            db().commit()
            flash('El nombre o la contraseña no coinciden.', 'error')
        return render_template('auth.html', setup=False, title='Ingresar')

    @app.post('/logout')
    def logout():
        session.clear()
        return redirect(url_for('login'))

    @app.get('/')
    @protected()
    def board():
        query = request.args.get('q', '').strip()[:100]
        state = request.args.get('estado','todas')
        page = max(1, request.args.get('pagina',1,type=int))
        base = '''SELECT p.*, count(s.id) sets,
          sum(CASE WHEN s.id IS NOT NULL AND l.id IS NULL THEN 1 ELSE 0 END) available,
          sum(CASE WHEN l.id IS NOT NULL THEN 1 ELSE 0 END) lent
          FROM properties p LEFT JOIN key_sets s ON s.property_id=p.id AND s.active=1
          LEFT JOIN loans l ON l.set_id=s.id AND l.returned_at IS NULL
          WHERE p.active=1 AND (CAST(p.position AS TEXT)=? OR p.address LIKE ? OR ?='') GROUP BY p.id'''
        if state == 'disponibles':
            base += ' HAVING available>0'
        elif state == 'prestadas':
            base += ' HAVING lent>0'
        params = (query, '%'+query+'%', query)
        total = db().execute('SELECT count(*) FROM ('+base+')',params).fetchone()[0]
        rows = db().execute(base+' ORDER BY p.position LIMIT 25 OFFSET ?', (*params,(page-1)*25)).fetchall()
        return render_template('board.html', title='Tablero de llaves', rows=rows, query=query,
                               state=state, page=page, total=total, pages=max(1,(total+24)//25))

    def get_property(pid):
        p = db().execute('SELECT * FROM properties WHERE id=?',(pid,)).fetchone()
        if not p:
            abort(404)
        return p

    @app.get('/propiedades/<int:pid>')
    @protected()
    def property_detail(pid):
        p = get_property(pid)
        sets = db().execute('''SELECT s.*,l.id loan_id,l.borrower,l.out_at FROM key_sets s
          LEFT JOIN loans l ON l.set_id=s.id AND l.returned_at IS NULL
          WHERE s.property_id=? AND s.active=1 ORDER BY s.id''',(pid,)).fetchall()
        recent = db().execute('''SELECT l.*,u.name out_name,v.name return_name FROM loans l
          JOIN key_sets s ON s.id=l.set_id JOIN users u ON u.id=l.out_by
          LEFT JOIN users v ON v.id=l.return_by WHERE s.property_id=? ORDER BY l.id DESC LIMIT 10''',(pid,)).fetchall()
        return render_template('property.html', title=p['address'], p=p, sets=sets, recent=recent)

    @app.route('/propiedades/nueva', methods=['GET','POST'])
    @protected(admin=True)
    def property_new():
        if request.method == 'POST':
            position, address, notes = number('numero'), text('direccion',250,True), text('observaciones',1000)
            count = number('juegos',1,20)
            quantities = [number(f'piezas_{i}',1,100,optional=True) for i in range(1,count+1)]
            if request.form.get('cantidad_principal')=='1' and any(value is None for value in quantities):
                raise ValueError('Indicá cuántas llaves tiene cada manojo.')
            db().execute('BEGIN IMMEDIATE')
            pid = db().execute('INSERT INTO properties(position,address,notes,created_at) VALUES (?,?,?,?)',
                               (position,address,notes,now())).lastrowid
            for i,pieces in enumerate(quantities,1):
                db().execute('INSERT INTO key_sets(property_id,label,pieces) VALUES (?,?,?)',(pid,f'Juego {i}',pieces))
            audit('alta',f'Llave {position} · {address} · {quantities[0] or "Cantidad sin confirmar"} llaves')
            db().commit()
            flash('Llave agregada al tablero.', 'success')
            return redirect(url_for('board'))
        return render_template('property_form.html', title='Agregar llave', p=None, sets=[])

    @app.route('/propiedades/<int:pid>/editar', methods=['GET','POST'])
    @protected(admin=True)
    def property_edit(pid):
        p = get_property(pid)
        if not p['active']:
            abort(409)
        if request.method == 'POST':
            position, address, notes = number('numero'), text('direccion',250,True), text('observaciones',1000)
            version = number('version',1,100000000)
            db().execute('BEGIN IMMEDIATE')
            current = db().execute('SELECT * FROM properties WHERE id=?',(pid,)).fetchone()
            if not current['active'] or current['version'] != version:
                abort(409)
            if db().execute('SELECT 1 FROM loans l JOIN key_sets s ON s.id=l.set_id WHERE s.property_id=? AND l.returned_at IS NULL',(pid,)).fetchone():
                if position != current['position'] or address != current['address']:
                    raise ValueError('Primero registre las devoluciones antes de cambiar el número o la dirección.')
            if request.form.get('editar_cantidades')=='1':
                sets=db().execute('SELECT * FROM key_sets WHERE property_id=? AND active=1',(pid,)).fetchall()
                for item in sets:
                    pieces=number(f'piezas_{item["id"]}',1,100,optional=True)
                    if pieces != item['pieces']:
                        if db().execute('SELECT 1 FROM loans WHERE set_id=? AND returned_at IS NULL',(item['id'],)).fetchone():
                            raise ValueError('No puede cambiar la cantidad de una llave prestada. Registre primero su devolución.')
                        db().execute('UPDATE key_sets SET pieces=? WHERE id=?',(pieces,item['id']))
                        audit('cantidad',json.dumps({'juego':item['id'],'antes':item['pieces'],'despues':pieces},ensure_ascii=False))
            db().execute('UPDATE properties SET position=?,address=?,notes=?,version=version+1 WHERE id=?', (position,address,notes,pid))
            audit('edición', json.dumps({'propiedad':pid,'antes':dict(current),'despues':{'numero':position,'direccion':address,'observaciones':notes}},ensure_ascii=False))
            db().commit()
            flash('Llave actualizada.','success')
            return redirect(url_for('board'))
        sets=db().execute('SELECT * FROM key_sets WHERE property_id=? AND active=1 ORDER BY id',(pid,)).fetchall()
        return render_template('property_form.html', title='Editar llave', p=p, sets=sets)

    @app.route('/propiedades/<int:pid>/mover',methods=['GET','POST'])
    @protected(admin=True)
    def property_move(pid):
        p=get_property(pid)
        if not p['active']:
            abort(409)
        if request.method=='POST':
            destination=number('nuevo_numero')
            version=number('version',1,100000000)
            action=request.form.get('accion','mover')
            if action not in ('mover','intercambiar'):
                abort(400)
            db().execute('BEGIN IMMEDIATE')
            p=get_property(pid)
            if not p['active'] or p['version']!=version:
                abort(409)
            if p['position']==destination:
                db().rollback()
                flash('La llave ya está en ese número.','success')
                return redirect(url_for('board'))
            target=db().execute('SELECT * FROM properties WHERE position=? AND active=1',(destination,)).fetchone()
            if target and action=='mover':
                db().rollback()
                return render_template('move.html',title='Intercambiar lugares',p=p,target=target)
            if action=='intercambiar':
                target_id=number('destino_id',1,100000000)
                target_version=number('destino_version',1,100000000)
                if not target or target['id']!=target_id or target['version']!=target_version:
                    abort(409)
                # La posición única se intercambia dentro de una sola transacción.
                # El estado temporal no es visible para otras conexiones.
                db().execute('UPDATE properties SET active=0 WHERE id=?',(pid,))
                db().execute('UPDATE properties SET position=?,version=version+1 WHERE id=?',(p['position'],target['id']))
                db().execute('UPDATE properties SET position=?,active=1,version=version+1 WHERE id=?',(destination,pid))
                audit('intercambio',json.dumps({'propiedad':pid,'antes':p['position'],'despues':destination,'otra_propiedad':target['id'],'otra_direccion':target['address']},ensure_ascii=False))
                message=f'Llaves intercambiadas: {p["position"]} y {destination}.'
            else:
                db().execute('UPDATE properties SET position=?,version=version+1 WHERE id=?',(destination,pid))
                audit('movimiento de tablero',json.dumps({'propiedad':pid,'direccion':p['address'],'antes':p['position'],'despues':destination},ensure_ascii=False))
                message=f'Llave movida al número {destination}.'
            db().commit()
            flash(message,'success')
            return redirect(url_for('board'))
        return render_template('move.html',title='Mover llave',p=p,target=None)

    @app.post('/propiedades/<int:pid>/juegos')
    @protected(admin=True)
    def add_set(pid):
        label, pieces, notes = text('nombre_juego',40), number('piezas',1,100,True), text('observaciones',500)
        db().execute('BEGIN IMMEDIATE')
        if not get_property(pid)['active']:
            abort(409)
        if not label:
            used={row['label'] for row in db().execute('SELECT label FROM key_sets WHERE property_id=?',(pid,))}
            index=1
            while f'Juego {index}' in used:
                index+=1
            label=f'Juego {index}'
        db().execute('INSERT INTO key_sets(property_id,label,pieces,notes) VALUES (?,?,?,?)',(pid,label,pieces,notes))
        db().execute('UPDATE properties SET version=version+1 WHERE id=?',(pid,))
        audit('juego',f'Alta de {label} en propiedad #{pid}')
        db().commit()
        flash('Nuevo juego agregado.','success')
        return redirect(url_for('property_detail',pid=pid))

    @app.post('/propiedades/<int:pid>/retirar')
    @protected(admin=True)
    def archive(pid):
        reason = text('motivo',300,True)
        version = number('version',1,100000000)
        db().execute('BEGIN IMMEDIATE')
        p = get_property(pid)
        if not p['active'] or version != p['version']:
            abort(409)
        if db().execute('SELECT 1 FROM loans l JOIN key_sets s ON s.id=l.set_id WHERE s.property_id=? AND l.returned_at IS NULL',(pid,)).fetchone():
            raise ValueError('La propiedad tiene juegos prestados. Registre su devolución antes de retirarla.')
        db().execute('UPDATE properties SET active=0,archived_at=?,archive_reason=?,version=version+1 WHERE id=?',(now(),reason,pid))
        audit('baja',f'Propiedad #{pid}; posición {p["position"]}; motivo: {reason}')
        db().commit()
        flash(f'La posición {p["position"]} quedó libre. El historial se conserva.','success')
        return redirect(url_for('board'))

    @app.route('/juegos/<int:sid>/editar', methods=['GET','POST'])
    @protected(admin=True)
    def set_edit(sid):
        item=db().execute('SELECT s.*,p.position,p.address,p.version,p.active pa FROM key_sets s JOIN properties p ON p.id=s.property_id WHERE s.id=?',(sid,)).fetchone()
        if not item:
            abort(404)
        if not item['active'] or not item['pa']:
            abort(409)
        if request.method=='POST':
            label,pieces,notes=text('nombre_juego',40,True),number('piezas',1,100,True),text('observaciones',500)
            version=number('version',1,100000000)
            action=text('accion',10,True)
            if action not in ('guardar','retirar'):
                abort(400)
            db().execute('BEGIN IMMEDIATE')
            current=db().execute('SELECT s.active sa,p.active pa,p.version FROM key_sets s JOIN properties p ON p.id=s.property_id WHERE s.id=?',(sid,)).fetchone()
            if not current['pa'] or not current['sa'] or current['version']!=version:
                abort(409)
            if db().execute('SELECT 1 FROM loans WHERE set_id=? AND returned_at IS NULL',(sid,)).fetchone():
                raise ValueError('Primero registre la devolución de este juego para editarlo o retirarlo.')
            if action=='retirar':
                db().execute('UPDATE key_sets SET active=0 WHERE id=?',(sid,))
            else:
                db().execute('UPDATE key_sets SET label=?,pieces=?,notes=? WHERE id=?',(label,pieces,notes,sid))
            db().execute('UPDATE properties SET version=version+1 WHERE id=?',(item['property_id'],))
            audit('juego',json.dumps({'juego':sid,'accion':action,'antes':dict(item),'nombre':label,'piezas':pieces,'observaciones':notes},ensure_ascii=False))
            db().commit()
            flash('Juego retirado; se conserva su historial.' if action=='retirar' else 'Juego actualizado.','success')
            return redirect(url_for('property_detail',pid=item['property_id']))
        return render_template('set_form.html',title='Editar juego',item=item)

    def lend_property(pid, fixed_sid=None):
        p=get_property(pid)
        if not p['active']:
            abort(409)
        choices=db().execute('''SELECT s.*,l.id loan_id FROM key_sets s
            LEFT JOIN loans l ON l.set_id=s.id AND l.returned_at IS NULL
            WHERE s.property_id=? AND s.active=1 ORDER BY s.id''',(pid,)).fetchall()
        if request.method == 'POST':
            sid=number('juego',1,100000000) if request.form.get('juego') or fixed_sid is None else fixed_sid
            borrower=text('nombre',100,True)
            document_type=text('tipo_documento',20) or 'UY_CI'
            phone_country=text('pais_telefono',10) or 'UY'
            try:
                document=validate_document(document_type,text('documento',40,True))
                phone=validate_phone(phone_country,text('telefono',40,True))
            except ValueError as error:
                return render_template('lend.html',title='Prestar llave',p=p,choices=choices,selected=sid,validation_error=str(error)),400
            notes = text('observaciones',1000)
            db().execute('BEGIN IMMEDIATE')
            current = db().execute('SELECT p.active pa,p.id pid,s.active sa,p.position,p.address,s.label,s.pieces FROM key_sets s JOIN properties p ON p.id=s.property_id WHERE s.id=?',(sid,)).fetchone()
            if not current or current['pid']!=pid or not current['pa'] or not current['sa'] or db().execute('SELECT 1 FROM loans WHERE set_id=? AND returned_at IS NULL',(sid,)).fetchone():
                abort(409)
            loan_id = db().execute('''INSERT INTO loans(set_id,borrower,document,phone,notes,out_by,out_at,
              position_snapshot,address_snapshot,set_snapshot,pieces_snapshot,document_type,phone_country) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
              (sid,borrower,document,phone,notes,g.user['id'],now(),current['position'],current['address'],current['label'],current['pieces'],document_type,phone_country)).lastrowid
            audit('entrega',f'Llave {current["position"]} · {current["address"]} · {current["label"]} · Retiró {borrower}')
            db().commit()
            flash(f'Llave {current["position"]} prestada a {borrower}.','success')
            return redirect(url_for('board'))
        available=[item for item in choices if not item['loan_id']]
        if not available or (fixed_sid is not None and fixed_sid not in [item['id'] for item in available]):
            abort(409)
        selected=fixed_sid if fixed_sid is not None else available[0]['id']
        return render_template('lend.html',title='Prestar llave',p=p,choices=choices,selected=selected)

    @app.route('/propiedades/<int:pid>/prestar',methods=['GET','POST'])
    @protected()
    def property_lend(pid):
        return lend_property(pid)

    @app.route('/juegos/<int:sid>/entregar', methods=['GET','POST'])
    @protected()
    def lend(sid):
        item=db().execute('SELECT property_id FROM key_sets WHERE id=?',(sid,)).fetchone()
        if not item:
            abort(404)
        return lend_property(item['property_id'],fixed_sid=sid)

    def record_return(lid):
        notes=text('observaciones',1000)
        db().execute('BEGIN IMMEDIATE')
        item=db().execute('SELECT l.*,p.position,p.address FROM loans l JOIN key_sets s ON s.id=l.set_id JOIN properties p ON p.id=s.property_id WHERE l.id=?',(lid,)).fetchone()
        result=db().execute('UPDATE loans SET returned_at=?,return_by=?,return_notes=? WHERE id=? AND returned_at IS NULL', (now(),g.user['id'],notes,lid))
        if result.rowcount!=1:
            abort(409)
        audit('devolución',f'Llave {item["position"]} · {item["address"]} · {item["set_snapshot"]} · Devolvió {item["borrower"]}')
        db().commit()
        flash('Llave devuelta.','success')
        return redirect(url_for('board'))

    @app.route('/propiedades/<int:pid>/devolver',methods=['GET','POST'])
    @protected()
    def property_receive(pid):
        p=get_property(pid)
        choices=db().execute('''SELECT l.*,u.name out_name FROM loans l
            JOIN key_sets s ON s.id=l.set_id JOIN users u ON u.id=l.out_by
            WHERE s.property_id=? AND l.returned_at IS NULL ORDER BY l.id''',(pid,)).fetchall()
        if not choices:
            abort(409)
        if request.method=='POST':
            lid=number('movimiento',1,100000000)
            if lid not in [item['id'] for item in choices]:
                abort(409)
            return record_return(lid)
        return render_template('receive.html',title='Devolver llave',p=p,choices=choices)

    @app.route('/movimientos/<int:lid>/devolver', methods=['GET','POST'])
    @protected()
    def receive(lid):
        item = db().execute('SELECT l.*,u.name out_name,s.property_id FROM loans l JOIN users u ON u.id=l.out_by JOIN key_sets s ON s.id=l.set_id WHERE l.id=?',(lid,)).fetchone()
        if not item:
            abort(404)
        if item['returned_at']:
            abort(409)
        if request.method == 'POST':
            return record_return(lid)
        return render_template('receive.html',title='Devolver llave',p=get_property(item['property_id']),choices=[item])

    def movement_query(only_open=False):
        query = request.args.get('q','').strip()[:100]
        page = max(1, request.args.get('pagina',1,type=int))
        conditions, params = [], []
        if only_open:
            conditions.append('l.returned_at IS NULL')
        if query:
            if only_open:
                conditions.append("(CAST(p.position AS TEXT)=? OR CAST(l.position_snapshot AS TEXT)=? OR p.address LIKE ? OR l.borrower LIKE ? OR replace(replace(replace(upper(l.document),'.',''),'-',''),' ','') LIKE ?)")
                params += [query,query,'%'+query+'%','%'+query+'%','%'+(re.sub(r'[^A-Z0-9]','',query.upper()) or query.upper())+'%']
            else:
                conditions.append("(CAST(l.position_snapshot AS TEXT)=? OR l.address_snapshot LIKE ? OR l.borrower LIKE ? OR replace(replace(replace(upper(l.document),'.',''),'-',''),' ','') LIKE ?)")
                params += [query,'%'+query+'%','%'+query+'%','%'+(re.sub(r'[^A-Z0-9]','',query.upper()) or query.upper())+'%']
        if not only_open:
            for name, field, operator in [('desde','l.out_at','>='),('hasta','l.out_at','<')]:
                value = request.args.get(name,'')
                if value:
                    try:
                        dt = datetime.strptime(value,'%Y-%m-%d').replace(tzinfo=timezone(timedelta(hours=-3)))
                    except ValueError:
                        raise ValueError('Revise las fechas de búsqueda.')
                    if name == 'hasta':
                        dt += timedelta(days=1)
                    conditions.append(field+operator+'?')
                    params.append(dt.astimezone(timezone.utc).isoformat(timespec='seconds'))
        where = ' WHERE '+' AND '.join(conditions) if conditions else ''
        joins=' JOIN key_sets ks ON ks.id=l.set_id JOIN properties p ON p.id=ks.property_id' if only_open else ''
        base = ' FROM loans l JOIN users u ON u.id=l.out_by LEFT JOIN users v ON v.id=l.return_by'+joins+where
        return query,page,base,params

    @app.get('/prestadas')
    @protected()
    def loans():
        query,page,base,params = movement_query(True)
        total = db().execute('SELECT count(*)'+base,params).fetchone()[0]
        rows = db().execute('SELECT l.*,u.name out_name,v.name return_name,p.position current_position,p.address current_address'+base+' ORDER BY l.id DESC LIMIT 25 OFFSET ?',(*params,(page-1)*25)).fetchall()
        return render_template('loans.html',title='Llaves prestadas',rows=rows,query=query,page=page,total=total,pages=max(1,(total+24)//25))

    @app.get('/historial')
    @protected()
    def history():
        query,page,base,params = movement_query()
        total = db().execute('SELECT count(*)'+base,params).fetchone()[0]
        rows = db().execute('SELECT l.*,u.name out_name,v.name return_name'+base+' ORDER BY l.id DESC LIMIT 25 OFFSET ?',(*params,(page-1)*25)).fetchall()
        return render_template('history.html',title='Historial',rows=rows,query=query,page=page,total=total,pages=max(1,(total+24)//25))

    @app.get('/historial.csv')
    @protected(admin=True)
    def export_history():
        _,_,base,params = movement_query()
        rows = db().execute('SELECT l.*,u.name out_name,v.name return_name'+base+' ORDER BY l.id DESC',params)
        stream = io.StringIO(newline='')
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(['Movimiento','Número','Dirección','Juego','Piezas','Nombre','Documento','Teléfono','Salida','Entregó','Devolución','Recibió','Obs. salida','Obs. devolución','Tipo de documento','País del teléfono'])
        def safe(value):
            if value is None:
                return ''
            value = str(value)
            return "'"+value if value.lstrip().startswith(('=','+','-','@','\t','\r')) else value
        for row in rows:
            writer.writerow([safe(row[key]) for key in ['id','position_snapshot','address_snapshot','set_snapshot','pieces_snapshot','borrower','document','phone','out_at','out_name','returned_at','return_name','notes','return_notes','document_type','phone_country']])
        return send_file(io.BytesIO(('\ufeff'+stream.getvalue()).encode('utf-8')),as_attachment=True,download_name='historial-llaves.csv',mimetype='text/csv')

    @app.route('/usuarios', methods=['GET','POST'])
    @protected(admin=True)
    def users():
        if request.method == 'POST':
            name,password=' '.join(text('nombre',80,True).split()),text('contrasena',200,True)
            role = text('rol',10,True)
            if role not in ('admin','staff') or len(password)<10:
                raise ValueError('Elija un permiso válido y una contraseña de al menos 10 caracteres.')
            password_hash=generate_password_hash(password,method='scrypt:16384:8:1')
            db().execute('BEGIN IMMEDIATE')
            unique_name(name)
            db().execute('INSERT INTO users(name,username,password_hash,role) VALUES (?,?,?,?)',(name,'u-'+secrets.token_hex(12),password_hash,role))
            audit('usuario',f'Acceso creado para {name}')
            db().commit()
            flash('Usuario creado.','success')
            return redirect(url_for('users'))
        return render_template('users.html',title='Usuarios',rows=db().execute('SELECT id,name,username,role,active FROM users ORDER BY name').fetchall())

    @app.post('/usuarios/<int:uid>/estado')
    @protected(admin=True)
    def user_toggle(uid):
        if uid == g.user['id']:
            raise ValueError('No puede desactivar su propio usuario.')
        db().execute('BEGIN IMMEDIATE')
        actor=db().execute('SELECT active,role FROM users WHERE id=?',(g.user['id'],)).fetchone()
        if not actor['active'] or actor['role']!='admin':
            abort(403)
        u = db().execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
        if not u:
            abort(404)
        if u['active'] and u['role']=='admin' and db().execute("SELECT count(*) FROM users WHERE active=1 AND role='admin'").fetchone()[0]<=1:
            raise ValueError('Debe quedar al menos un administrador activo.')
        db().execute('UPDATE users SET active=?,auth_version=auth_version+1 WHERE id=?',(0 if u['active'] else 1,uid))
        audit('usuario',f'Usuario #{uid}; activo: {not u["active"]}')
        db().commit()
        flash('Estado del usuario actualizado.','success')
        return redirect(url_for('users'))

    @app.post('/usuarios/<int:uid>/nombre')
    @protected(admin=True)
    def user_name(uid):
        name=' '.join(text('nombre',80,True).split())
        db().execute('BEGIN IMMEDIATE')
        target=db().execute('SELECT name FROM users WHERE id=?',(uid,)).fetchone()
        if not target:
            abort(404)
        unique_name(name,uid)
        db().execute('UPDATE users SET name=? WHERE id=?',(name,uid))
        audit('usuario',f'Nombre de acceso: {target["name"]} → {name}')
        db().commit()
        flash('Nombre actualizado.','success')
        return redirect(url_for('users'))

    @app.route('/perfil',methods=['GET','POST'])
    @protected()
    def profile():
        if request.method=='POST':
            name=' '.join(text('nombre',80,True).split())
            db().execute('BEGIN IMMEDIATE')
            unique_name(name,g.user['id'])
            db().execute('UPDATE users SET name=? WHERE id=?',(name,g.user['id']))
            audit('perfil',f'Nombre actualizado: {name}')
            db().commit()
            flash('Nombre actualizado. Usalo para entrar la próxima vez.','success')
            return redirect(url_for('profile'))
        return render_template('profile.html',title='Mi perfil')

    @app.route('/contrasena', methods=['GET','POST'])
    @protected()
    def password():
        if request.method=='POST':
            old,new = text('actual',200,True),text('nueva',200,True)
            record=db().execute('SELECT password_hash FROM users WHERE id=?',(g.user['id'],)).fetchone()
            if not check_password_hash(record[0],old) or len(new)<10:
                raise ValueError('Compruebe su contraseña actual. La nueva debe tener al menos 10 caracteres.')
            db().execute('UPDATE users SET password_hash=?,auth_version=auth_version+1 WHERE id=?',(generate_password_hash(new,method='scrypt:16384:8:1'),g.user['id']))
            audit('contraseña','Cambio de contraseña propia')
            db().commit()
            session['auth_version']=g.user['auth_version']+1
            flash('Contraseña actualizada.','success')
            return redirect(url_for('board'))
        return render_template('password.html',title='Cambiar contraseña')

    @app.get('/administracion')
    @protected(admin=True)
    def administration():
        archived=db().execute('SELECT * FROM properties WHERE active=0 ORDER BY archived_at DESC LIMIT 50').fetchall()
        events=[]
        for record in db().execute('SELECT a.*,u.name FROM audit a LEFT JOIN users u ON u.id=a.actor ORDER BY a.id DESC LIMIT 50').fetchall():
            event=dict(record)
            event['action']={'entrega':'Préstamo','devolución':'Devolución','alta':'Llave agregada','baja':'Llave retirada',
                             'edición':'Datos editados','cantidad':'Cantidad de llaves','juego':'Manojos de llaves',
                             'movimiento de tablero':'Cambio de lugar','intercambio':'Intercambio de lugares'}.get(event['action'],event['action'].capitalize())
            detail=event['detail']
            match=re.search(r'Movimiento #(\d+)',detail)
            if match:
                loan=db().execute('SELECT * FROM loans WHERE id=?',(int(match[1]),)).fetchone()
                if loan:
                    detail=f'Llave {loan["position_snapshot"]} · {loan["address_snapshot"]} · {loan["set_snapshot"]} · {loan["borrower"]}'
            elif detail.startswith('{'):
                try:
                    data=json.loads(detail)
                    pid=data.get('propiedad')
                    if not pid and data.get('juego'):
                        key=db().execute('SELECT property_id FROM key_sets WHERE id=?',(data['juego'],)).fetchone()
                        pid=key[0] if key else None
                    p=db().execute('SELECT * FROM properties WHERE id=?',(pid,)).fetchone() if pid else None
                    if p:
                        detail=f'Llave {p["position"]} · {p["address"]}'
                        if isinstance(data.get('antes'),int) and isinstance(data.get('despues'),int):
                            detail+=f' · {data["antes"]} → {data["despues"]}'
                except (ValueError,TypeError):
                    pass
            else:
                match=re.search(r'[Pp]ropiedad #(\d+)',detail)
                if match:
                    p=db().execute('SELECT * FROM properties WHERE id=?',(int(match[1]),)).fetchone()
                    if p:
                        detail=f'Llave {p["position"]} · {p["address"]}'
            event['detail']=detail
            events.append(event)
        backups=sorted((directory/'backups').glob('llaves-*.sqlite3')) if (directory/'backups').exists() else []
        return render_template('admin.html',title='Administración',archived=archived,events=events,last_backup=backups[-1].name if backups else None)

    @app.post('/respaldo')
    @protected(admin=True)
    def backup():
        audit('respaldo','Creación y descarga de respaldo completo')
        db().commit()
        target=backup_database(app.config['DB_PATH'],directory/'backups')
        return send_file(target,as_attachment=True,download_name=target.name,mimetype='application/octet-stream')

    return app
