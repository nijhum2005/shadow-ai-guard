
@echo off
cd /d "%~dp0"

title Stop Shadow AI Guard

echo.
echo ========================================
echo       STOPPING SHADOW AI GUARD
echo ========================================
echo.

where docker >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker is not installed or available.
    pause
    exit /b 1
)

docker compose down

if errorlevel 1 (
    echo ERROR: Could not stop Shadow AI Guard.
    pause
    exit /b 1
)

echo.
echo Shadow AI Guard has been stopped.
echo Your database and saved records have been preserved.
echo.
pause
