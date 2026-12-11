import argparse
import logging
from pathlib import Path
import threading
import webbrowser

from waitress import serve
from app import create_app, backup_database


def main():
    parser=argparse.ArgumentParser(description='Control de llaves — versión de prueba 0.3')
    parser.add_argument('--demo',action='store_true',help='Usar datos ficticios en una carpeta separada')
    parser.add_argument('--host',default='127.0.0.1')
    parser.add_argument('--port',type=int,default=8080)
    parser.add_argument('--data',type=Path)
    parser.add_argument('--no-browser',action='store_true')
    args=parser.parse_args()
    app=create_app(args.data,args.demo)
    logging.basicConfig(level=logging.INFO)
    stop=threading.Event()
    def backups():
        while True:
            try:
                backup_database(app.config['DB_PATH'],app.config['DATA_DIR']/'backups')
            except Exception:
                logging.exception('No se pudo crear el respaldo automático. Revise espacio y permisos.')
            if stop.wait(24*60*60):
                return
    threading.Thread(target=backups,daemon=True).start()
    print(f'Control de llaves: http://127.0.0.1:{args.port}')
    print('Modo PRUEBA: datos ficticios.' if args.demo else 'Modo sin datos de ejemplo.')
    print('Para cerrar el sistema presione Ctrl+C en esta ventana.')
    if not args.no_browser:
        threading.Timer(1.5,lambda:webbrowser.open(f'http://127.0.0.1:{args.port}')).start()
    try:
        serve(app,host=args.host,port=args.port,threads=4,max_request_body_size=32768,channel_timeout=30)
    finally:
        stop.set()


if __name__=='__main__':
    main()
