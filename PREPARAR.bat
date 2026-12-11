@echo off
setlocal
cd /d "%~dp0"
echo Preparando Control de llaves...
echo Necesita Python 3.11 o posterior e Internet para esta primera preparacion.
if exist ".venv\Scripts\python.exe" goto instalar
py -3 -m venv .venv
if not errorlevel 1 goto instalar
python -m venv .venv
if errorlevel 1 goto error
:instalar
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3, 11), 'Se requiere Python 3.11 o posterior'"
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
echo.
echo Listo. Ahora abra INICIAR_PRUEBA.bat para usar datos ficticios.
pause
exit /b 0
:error
echo.
echo No se pudo completar la preparacion. Revise el mensaje anterior.
echo Si falta Python, instalelo desde https://www.python.org/downloads/windows/
echo y vuelva a ejecutar este archivo.
pause
exit /b 1
