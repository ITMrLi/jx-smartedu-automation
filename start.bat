@echo off
chcp 65001 >nul
title JX Learning Order System Launcher

echo ============================================
echo      JX SmartEdu - Learning Order System
echo ============================================
echo.

set "PROJECT_DIR=%~dp0"
cd /d "%PROJECT_DIR%"

REM -- Check Python --
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python and add to PATH.
    pause
    exit /b 1
)

REM -- Check frontend build --
if not exist "%PROJECT_DIR%frontend\dist\index.html" (
    echo [1/3] Frontend not built. Building now...
    where npm >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] npm not found. Please install Node.js.
        pause
        exit /b 1
    )
    if not exist "%PROJECT_DIR%frontend\node_modules" (
        echo       Installing frontend dependencies...
        pushd "%PROJECT_DIR%frontend"
        call npm install
        popd
    )
    pushd "%PROJECT_DIR%frontend"
    call npm run build
    popd
    if not exist "%PROJECT_DIR%frontend\dist\index.html" (
        echo [ERROR] Frontend build failed. Check output above.
        pause
        exit /b 1
    )
) else (
    echo [1/3] Frontend already built. Skipped.
)

REM -- Check port --
echo [2/3] Checking port 8867 ...
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8867" ^| findstr "LISTENING"') do (
    echo       Port used by PID %%p, terminating...
    taskkill /PID %%p /F >nul 2>&1
)
timeout /t 1 >nul

REM -- Start backend (serves frontend too) --
echo [3/3] Starting service on port 8867 ...
start "JX-Learning-Backend" /d "%PROJECT_DIR%" cmd /k "python -m uvicorn backend.main:app --host 127.0.0.1 --port 8867"

timeout /t 4 >nul
start "" "http://127.0.0.1:8867"

echo.
echo ============================================
echo   Started
echo   URL: http://127.0.0.1:8867
echo   Login: admin / admin123
echo ============================================
echo.
echo To stop: press Ctrl+C in the backend window, or close it.
echo Press any key to close this window...
pause >nul
