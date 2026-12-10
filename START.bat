@echo off
setlocal
cd /d "%~dp0"

title Shadow AI Guard

echo.
echo ========================================
echo          SHADOW AI GUARD
echo ========================================
echo.

where docker >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker Desktop is not installed.
    echo Please install Docker Desktop first.
    pause
    exit /b 1
)

docker info >nul 2>&1
if errorlevel 1 (
    echo Starting Docker Desktop...

    if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" (
        start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
    ) else (
        echo ERROR: Could not find Docker Desktop.
        pause
        exit /b 1
    )

    echo Waiting for Docker to become ready...

    for /L %%i in (1,1,60) do (
        docker info >nul 2>&1 && goto docker_ready
        timeout /t 2 /nobreak >nul
    )

    echo ERROR: Docker did not start in time.
    pause
    exit /b 1
)

:docker_ready
if not exist .env (
    echo Creating your Pi-hole password...
    echo PIHOLE_PASSWORD=Sag%RANDOM%%RANDOM%%RANDOM%>.env
)

echo Checking project configuration...

docker compose config -q
if errorlevel 1 (
    echo ERROR: Docker configuration is invalid.
    pause
    exit /b 1
)

echo Starting Shadow AI Guard...
docker compose up -d --build

if errorlevel 1 (
    echo ERROR: Shadow AI Guard could not start.
    echo If the message above mentions port 53, another program is using it.
    pause
    exit /b 1
)

echo.
echo Waiting for the dashboard and API...

for /L %%i in (1,1,30) do (
    curl.exe -fsS http://127.0.0.1:8600/_stcore/health >nul 2>&1
    if not errorlevel 1 (
        curl.exe -fsS http://127.0.0.1:8766/health