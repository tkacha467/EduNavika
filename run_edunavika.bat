@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title EduNavika Launcher

echo =====================================================================
echo                    EDUNAVIKA APPLICATION LAUNCHER
echo       GSEB Standard 10, JEE Main, JEE Advanced ^& NEET UG Platform
echo =====================================================================
echo.

:: 0. Ensure Python and Node paths are available if installed in standard locations
set "PATH=%LOCALAPPDATA%\Programs\Python\Python311;%LOCALAPPDATA%\Programs\Python\Python311\Scripts;%ProgramFiles%\nodejs;%LOCALAPPDATA%\Microsoft\WinGet\Packages\OpenJS.NodeJS.LTS_Microsoft.Winget.Source_8wekyb3d8bbwe\node-v24.19.0-win-x64;%PATH%"

:: 1. Check Python / Virtual Environment
if exist "%~dp0.venv\Scripts\python.exe" goto :USE_VENV

echo [*] Virtual environment not found. Checking system Python...
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not in your PATH.
    echo Please ensure Python 3.11+ is installed.
    pause
    exit /b 1
)

echo [*] Creating virtual environment .venv ...
python -m venv "%~dp0.venv"
if errorlevel 1 (
    echo [ERROR] Failed to create virtual environment.
    pause
    exit /b 1
)

set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
echo [*] Installing required Python packages from requirements.txt ...
"%PYTHON_EXE%" -m pip install --upgrade pip setuptools wheel
"%PYTHON_EXE%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo [ERROR] Failed to install Python dependencies.
    pause
    exit /b 1
)
echo [OK] Python dependencies installed successfully.
goto :CHECK_PYTHON_VER

:USE_VENV
set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
echo [OK] Found virtual environment: .venv

:CHECK_PYTHON_VER
for /f "delims=" %%v in ('"%PYTHON_EXE%" --version') do echo [OK] Python runtime: %%v
echo.

:: 2. Check Node.js and npm
where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not found in your PATH.
    pause
    exit /b 1
)
for /f "delims=" %%v in ('node --version') do echo [OK] Node runtime: %%v

where npm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] npm is not found in your PATH.
    pause
    exit /b 1
)

:: 3. Install frontend dependencies if missing
if exist "%~dp0frontend\node_modules" goto :FRONTEND_READY
echo [*] Installing frontend dependencies: npm install ...
pushd "%~dp0frontend"
call npm install
if errorlevel 1 (
    popd
    echo [ERROR] npm install failed.
    pause
    exit /b 1
)
popd
echo [OK] Frontend dependencies installed.

:FRONTEND_READY
:: 4. Prepare isolated synthetic runtime SQLite DB (never copies real student PII from edunavika.db)
if not exist "%~dp0data" mkdir "%~dp0data"
set "RUNTIME_DB=%~dp0data\edunavika_runtime.db"
set "DATABASE_URL=sqlite:///%RUNTIME_DB:\=/%"
if "%ENV%"=="" set "ENV=development"
if /I "%ENV%"=="production" if "%SECRET_KEY%"=="" (
    echo [ERROR] Production mode requires an explicit SECRET_KEY environment variable.
    pause
    exit /b 1
)
if "%SECRET_KEY%"=="" (
    for /f "delims=" %%k in ('"%PYTHON_EXE%" -c "import secrets; print(secrets.token_hex(32))"') do set "SECRET_KEY=%%k"
)

echo [*] Ensuring Alembic migrations on runtime database: %RUNTIME_DB%
"%~dp0.venv\Scripts\alembic.exe" -c "%~dp0backend\alembic.ini" upgrade head
if errorlevel 1 (
    echo [ERROR] Alembic migration failed on runtime database.
    pause
    exit /b 1
)
echo [OK] Runtime database ready: %RUNTIME_DB%

:: 5. Configurable isolated EduNavika ports (default 8001 backend, 3000 frontend)
if "%EDUNAVIKA_BACKEND_PORT%"=="" set "EDUNAVIKA_BACKEND_PORT=8001"
if "%EDUNAVIKA_FRONTEND_PORT%"=="" set "EDUNAVIKA_FRONTEND_PORT=3000"
set "VITE_API_PROXY_TARGET=http://127.0.0.1:%EDUNAVIKA_BACKEND_PORT%"
set "VITE_PORT=%EDUNAVIKA_FRONTEND_PORT%"

for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%EDUNAVIKA_BACKEND_PORT% " ^| findstr "LISTENING"') do taskkill /f /pid %%a >nul 2>&1
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%EDUNAVIKA_FRONTEND_PORT% " ^| findstr "LISTENING"') do taskkill /f /pid %%a >nul 2>&1

echo.
echo =====================================================================
echo  Starting Backend and Frontend Services...
echo =====================================================================
echo.

:: 6. Launch Backend & Frontend in separate windows without broken nested quotes
start "EduNavika Backend" /D "%~dp0" cmd /k ""%PYTHON_EXE%" -m uvicorn backend.app.main:app --host 127.0.0.1 --port %EDUNAVIKA_BACKEND_PORT%"
start "EduNavika Frontend" /D "%~dp0frontend" cmd /k "npm run dev -- --host 127.0.0.1 --port %EDUNAVIKA_FRONTEND_PORT%"

:: 7. Poll backend /health until ready (up to 20s)
echo [*] Waiting for backend health check at http://127.0.0.1:%EDUNAVIKA_BACKEND_PORT%/health ...
set /a TRIES=0
:WAIT_HEALTH
set /a TRIES+=1
"%PYTHON_EXE%" -c "import urllib.request, sys; r=urllib.request.urlopen('http://127.0.0.1:%EDUNAVIKA_BACKEND_PORT%/health', timeout=1); sys.exit(0 if r.status==200 else 1)" >nul 2>&1
if not errorlevel 1 goto :HEALTH_OK
if %TRIES% GEQ 20 (
    echo [WARN] Backend did not respond within 20 seconds; check the EduNavika Backend window.
    goto :OPEN_BROWSER
)
timeout /t 1 /nobreak >nul
goto :WAIT_HEALTH

:HEALTH_OK
echo [OK] Backend is healthy.

:OPEN_BROWSER
echo [*] Opening application in browser: http://127.0.0.1:%EDUNAVIKA_FRONTEND_PORT%
start "" "http://127.0.0.1:%EDUNAVIKA_FRONTEND_PORT%"

echo.
echo =====================================================================
echo                    SERVICES ARE RUNNING!
echo =====================================================================
echo   * Frontend Web App:     http://127.0.0.1:%EDUNAVIKA_FRONTEND_PORT%
echo   * Backend REST API:     http://127.0.0.1:%EDUNAVIKA_BACKEND_PORT%/docs
echo   * Runtime Database:     %RUNTIME_DB%
echo.
echo  Keep this window open. Press any key to stop all EduNavika services.
echo =====================================================================
echo.
pause

call "%~dp0stop_edunavika.bat"
exit /b 0
