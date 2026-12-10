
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
    echo Check Docker Desktop and try again.
    pause
    exit /b 1
)

echo.
echo Waiting for the dashboard and API...

for /L %%i in (1,1,30) do (
    curl.exe -fsS http://127.0.0.1:8600/_stcore/health >nul 2>&1
    if not errorlevel 1 (
        curl.exe -fsS http://127.0.0.1:8766/health >nul 2>&1
        if not errorlevel 1 goto app_ready
    )
    timeout /t 2 /nobreak >nul
)

echo ERROR: The application did not become ready.
echo Check the logs using: docker compose logs
pause
exit /b 1

:app_ready
echo.
echo Shadow AI Guard is ready!
echo Opening your dashboard...
start "" "http://127.0.0.1:8600"

echo.
echo You can close this window.
pause
