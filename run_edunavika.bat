@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
title EduNavika Launcher

echo =====================================================================
echo                    EDUNAVIKA APPLICATION LAUNCHER
echo       Standard 11-12 Science, JEE Main, JEE Advanced ^& NEET UG Platform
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
:: 4. Prepare isolated dedicated development SQLite DB (never touches protected DBs)
if not exist "%~dp0data" mkdir "%~dp0data"
if not exist "%~dp0data\demo" mkdir "%~dp0data\demo"
if not exist "%~dp0backups" mkdir "%~dp0backups"
set "RUNTIME_DB=%~dp0data\demo\edunavika_final_rc.db"
if /I "%RUNTIME_DB%"=="%~dp0edunavika.db" (
    echo [ERROR] Refusing to launch against protected database: %RUNTIME_DB%
    pause
    exit /b 1
)
if /I "%RUNTIME_DB%"=="%~dp0data\edunavika_runtime.db" (
    echo [ERROR] Refusing to launch against protected database: %RUNTIME_DB%
    pause
    exit /b 1
)
if /I "%RUNTIME_DB%"=="%~dp0data\ce3b_staging.db" (
    echo [ERROR] Refusing to launch against protected database: %RUNTIME_DB%
    pause
    exit /b 1
)
set "DATABASE_URL=sqlite:///%RUNTIME_DB:\=/%"
if "%ENV%"=="" set "ENV=demo"
set "ALLOW_DEV_DEMO_FIXTURES=true"
if /I "%ENV%"=="production" if "%SECRET_KEY%"=="" (
    echo [ERROR] Production mode requires an explicit SECRET_KEY environment variable.
    pause
    exit /b 1
)
if /I not "%ENV%"=="production" (
    echo [*] Ensuring persistent local .env development secret configuration...
    "%PYTHON_EXE%" -m backend.scripts.ensure_dev_env
    if errorlevel 1 (
        echo [ERROR] Failed to initialize local .env configuration.
        pause
        exit /b 1
    )
)
if "%SECRET_KEY%"=="" (
    for /f "usebackq tokens=1,* delims==" %%a in ("%~dp0.env") do (
        if /I "%%a"=="SECRET_KEY" set "SECRET_KEY=%%b"
    )
)
if "!SECRET_KEY!"=="" (
    echo [ERROR] SECRET_KEY is missing from environment and .env. Aborting startup.
    pause
    exit /b 1
)
echo [OK] Selected development database: %RUNTIME_DB%

echo [*] Checking Alembic revision on development database: %RUNTIME_DB%
set "CURRENT_REV=NONE"
set "HEAD_REV=UNKNOWN"
if exist "%RUNTIME_DB%" (
    for /f "delims=" %%r in ('.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect(r'%RUNTIME_DB%'); rows=c.execute('SELECT version_num FROM alembic_version').fetchall(); print(rows[0][0] if rows else 'NONE'); c.close()" 2^>nul') do set "CURRENT_REV=%%r"
)
for /f "tokens=1" %%h in ('.venv\Scripts\alembic.exe -c backend\alembic.ini heads 2^>nul') do set "HEAD_REV=%%h"
echo [OK] Development DB revision: !CURRENT_REV! (head: !HEAD_REV!)

if /I "!CURRENT_REV!"=="!HEAD_REV!" goto :DB_READY
if exist "%RUNTIME_DB%" (
    echo [*] Pending migration detected. Creating safety backup in backups\ before upgrade...
    "%PYTHON_EXE%" -c "import sqlite3, datetime; ts=datetime.datetime.now().strftime('%%Y%%m%%d_%%H%%M%%S'); s=sqlite3.connect(r'%RUNTIME_DB%'); d=sqlite3.connect(r'%~dp0backups\edunavika_runtime_pre_launch_' + ts + '.db'); s.backup(d); d.close(); s.close()"
    if errorlevel 1 (
        echo [ERROR] Failed to create pre-migration backup. Aborting startup.
        pause
        exit /b 1
    )
)
echo [*] Applying Alembic upgrade head on development database...
"%~dp0.venv\Scripts\alembic.exe" -c "%~dp0backend\alembic.ini" upgrade head
if errorlevel 1 (
    echo [ERROR] Alembic migration failed on development database.
    pause
    exit /b 1
)
:DB_READY
echo [*] Ensuring academic standards and development accounts are seeded...
"%PYTHON_EXE%" -m backend.scripts.init_dev_db --db-path "%RUNTIME_DB%"
if errorlevel 1 (
    echo [ERROR] Development database initialization/seeding failed. Aborting startup.
    pause
    exit /b 1
)
echo [OK] Development database ready: %RUNTIME_DB%

:: 5. Optional read-only check for local Ollama runtime (Copilot fallback stays active if offline)
set "OLLAMA_STATUS=OFFLINE (using DETERMINISTIC_GROUNDED fallback)"
"%PYTHON_EXE%" -c "import urllib.request, sys; r=urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=1); sys.exit(0 if r.status==200 else 1)" >nul 2>&1
if not errorlevel 1 set "OLLAMA_STATUS=ONLINE (http://127.0.0.1:11434)"
echo [OK] Local AI (Ollama): !OLLAMA_STATUS!

:: 6. Configurable isolated EduNavika ports (default 8001 backend, 3000 frontend)
::    Avoids 8000 (ChurnLens), 5173 (NastaGhar), and 5174.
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

:: 7. Launch Backend & Frontend in separate windows
start "EduNavika Backend" /D "%~dp0" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port %EDUNAVIKA_BACKEND_PORT%"
start "EduNavika Frontend" /D "%~dp0frontend" cmd /k "npm run dev -- --host 127.0.0.1 --port %EDUNAVIKA_FRONTEND_PORT%"

:: 8. Poll backend /health until ready (up to 25s)
echo [*] Waiting for backend health check at http://127.0.0.1:%EDUNAVIKA_BACKEND_PORT%/health ...
set /a TRIES=0
:WAIT_HEALTH
set /a TRIES+=1
"%PYTHON_EXE%" -c "import urllib.request, sys; r=urllib.request.urlopen('http://127.0.0.1:%EDUNAVIKA_BACKEND_PORT%/health', timeout=1); sys.exit(0 if r.status==200 else 1)" >nul 2>&1
if not errorlevel 1 goto :HEALTH_OK
if !TRIES! GEQ 25 (
    echo [WARN] Backend did not respond within 25 seconds; check the EduNavika Backend window.
    goto :OPEN_BROWSER
)
ping 127.0.0.1 -n 2 >nul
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
echo   * Local AI (Ollama):    !OLLAMA_STATUS!
echo.
echo  Keep this window open. Press any key to stop all EduNavika services.
echo =====================================================================
echo.
pause

call "%~dp0stop_edunavika.bat"
exit /b 0
