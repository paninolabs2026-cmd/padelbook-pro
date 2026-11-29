@echo off
title PADELBOOK PRO
cd /d "%~dp0"

echo ==============================================
echo   PADELBOOK PRO  -  Desarrollado por Panino Labs
echo ==============================================
echo.

set JWT_SECRET=cambia-esta-clave-larga-123
set SUPERADMIN_EMAIL=root@padelbook.pro
set SUPERADMIN_PASSWORD=MiClave12345

if not exist "backend\venv" (
  echo Preparando backend la primera vez...
  python -m venv backend\venv
  call backend\venv\Scripts\python -m pip install -r backend\requirements.txt
)
if not exist "frontend\node_modules" (
  echo Preparando frontend la primera vez...
  pushd frontend
  call npm install
  popd
)

start "PADELBOOK - Backend" /D "%~dp0backend" cmd /k venv\Scripts\python -m uvicorn app.main:app --port 8000
start "PADELBOOK - Frontend" /D "%~dp0frontend" cmd /k npm run dev

echo Esperando a que arranque...
timeout /t 8 /nobreak >nul
start http://localhost:5173
echo.
echo Listo. Para parar, cierra las dos ventanas negras.
pause
