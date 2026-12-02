@echo off
REM Carsystem Conecta (Mesa B-05) - arranque con un solo comando (Windows)
REM   iniciar.bat              instala, prepara .env, crea la base, carga los CSV, respalda y levanta la API
REM   iniciar.bat --reiniciar  guarda la base actual en respaldos\ y la vuelve a crear desde los CSV
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1

set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>nul
if errorlevel 1 (
  echo No se encontro Python 3.10 o superior. Instalelo desde https://www.python.org/downloads/ y marque "Add python.exe to PATH".
  goto error
)

echo [1/5] Entorno virtual e instalacion de dependencias
if not exist .venv\Scripts\python.exe (
  %PY% -m venv .venv || goto error
)
call .venv\Scripts\activate.bat || goto error
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet || goto error

echo [2/5] Variables de entorno (.env)
python scripts\preparar_env.py || goto error

echo [3/5] Base SQLite (carsystem.db) y carga de los 9 CSV de datos\
python scripts\cargar_csv.py %1 || goto error

echo [4/5] Respaldo de la base (control 7)
python scripts\respaldo.py || goto error

echo [5/5] API en marcha (Ctrl+C para detener). Abra http://127.0.0.1:8000
python scripts\servir.py
goto :eof

:error
echo.
echo Ocurrio un error durante el arranque. Revise el mensaje anterior.
pause
exit /b 1
