"""Recuperación local: ejecutar con el servidor detenido y acceso a su carpeta de datos."""
import argparse
from getpass import getpass
from pathlib import Path
from app import connect, backup_database, now
from validation import login_key
from werkzeug.security import generate_password_hash


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True,help='Por ejemplo: data/demo o data/real')
    parser.add_argument('--nombre','--usuario',dest='nombre',required=True,help='Nombre usado para entrar')
    args=parser.parse_args()
    path=args.data/'llaves.sqlite3'
    if not path.is_file():
        raise SystemExit('No se encontró esa base de datos.')
    with connect(path) as db:
        matches=[row for row in db.execute('SELECT id,name FROM users') if login_key(row['name'])==login_key(args.nombre)]
        if len(matches)>1:
            raise SystemExit('Hay dos personas con ese nombre. Cambie uno desde Administración.')
        user=matches[0] if matches else None
    if not user:
        raise SystemExit('No existe ese usuario.')
    password=getpass('Nueva contraseña (al menos 10 caracteres): ')
    if len(password)<10 or password!=getpass('Repita la contraseña: '):
        raise SystemExit('Las contraseñas no coinciden o son demasiado cortas. No se hicieron cambios.')
    backup_database(path,args.data/'backups')
    with connect(path) as db:
        db.execute('UPDATE users SET password_hash=?,active=1,auth_version=auth_version+1 WHERE id=?',
                   (generate_password_hash(password,method='scrypt:16384:8:1'),user['id']))
        db.execute('INSERT INTO audit(actor,action,detail,at) VALUES (?,?,?,?)',
                   (user['id'],'recuperación','Recuperación local de acceso con el servidor detenido',now()))
    print('Acceso recuperado. Las sesiones anteriores de ese usuario se cerrarán.')


if __name__=='__main__':
    main()
