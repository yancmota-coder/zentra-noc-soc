@echo off
setlocal
cd /d "%~dp0"

where node >nul 2>nul
if errorlevel 1 (
  for /d %%D in ("%LOCALAPPDATA%\NodeJS\node-v*-win-x64") do (
    if exist "%%~fD\node.exe" set "PATH=%%~fD;%PATH%"
  )
)

where node >nul 2>nul || (
  echo Node.js 20+ e npm nao encontrados. Instale o Node.js e abra novamente o terminal.
  exit /b 1
)

if not exist "backend\.venv" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv backend\.venv
  ) else (
    py -3.12 -m venv backend\.venv
    if errorlevel 1 py -3 -m venv backend\.venv
  )
  if errorlevel 1 exit /b 1
)
backend\.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 exit /b 1
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if errorlevel 1 exit /b 1
if not exist "backend\.env" copy backend\.env.example backend\.env
if not exist "frontend\.env" copy frontend\.env.example frontend\.env

cd /d "%~dp0frontend"
call npm install
if errorlevel 1 exit /b 1
echo Instalacao concluida. Execute start.bat para iniciar o ZENTRA.
