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
:: Step 4: Install Python Requirements
:: -------------------------------
echo [4/7] Installing required Python packages...
cd /d "%~dp0backend"
python -m ensurepip --upgrade
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
cd /d "%~dp0"
echo ✅ Python packages installed. >> "%LOG_FILE%"
echo.

:: -------------------------------
:: Step 5: Initialize SQLite Database + Mock Data
:: -------------------------------
echo [5/7] Initializing SQLite database and inserting mock data...
cd /d "%~dp0backend\db"
python setup_db.py
cd /d "%~dp0"
echo ✅ Database setup complete. >> "%LOG_FILE%"
echo.

:: -------------------------------
:: Step 6: Start Backend
:: -------------------------------
echo [6/7] Starting backend server...
start "" /B cmd /c "cd /d %cd%\backend && python main.py"

echo Waiting for backend to start on port 5001...
:wait_loop
powershell -Command "$tcp=Test-NetConnection -ComputerName localhost -Port 5001; if ($tcp.TcpTestSucceeded) {exit 0} else {exit 1}" >nul 2>&1
if %errorlevel% NEQ 0 goto wait_loop
echo ✅ Backend is up!
echo ✅ Backend started. >> %LOG_FILE%
echo.

:: -------------------------------
:: Step 7: Start Frontend
:: -------------------------------
echo [7/7] Starting frontend (web-client)...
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
