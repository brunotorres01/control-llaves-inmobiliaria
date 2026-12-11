@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto preparar
".venv\Scripts\python.exe" run.py --demo
pause
exit /b
:preparar
echo Primero ejecute PREPARAR.bat. Luego vuelva a abrir este archivo.
pause
