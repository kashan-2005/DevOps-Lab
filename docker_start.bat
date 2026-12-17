@echo off
cd /d "%~dp0"
docker info >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop is not running.
  echo Open Docker Desktop, wait until it shows "Engine running", then run this file again.
  pause
  exit /b 1
)
echo === Building and starting the 3 containers (first time takes 5-10 minutes) ===
docker compose up -d --build --wait
if errorlevel 1 (
  echo.
  echo Something failed. Last log lines:
  docker compose logs --tail 40
  pause
  exit /b 1
)
echo.
docker compose ps
echo.
echo Website : http://localhost:8080
echo PHP API : http://localhost:8000/api/health
start http://localhost:8080
pause
