@echo off
rem Doctor Motors - production build
rem   Double-click: starts the backend (http://localhost:8010), the periodic jobs and the website
rem   (http://localhost:3010), waits until both answer, then opens the site in Microsoft Edge.
rem   run-prod.bat --demo   also loads the demo data first (DEBUG only; safe to repeat).
rem   Stop everything with stop.bat.
rem   Production: the website is built once (about a minute) and served optimised - fast first load.
rem   Run this again after changing frontend code (it rebuilds).
chcp 65001 >nul
setlocal EnableExtensions
title Doctor Motors - starting
set "ROOT=%~dp0"
set "PY=%ROOT%backend\.venv\Scripts\python.exe"
set "PORT=8010"
set "WEB_PORT=3010"
set "SITE=http://localhost:%WEB_PORT%/ar"

echo.
echo  Doctor Motors  -  production build
echo  ----------------------------------------------------------
if not exist "%PY%" (
  echo  [!] backend\.venv not found. Create it first - see README "Run locally".
  goto :failed
)
if not exist "%ROOT%backend\.env" (
  echo  [!] backend\.env not found. Copy backend\.env.example to backend\.env and fill it in.
  goto :failed
)
if not exist "%ROOT%frontend\node_modules" (
  echo  [!] frontend\node_modules not found. Open a terminal in "frontend" and run: npm install
  goto :failed
)

rem ---- already running? then just open the site --------------------------------------------------------
set "BACK_UP="
set "WEB_UP="
netstat -ano | findstr /R /C:":%PORT% .*LISTENING" >nul && set "BACK_UP=1"
netstat -ano | findstr /R /C:":%WEB_PORT% .*LISTENING" >nul && set "WEB_UP=1"

echo  [1/4] Database
pushd "%ROOT%backend"
"%PY%" manage.py migrate --no-input >nul || (echo  [!] Database migration failed - is PostgreSQL running? & popd & goto :failed)
if /i "%~1"=="--demo" (
  set PYTHONIOENCODING=utf-8
  "%PY%" -m tools.demo.seed_demo || (popd & goto :failed)
)
popd

echo  [2/4] Backend
if defined BACK_UP (
  echo        already running on port %PORT%
) else (
  start "Doctor Motors backend" /min /D "%ROOT%backend" cmd /k ""%PY%" manage.py runserver %PORT%"
  start "Doctor Motors jobs" /min /D "%ROOT%backend" cmd /k "set PYTHONIOENCODING=utf-8&& "%PY%" -m config.scheduler"
)
call :wait "http://127.0.0.1:%PORT%/api/v1/branches/" 60 || (echo  [!] The backend did not answer - see the "Doctor Motors backend" window. & goto :failed)
echo        ready  http://localhost:%PORT%/api/v1/

echo  [3/4] Website
if defined WEB_UP (
  echo        already running on port %WEB_PORT%
) else (
  echo        building the website - this takes about a minute...
  pushd "%ROOT%frontend"
  call npm run build >"%TEMP%\doctor-motors-build.log" 2>&1 || (echo  [!] The build failed - see %TEMP%\doctor-motors-build.log & popd & goto :failed)
  popd
  start "Doctor Motors website" /min /D "%ROOT%frontend" cmd /k "npm run start"
)
call :wait "http://127.0.0.1:%WEB_PORT%/ar" 60 || (echo  [!] The website did not answer - see the "Doctor Motors website" window. & goto :failed)
echo        ready  %SITE%

echo  [4/4] Opening Microsoft Edge
rem Edge is registered under App Paths on every Windows 10/11; fall back to the default browser otherwise.
start "" msedge "%SITE%" 2>nul || start "" "%SITE%"
echo.
echo  Doctor Motors is running.
echo     website  %SITE%
echo     backend  http://localhost:%PORT%/api/v1/   (docs: /api/docs/)
echo  The servers keep running in their own (minimised) windows; stop them with stop.bat.
echo  This window closes by itself in 15 seconds.
timeout /t 15 >nul
endlocal
exit /b 0

rem ---- :wait URL SECONDS  -  polls until the URL answers with any HTTP status (the first page compiles) --------
:wait
set /a "LEFT=%~2"
:wait_loop
for /f %%c in ('curl.exe -s -o nul -m 20 -w "%%{http_code}" "%~1" 2^>nul') do set "CODE=%%c"
if defined CODE if not "%CODE%"=="000" (set "CODE=" & exit /b 0)
set "CODE="
set /a "LEFT-=2"
if %LEFT% LEQ 0 exit /b 1
timeout /t 2 /nobreak >nul
goto :wait_loop

:failed
echo.
echo  Something went wrong - read the message above. Press any key to close this window.
pause >nul
endlocal
exit /b 1
