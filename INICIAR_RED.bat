@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto preparar
echo Modo de prueba en red: base separada, inicialmente vacia.
echo Primero complete el alta del administrador desde esta PC central.
echo Mantenga abierta esta ventana mientras se usa el sistema.
".venv\Scripts\python.exe" run.py --host 0.0.0.0
pause
exit /b
:preparar
echo Primero ejecute PREPARAR.bat. Luego vuelva a abrir este archivo.
pause
