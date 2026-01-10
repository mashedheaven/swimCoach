@echo off
setlocal enabledelayedexpansion
title Swim Sensei Full Setup

:: ----------------------------------------
:: Setup log
:: ----------------------------------------
set LOG_FILE=%~dp0setup-run.log
echo. > "%LOG_FILE%"
echo [%date% %time%] Swim Sensei Setup Log > "%LOG_FILE%"
echo ===================== >> "%LOG_FILE%"
echo.

:: -------------------------------
:: Step 1: Check Chocolatey
:: -------------------------------
echo [1/8] Checking Chocolatey installation...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_choco.ps1"
if %errorlevel% NEQ 0 (
    echo ❌ Chocolatey installation failed. Please check install_choco.ps1 or install manually. >> "%LOG_FILE%"
    pause
    exit /b
)
echo ✅ Chocolatey check complete. >> "%LOG_FILE%"
echo.

:: -------------------------------
:: Step 2: Check Node.js
:: -------------------------------
echo [2/8] Checking Node.js installation...
where node >nul 2>&1
if %errorlevel% EQU 0 (
    for /f "delims=" %%v in ('node --version') do (
        echo ✅ Node.js detected: %%v
        echo ✅ Node.js detected: %%v >> "%LOG_FILE%"
    )
) else (
    echo ❌ Node.js not found. Please install Node.js LTS manually.
    echo ❌ Node.js not found. Please install Node.js LTS manually. >> "%LOG_FILE%"
    pause
    exit /b
)

where npm >nul 2>&1
if %errorlevel% EQU 0 (
    for /f "delims=" %%v in ('npm --version') do (
        echo ✅ npm detected: %%v
        echo ✅ npm detected: %%v >> "%LOG_FILE%"
    )
) else (
    echo ⚠️ npm not found. Please verify Node.js installation. >> "%LOG_FILE%"
)
echo.

:: -------------------------------
:: Step 3: Check Python 3.11
:: -------------------------------
echo [3/8] Checking Python 3.11 installation...
python --version >nul 2>&1
if %errorlevel% NEQ 0 (
    echo ❌ Python not found. Please install Python 3.11 manually.
    echo ❌ Python not found. Please install Python 3.11 manually. >> "%LOG_FILE%"
    pause
    exit /b
) else (
    for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PY_VER=%%v
    echo ✅ Python version detected: %PY_VER%
    echo ✅ Python version detected: %PY_VER% >> "%LOG_FILE%"
    echo %PY_VER% | find "3.11" >nul
    if %errorlevel% NEQ 0 (
        echo ⚠️ Python 3.11 not detected. Please install Python 3.11 manually.
        echo ⚠️ Python 3.11 not detected. Please install Python 3.11 manually. >> "%LOG_FILE%"
        pause
        exit /b
    )
)
echo.

:: -------------------------------
:: Step 4: Check PostgreSQL
:: -------------------------------
echo [4/8] Checking PostgreSQL installation...
where psql >nul 2>&1
if %errorlevel% NEQ 0 goto install_postgres
echo ✅ PostgreSQL already installed.
goto pg_done

:install_postgres
echo ⚠ PostgreSQL not found. Installing PostgreSQL 17 silently...
if not exist postgres17_installer.exe (
    echo Downloading PostgreSQL 17 installer...
    powershell -Command "Invoke-WebRequest -Uri 'https://get.enterprisedb.com/postgresql/postgresql-17.0-1-windows-x64.exe' -OutFile 'postgres17_installer.exe'"
)
echo Installing...
start /wait "" postgres17_installer.exe --unattendedmodeui none --superpassword admin --servicename postgresql --serverport 5432 --datadir "C:\Program Files\PostgreSQL\17\data" --no-stack-builder
echo ✅ PostgreSQL 17 installed!

:pg_done
echo ✅ PostgreSQL check complete. >> "%LOG_FILE%"
echo.

:: -------------------------------
:: Step 5: Install Python Requirements
:: -------------------------------
echo [5/8] Installing required Python packages...
cd /d "%~dp0backend"
python -m ensurepip --upgrade
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
cd /d "%~dp0"
echo ✅ Python packages installed. >> "%LOG_FILE%"
echo.

:: -------------------------------
:: Step 6: Initialize Database + Mock Data
:: -------------------------------
echo [6/8] Initializing database and inserting mock data...
cd /d "%~dp0backend\db"
python setup_db.py
cd /d "%~dp0"
echo ✅ Database setup complete. >> "%LOG_FILE%"
echo.

:: -------------------------------
:: Step 7: Start Backend
:: -------------------------------
echo [7/8] Starting backend server...
start "" /B cmd /c "cd /d %cd%\backend && python main.py"

echo Waiting for backend to start on port 5000...
:check_backend
timeout /t 2 >nul
powershell -Command "$tcp=Test-NetConnection -ComputerName localhost -Port 5000; if ($tcp.TcpTestSucceeded) {exit 0} else {exit 1}"
if %errorlevel% NEQ 0 goto check_backend
echo ✅ Backend is up!
echo ✅ Backend started. >> %LOG_FILE%
echo.

:: -------------------------------
:: Step 8: Start Frontend
:: -------------------------------
echo [8/8] Starting frontend (web-client)...
start cmd /k "cd /d %cd%\web-client && npm install && npm run dev"

timeout /t 5 >nul
start "" "http://localhost:5173"
echo ✅ Frontend started. Browser opened. >> %LOG_FILE%
echo.

:: -------------------------------
:: Finish
:: -------------------------------
echo ===========================================
echo ✅ Swim Sensei setup complete!
echo ✅ Check %LOG_FILE% for full installation details.
pause
endlocal
