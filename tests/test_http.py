"""Comprueba el servidor Waitress real; no depende de un navegador instalado."""
import http.cookiejar
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor


class RealServer(unittest.TestCase):
    def test_complete_http_workflow(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
                port=sock.getsockname()[1]
            server=subprocess.Popen([sys.executable,str(root/'run.py'),'--demo','--no-browser','--port',str(port),'--data',temp],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                opener=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
                base=f'http://127.0.0.1:{port}'
                for _ in range(100):
                    try:
                        page=opener.open(base+'/setup',timeout=1).read().decode()
                        break
                    except URLError:
                        if server.poll() is not None:
                            self.fail('El servidor terminó antes de iniciar.')
                        time.sleep(.05)
                else:
                    self.fail('El servidor no inició dentro del tiempo esperado.')
                token=re.search(r'name="csrf" value="([^"]+)"',page).group(1)
                page=opener.open(base+'/setup',urlencode({'csrf':token,'nombre':'Admin HTTP','usuario':'http','contrasena':'PruebaHTTP2026'}).encode(),timeout=3).read().decode()
                self.assertIn('Tablero de llaves',page)
                token=re.search(r'name="csrf" value="([^"]+)"',page).group(1)
                page=opener.open(base+'/propiedades/2/prestar',urlencode({'csrf':token,'juego':'2','nombre':'Persona HTTP','documento':'12345672','telefono':'099000000','observaciones':'Prueba de servidor real'}).encode(),timeout=3).read().decode()
                self.assertIn('Persona HTTP',page)
                board=opener.open(base+'/',timeout=3).read().decode()
                self.assertIn('1 de 2 disponibles',board)
                result=opener.open(base+'/propiedades/2/devolver',urlencode({'csrf':token,'movimiento':'1','observaciones':'Completo'}).encode(),timeout=3)
                self.assertEqual(result.status,200)
                history=opener.open(base+'/historial',timeout=3).read().decode()
                self.assertIn('Devuelta',history)
                self.assertIn('Admin HTTP',history)
                with opener.open(base+'/static/app.css',timeout=3) as response:
                    self.assertEqual(response.status,200)
                    self.assertIn('text/css',response.headers['Content-Type'])
            finally:
                server.terminate()
                server.wait(timeout=5)


if __name__=='__main__':
    unittest.main()
