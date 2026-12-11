"""Restaura un respaldo solo con el servidor detenido. Conserva una copia previa."""
import argparse
from pathlib import Path
import sqlite3
from app import backup_database


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('respaldo',type=Path)
    parser.add_argument('--data',type=Path,required=True)
    args=parser.parse_args()
    source=args.respaldo.resolve()
    target=(args.data/'llaves.sqlite3').resolve()
    if not source.is_file() or source==target:
        raise SystemExit('Elija un respaldo existente distinto de la base activa.')
    with sqlite3.connect(f'{source.as_uri()}?mode=ro',uri=True) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise SystemExit('El respaldo no pasó la comprobación de integridad.')
        version=db.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        if not version or version[0] not in ('1','2'):
            raise SystemExit('El respaldo no corresponde a esta versión del sistema.')
        mode=db.execute("SELECT value FROM meta WHERE key='mode'").fetchone()[0]
        if target.is_file():
            with sqlite3.connect(f'{target.as_uri()}?mode=ro',uri=True) as current:
                target_mode=current.execute("SELECT value FROM meta WHERE key='mode'").fetchone()[0]
            if target_mode!=mode:
                raise SystemExit('No se puede mezclar una base de prueba con una real.')
        print('Servidor detenido: compruebe que no hay ninguna ventana del sistema ejecutándose.')
        print(f'Se restaurará el respaldo en: {target}')
        if input('Escriba RESTAURAR para continuar: ')!='RESTAURAR':
            raise SystemExit('Cancelado; no se hicieron cambios.')
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.is_file():
            before=backup_database(target,target.parent/'backups')
            print(f'Copia previa conservada: {before.name}')
        with sqlite3.connect(target) as destination:
            db.backup(destination)
    # Una nueva clave de sesión cierra todos los accesos anteriores al restaurar.
    import secrets
    (target.parent/'session.key').write_text(secrets.token_hex(32))
    print('Respaldo restaurado. Inicie el sistema e ingrese nuevamente.')


if __name__=='__main__':
    main()
