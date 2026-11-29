@echo off
cd /d "%~dp0"
python --version >nul 2>nul
if %errorlevel%==0 (set PY=python) else (set PY=py)
%PY% interfaz.py
if errorlevel 1 pause
