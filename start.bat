@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  for /d %%D in ("%LOCALAPPDATA%\NodeJS\node-v*-win-x64") do (
    if exist "%%~fD\node.exe" set "PATH=%%~fD;%PATH%"
  )
)

if not exist "backend\.venv\Scripts\uvicorn.exe" (
  echo Execute install.bat primeiro.
  exit /b 1
)
if not exist "frontend\node_modules" (
  echo Dependencias do frontend ausentes. Execute install.bat.
  exit /b 1
)
where node >nul 2>nul || (
  echo Node.js nao encontrado. Execute install.bat depois de instalar o Node.js.
  exit /b 1
)

start "ZENTRA API" /d "%~dp0backend" cmd /d /c ".venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000"
timeout /t 2 /nobreak >nul
start "ZENTRA Dashboard" /d "%~dp0frontend" cmd /d /c "npm run dev -- --host 0.0.0.0"

echo ZENTRA iniciado: dashboard http://localhost:5173 ^| API http://localhost:8000/docs
