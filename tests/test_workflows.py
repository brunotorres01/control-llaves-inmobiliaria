import csv
import io
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app, connect, backup_database


class Workflows(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.app=create_app(self.temp.name,demo=True,testing=True)
        self.client=self.app.test_client()
        self.client.get('/setup')
        self.post('/setup',{'nombre':'Administración de prueba','usuario':'admin','contrasena':'PruebaSegura2026'})

    def tearDown(self):
        self.temp.cleanup()

    def post(self,path,data=None,client=None):
        client=client or self.client
        with client.session_transaction() as sess:
            token=sess['csrf']
        return client.post(path,data=dict(data or {},csrf=token))

    def query(self,sql,params=()):
        with connect(self.app.config['DB_PATH']) as db:
            return db.execute(sql,params).fetchall()

    def lend(self,sid=1,client=None,name='Persona de prueba'):
        return self.post(f'/juegos/{sid}/entregar',{'nombre':name,'documento':'12345672','telefono':'099000000','observaciones':'Juego completo'},client)

    def staff(self):
        self.post('/usuarios',{'nombre':'Funcionario de prueba','usuario':'funcionario','contrasena':'OtraSegura2026','rol':'staff'})
        client=self.app.test_client()
        client.get('/login')
        self.post('/login',{'nombre':'Funcionario de prueba','contrasena':'OtraSegura2026'},client)
        return client

    def test_all_main_pages_render(self):
        for path in ['/','/propiedades/1','/propiedades/nueva','/propiedades/1/editar','/propiedades/1/mover','/propiedades/1/prestar','/juegos/1/editar','/juegos/1/entregar','/prestadas','/historial','/usuarios','/administracion','/contrasena']:
            with self.subTest(path=path):
                response=self.client.get(path)
                self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.get('/propiedades/9999').status_code,404)

    def test_two_sets_remain_independent_and_return_records_receiver(self):
        other=self.staff()
        self.assertEqual(self.lend(2).status_code,302)
        available=self.query('SELECT s.id FROM key_sets s LEFT JOIN loans l ON l.set_id=s.id AND l.returned_at IS NULL WHERE s.property_id=2 AND l.id IS NULL')
        self.assertEqual([r['id'] for r in available],[3])
        self.assertEqual(self.lend(3,other).status_code,302)
        lid=self.query('SELECT id FROM loans WHERE set_id=2')[0]['id']
        self.assertEqual(self.post(f'/movimientos/{lid}/devolver',{'observaciones':'Recibido completo'},other).status_code,302)
        row=self.query('SELECT * FROM loans WHERE id=?',(lid,))[0]
        self.assertNotEqual(row['out_by'],row['return_by'])
        self.assertIsNotNone(row['returned_at'])
        self.assertEqual(row['return_notes'],'Recibido completo')
        self.assertEqual(self.post(f'/movimientos/{lid}/devolver',{},other).status_code,409)

    def test_concurrent_lend_only_one_succeeds(self):
        barrier=threading.Barrier(2)
        clients=[self.app.test_client(),self.app.test_client()]
        for client in clients:
            with client.session_transaction() as sess:
                sess.update(uid=1,csrf='concurrent-test')
        def attempt(client):
            barrier.wait()
            return self.lend(1,client).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(attempt,clients))
        self.assertEqual(sorted(results),[302,409])
        self.assertEqual(len(self.query('SELECT * FROM loans WHERE set_id=1 AND returned_at IS NULL')),1)

    def test_cannot_archive_or_edit_lent_property_then_reuse_position(self):
        self.lend()
        self.assertEqual(self.post('/propiedades/1/retirar',{'version':'1','motivo':'Alquilada'}).status_code,400)
        self.assertEqual(self.post('/propiedades/1/editar',{'version':'1','numero':'9','direccion':'Otra dirección','observaciones':''}).status_code,400)
        self.post('/movimientos/1/devolver',{})
        self.assertEqual(self.post('/propiedades/1/retirar',{'version':'1','motivo':'Alquilada'}).status_code,302)
        self.assertEqual(self.post('/propiedades/nueva',{'numero':'1','direccion':'Nueva propiedad en posición reutilizada','juegos':'2','piezas_1':'5','piezas_2':'4'}).status_code,302)
        self.assertEqual(self.query('SELECT address_snapshot FROM loans')[0][0],'Av. del Parque 1240')
        self.assertEqual(len(self.query('SELECT * FROM properties WHERE position=1')),2)
        self.assertEqual(len(self.query('SELECT * FROM properties WHERE position=1 AND active=1')),1)
        self.assertIn('Av. del Parque 1240'.encode(),self.client.get('/historial').data)

    def test_permissions_csrf_and_disabled_user(self):
        staff=self.staff()
        self.assertEqual(staff.get('/usuarios').status_code,403)
        self.assertEqual(staff.get('/propiedades/nueva').status_code,403)
        self.assertEqual(staff.get('/historial.csv').status_code,403)
        self.assertEqual(staff.post('/juegos/1/entregar',data={'nombre':'Sin CSRF'}).status_code,400)
        self.assertEqual(self.post('/usuarios/1/estado',{}).status_code,400)
        self.post('/usuarios/2/estado',{})
        self.assertEqual(staff.get('/').status_code,302)
        self.assertEqual(self.app.test_client().get('/').status_code,302)

    def test_immutable_history_and_backup_survives_reopen(self):
        self.lend()
        self.post('/movimientos/1/devolver',{})
        with connect(self.app.config['DB_PATH']) as db:
            for sql in ['DELETE FROM loans','DELETE FROM audit',"UPDATE loans SET borrower='otro'",'UPDATE loans SET returned_at=NULL,return_by=NULL']:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)
        target=backup_database(self.app.config['DB_PATH'],Path(self.temp.name)/'copies')
        with connect(target) as copy:
            self.assertEqual(copy.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            self.assertEqual(copy.execute('SELECT count(*) FROM loans').fetchone()[0],1)
        reopened=create_app(self.temp.name,demo=True,testing=True)
        with connect(reopened.config['DB_PATH']) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM properties').fetchone()[0],6)

    def test_snapshots_quantity_edits_and_retiring_individual_set(self):
        self.lend(2)
        self.assertEqual(self.post('/juegos/2/editar',{'nombre_juego':'Otra copia','piezas':'8','version':'1','accion':'guardar'}).status_code,400)
        self.post('/movimientos/1/devolver',{})
        self.assertEqual(self.post('/juegos/2/editar',{'nombre_juego':'Copia A','piezas':'8','version':'1','accion':'guardar'}).status_code,302)
        snap=self.query('SELECT set_snapshot,pieces_snapshot FROM loans')[0]
        self.assertEqual(tuple(snap),('Juego 1',3))
        self.assertEqual(self.post('/juegos/2/editar',{'nombre_juego':'Copia A','piezas':'8','version':'1','accion':'retirar'}).status_code,409)
        self.assertEqual(self.post('/juegos/2/editar',{'nombre_juego':'Copia A','piezas':'8','version':'2','accion':'retirar'}).status_code,302)
        self.assertEqual(self.client.get('/juegos/2/entregar').status_code,409)
        self.assertEqual(len(self.query('SELECT * FROM loans')),1)

    def test_csv_formula_injection_and_html_escape(self):
        self.lend(name='=SUM(1,2)')
        response=self.client.get('/historial.csv')
        rows=list(csv.reader(io.StringIO(response.data.decode('utf-8-sig')),delimiter=';'))
        self.assertEqual(rows[1][5],"'=SUM(1,2)")
        self.post('/movimientos/1/devolver',{})
        self.lend(name='<script>alert(1)</script>')
        history=self.client.get('/historial').get_data(as_text=True)
        self.assertIn('&lt;script&gt;',history)
        self.assertNotIn('<script>alert(1)</script>',history)

    def test_date_filters_and_duplicate_position(self):
        self.lend()
        self.assertIn('Persona de prueba'.encode(),self.client.get('/historial?q=1234567').data)
        self.assertNotIn('Persona de prueba'.encode(),self.client.get('/historial?hasta=2020-01-01').data)
        self.assertEqual(self.client.get('/historial?desde=mal').status_code,400)
        self.assertEqual(self.post('/propiedades/nueva',{'numero':'1','direccion':'Duplicada','juegos':'1','piezas_1':'2'}).status_code,409)

    def test_login_rate_limit_and_logout(self):
        anon=self.app.test_client()
        anon.get('/login')
        for _ in range(8):
            self.assertEqual(self.post('/login',{'nombre':'Administración de prueba','contrasena':'incorrecta'},anon).status_code,200)
        self.assertEqual(self.post('/login',{'nombre':'Administración de prueba','contrasena':'incorrecta'},anon).status_code,429)
        self.post('/logout',{})
        self.assertEqual(self.client.get('/').status_code,302)

    def test_five_concurrent_clients_different_sets(self):
        barrier=threading.Barrier(5)
        def attempt(sid):
            client=self.app.test_client()
            with client.session_transaction() as sess:
                sess.update(uid=1,csrf='test-five-clients')
            barrier.wait()
            return self.lend(sid,client).status_code
        with ThreadPoolExecutor(max_workers=5) as pool:
            self.assertEqual(list(pool.map(attempt,[1,2,3,4,5])),[302]*5)
        self.assertEqual(len(self.query('SELECT * FROM loans WHERE returned_at IS NULL')),5)

    def test_password_change_invalidates_old_session(self):
        second=self.app.test_client()
        second.get('/login')
        self.post('/login',{'nombre':'Administración de prueba','contrasena':'PruebaSegura2026'},second)
        response=self.post('/contrasena',{'actual':'PruebaSegura2026','nueva':'NuevaSegura2027'})
        self.assertEqual(response.status_code,302)
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertEqual(second.get('/').status_code,302)

    def test_restore_backup_preserves_previous_database(self):
        self.lend(1)
        target=backup_database(self.app.config['DB_PATH'],Path(self.temp.name)/'backups')
        self.post('/movimientos/1/devolver',{})
        self.lend(2)
        script=Path(__file__).resolve().parents[1]/'restaurar_respaldo.py'
        result=subprocess.run([sys.executable,str(script),str(target),'--data',self.temp.name],input='RESTAURAR\n',text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(len(self.query('SELECT * FROM loans')),1)
        self.assertIsNone(self.query('SELECT returned_at FROM loans')[0][0])
        self.assertGreaterEqual(len(list((Path(self.temp.name)/'backups').glob('*.sqlite3'))),2)

    def test_simple_loan_only_asks_for_game_when_multiple(self):
        single=self.client.get('/propiedades/1/prestar').get_data(as_text=True)
        multiple=self.client.get('/propiedades/2/prestar').get_data(as_text=True)
        self.assertNotIn('<select name="juego">',single)
        self.assertIn('name="juego" value="1"',single)
        self.assertIn('<select name="juego">',multiple)
        self.assertEqual(self.post('/propiedades/2/prestar',{'juego':'2','nombre':'Persona dos','documento':'12345672','telefono':'099000000'}).status_code,302)
        rendered=self.client.get('/propiedades/2/prestar').get_data(as_text=True)
        self.assertIn('value="2" disabled',rendered)
        self.assertEqual(self.post('/propiedades/1/prestar',{'juego':'3','nombre':'Manipulación','documento':'12345672','telefono':'099000000'}).status_code,409)
        self.assertEqual(len(self.query('SELECT * FROM loans')),1)

    def test_return_from_board_selects_only_pending_loans(self):
        self.lend(2,name='Persona A')
        one=self.client.get('/propiedades/2/devolver').get_data(as_text=True)
        self.assertNotIn('<select name="movimiento">',one)
        self.lend(3,name='Persona B')
        two=self.client.get('/propiedades/2/devolver').get_data(as_text=True)
        self.assertIn('<select name="movimiento">',two)
        self.assertIn('Persona A',two)
        self.assertIn('Persona B',two)
        self.assertEqual(self.post('/propiedades/2/devolver',{'movimiento':'1'}).status_code,302)
        pending=self.query('SELECT id FROM loans WHERE returned_at IS NULL')
        self.assertEqual([row['id'] for row in pending],[2])
        self.assertEqual(self.post('/propiedades/1/devolver',{'movimiento':'2'}).status_code,409)

    def test_move_to_free_position_while_lent_preserves_original_snapshot(self):
        self.lend(1)
        self.assertEqual(self.post('/propiedades/1/mover',{'version':'1','nuevo_numero':'100'}).status_code,302)
        self.assertEqual(self.query('SELECT position FROM properties WHERE id=1')[0][0],100)
        self.assertEqual(self.query('SELECT position_snapshot FROM loans')[0][0],1)
        pending=self.client.get('/prestadas?q=100').get_data(as_text=True)
        self.assertIn('Persona de prueba',pending)
        self.assertIn('>100</span>',pending)
        form=self.client.get('/propiedades/1/devolver').get_data(as_text=True)
        self.assertIn('>100</span>',form)
        self.assertEqual(self.post('/propiedades/1/devolver',{'movimiento':'1'}).status_code,302)
        self.assertEqual(self.query('SELECT position_snapshot FROM loans')[0][0],1)

    def test_occupied_position_requires_confirmation_then_atomic_swap(self):
        preview=self.post('/propiedades/1/mover',{'version':'1','nuevo_numero':'7'})
        self.assertEqual(preview.status_code,200)
        self.assertIn('Confirmar intercambio',preview.get_data(as_text=True))
        self.assertEqual(self.query('SELECT position FROM properties WHERE id=1')[0][0],1)
        self.assertEqual(self.query('SELECT position FROM properties WHERE id=2')[0][0],7)
        self.assertEqual(self.post('/propiedades/1/mover',{'version':'1','nuevo_numero':'7','accion':'intercambiar','destino_id':'2','destino_version':'1'}).status_code,302)
        positions=self.query('SELECT id,position,active,version FROM properties WHERE id IN (1,2) ORDER BY id')
        self.assertEqual([tuple(row) for row in positions],[(1,7,1,2),(2,1,1,2)])
        self.assertEqual(self.query('SELECT property_id FROM key_sets WHERE id=1')[0][0],1)

    def test_stale_swap_or_move_never_overwrites_another_change(self):
        self.post('/propiedades/1/mover',{'version':'1','nuevo_numero':'7'})
        self.post('/propiedades/2/mover',{'version':'1','nuevo_numero':'100'})
        self.post('/propiedades/3/mover',{'version':'1','nuevo_numero':'7'})
        self.assertEqual(self.post('/propiedades/1/mover',{'version':'1','nuevo_numero':'7','accion':'intercambiar','destino_id':'2','destino_version':'1'}).status_code,409)
        self.assertEqual(self.query('SELECT position FROM properties WHERE id=1')[0][0],1)
        self.assertEqual(self.query('SELECT position FROM properties WHERE id=3')[0][0],7)
        self.assertEqual(self.post('/propiedades/2/mover',{'version':'1','nuevo_numero':'200'}).status_code,409)
        staff=self.staff()
        self.assertEqual(staff.get('/propiedades/1/mover').status_code,403)

    def test_inline_piece_edit_is_atomic_and_blocked_for_lent_set(self):
        self.lend(3)
        result=self.post('/propiedades/2/editar',{'numero':'7','direccion':'Calle Los Ceibos 580','version':'1','editar_cantidades':'1','piezas_2':'9','piezas_3':'9'})
        self.assertEqual(result.status_code,400)
        self.assertEqual([r[0] for r in self.query('SELECT pieces FROM key_sets WHERE property_id=2 ORDER BY id')],[3,3])
        result=self.post('/propiedades/2/editar',{'numero':'7','direccion':'Calle Los Ceibos 580','version':'1','editar_cantidades':'1','piezas_2':'5','piezas_3':'3'})
        self.assertEqual(result.status_code,302)
        self.assertEqual([r[0] for r in self.query('SELECT pieces FROM key_sets WHERE property_id=2 ORDER BY id')],[5,3])

    def test_name_only_login_and_unique_display_names(self):
        self.post('/logout',{})
        self.client.get('/login')
        result=self.post('/login',{'nombre':'  ADMINISTRACIÓN DE PRUEBA  ','contrasena':'PruebaSegura2026'})
        self.assertEqual(result.status_code,302)
        self.assertEqual(self.client.get('/').status_code,200)
        result=self.post('/usuarios',{'nombre':'Administración de prueba','contrasena':'Duplicado2026','rol':'staff'})
        self.assertEqual(result.status_code,400)
        self.assertIn('Agregá el apellido',result.get_data(as_text=True))
        self.assertNotIn('name="usuario"',self.client.get('/usuarios').get_data(as_text=True))
        self.assertEqual(self.client.get('/perfil').status_code,200)

    def test_remembered_login_survives_server_restart_and_can_expire(self):
        remembered=self.app.test_client()
        remembered.get('/login')
        response=self.post('/login',{'nombre':'Administración de prueba','contrasena':'PruebaSegura2026','recordar':'1'},remembered)
        self.assertIn('Expires=',response.headers.get('Set-Cookie',''))
        cookie=remembered.get_cookie('session')
        restarted=create_app(self.temp.name,demo=True,testing=True).test_client()
        restarted.set_cookie('session',cookie.value)
        self.assertEqual(restarted.get('/').status_code,200)
        with restarted.session_transaction() as sess:
            self.assertTrue(sess['remember'])
            self.assertGreater(sess['expires_at']-time.time(),29*86400)
            sess['expires_at']=time.time()-1
        self.assertEqual(restarted.get('/').status_code,302)

    def test_unremembered_session_and_logout(self):
        client=self.app.test_client()
        client.get('/login')
        response=self.post('/login',{'nombre':'Administración de prueba','contrasena':'PruebaSegura2026'},client)
        self.assertNotIn('Expires=',response.headers.get('Set-Cookie',''))
        self.assertIsNone(client.get_cookie('session').expires)
        self.post('/logout',{},client)
        self.assertIsNone(client.get_cookie('session'))

    def test_typed_documents_and_phone_validation_keep_form_values(self):
        result=self.post('/propiedades/1/prestar',{'juego':'1','nombre':'Persona que retira','documento':'12345673','telefono':'099123456'})
        self.assertEqual(result.status_code,400)
        self.assertIn('Persona que retira',result.get_data(as_text=True))
        self.assertEqual(len(self.query('SELECT * FROM loans')),0)
        result=self.post('/propiedades/1/prestar',{'juego':'1','nombre':'Persona BR','tipo_documento':'BR_CPF','documento':'52998224725','pais_telefono':'BR','telefono':'55999991234'})
        self.assertEqual(result.status_code,302)
        row=self.query('SELECT document,document_type,phone,phone_country FROM loans')[0]
        self.assertEqual(tuple(row),('529.982.247-25','BR_CPF','+55 (55) 99999-1234','BR'))

    def test_friendly_audit_has_property_for_new_and_old_records(self):
        self.lend(1)
        with connect(self.app.config['DB_PATH']) as db:
            db.execute('INSERT INTO audit(actor,action,detail,at) VALUES (1,?,?,?)',('entrega','Movimiento #1; juego #1','2026-12-10T12:00:00+00:00'))
        page=self.client.get('/administracion').get_data(as_text=True)
        self.assertIn('Av. del Parque 1240',page)
        self.assertNotIn('Movimiento #1',page)
        self.assertIn('Préstamo',page)

    def test_duplicate_key_message_is_specific(self):
        response=self.post('/propiedades/nueva',{'numero':'1','direccion':'Otra propiedad','juegos':'1','piezas_1':'2'})
        self.assertEqual(response.status_code,409)
        self.assertIn('Ese número ya está ocupado',response.get_data(as_text=True))

    def test_migration_preserves_old_history_and_adds_type_fields(self):
        from app import SCHEMA
        other=Path(self.temp.name)/'old-version'
        other.mkdir()
        legacy='\n'.join(line for line in SCHEMA.splitlines() if 'document_type' not in line)
        with connect(other/'llaves.sqlite3') as db:
            db.executescript(legacy)
            db.execute("INSERT INTO meta VALUES ('mode','demo')")
            db.execute("INSERT INTO meta VALUES ('demo_seeded','1')")
            db.execute("INSERT INTO users(name,username,password_hash,role) VALUES ('Persona anterior','anterior','hash','admin')")
            db.execute("INSERT INTO properties(position,address,created_at) VALUES (9,'Dirección histórica','2025-01-01')")
            db.execute("INSERT INTO key_sets(property_id,label,pieces) VALUES (1,'Juego 1',5)")
            db.execute("INSERT INTO loans(set_id,borrower,document,phone,out_by,out_at,position_snapshot,address_snapshot,set_snapshot) VALUES (1,'Cliente anterior','doc anterior','tel anterior',1,'2025-01-01',9,'Dirección histórica','Juego 1')")
        migrated=create_app(other,demo=True,testing=True)
        with connect(migrated.config['DB_PATH']) as db:
            row=db.execute('SELECT document,phone,document_type,phone_country FROM loans').fetchone()
            self.assertEqual(tuple(row),('doc anterior','tel anterior','LEGACY','LEGACY'))
            self.assertEqual(db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0],'2')
            with self.assertRaises(sqlite3.IntegrityError): db.execute("UPDATE loans SET document_type='PASSPORT'")
        self.assertEqual(len(list((other/'backups').glob('*.sqlite3'))),1)

    def test_primary_quantity_is_required_before_extra_copy(self):
        payload={'numero':'200','direccion':'Casa nueva','juegos':'2','cantidad_principal':'1','piezas_1':'5'}
        self.assertEqual(self.post('/propiedades/nueva',payload).status_code,400)
        self.assertEqual(len(self.query('SELECT * FROM properties WHERE position=200')),0)
        payload['piezas_2']='4'
        self.assertEqual(self.post('/propiedades/nueva',payload).status_code,302)
        rows=self.query('SELECT s.pieces FROM key_sets s JOIN properties p ON p.id=s.property_id WHERE p.position=200 ORDER BY s.id')
        self.assertEqual([r[0] for r in rows],[5,4])

    def test_search_filters_results_for_live_requests(self):
        response=self.client.get('/?q=Los+Ceibos',headers={'X-Requested-With':'fetch'})
        self.assertEqual(response.status_code,200)
        html=response.get_data(as_text=True)
        self.assertIn('Calle Los Ceibos 580',html)
        self.assertNotIn('Av. del Parque 1240',html)
        self.assertIn('id="search-results"',html)
        self.assertIn('data-live-search',html)


if __name__=='__main__':
    unittest.main()
