@echo off
setlocal
title EduNavika Stopper

if "%EDUNAVIKA_BACKEND_PORT%"=="" set "EDUNAVIKA_BACKEND_PORT=8001"
if "%EDUNAVIKA_FRONTEND_PORT%"=="" set "EDUNAVIKA_FRONTEND_PORT=3000"

echo =====================================================================
echo                    STOPPING EDUNAVIKA SERVICES
echo =====================================================================
echo.

echo [*] Terminating EduNavika Backend (port %EDUNAVIKA_BACKEND_PORT%) and Frontend (port %EDUNAVIKA_FRONTEND_PORT%)...

taskkill /fi "WINDOWTITLE eq EduNavika Backend*" /f >nul 2>&1
taskkill /fi "WINDOWTITLE eq EduNavika Frontend*" /f >nul 2>&1

:: Only stop listeners on EduNavika's configured isolated ports (never port 8000 / 5173 / 5174)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%EDUNAVIKA_BACKEND_PORT% " ^| findstr "LISTENING"') do (
    taskkill /f /pid %%a >nul 2>&1
)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":%EDUNAVIKA_FRONTEND_PORT% " ^| findstr "LISTENING"') do (
    taskkill /f /pid %%a >nul 2>&1
)

echo [OK] All EduNavika backend and frontend services have been stopped.
ping 127.0.0.1 -n 3 >nul
exit /b 0
