@echo off
rem Doctor Motors - stop what run.bat started (backend, periodic jobs and website windows).
chcp 65001 >nul
setlocal
set "PORT=8010"

taskkill /FI "WINDOWTITLE eq Doctor Motors backend*" /T /F >nul 2>&1 && echo stopped  backend window
taskkill /FI "WINDOWTITLE eq Doctor Motors jobs*" /T /F >nul 2>&1 && echo stopped  jobs window
taskkill /FI "WINDOWTITLE eq Doctor Motors website*" /T /F >nul 2>&1 && echo stopped  website window

rem A backend started another way still holds the port: stop whatever listens on it.
for %%q in (%PORT% 3010) do (
  for /f "tokens=5" %%p in ('netstat -ano ^| findstr /R /C:":%%q .*LISTENING"') do (
    taskkill /PID %%p /T /F >nul 2>&1 && echo stopped  process %%p on port %%q
  )
)
echo Doctor Motors is stopped.
endlocal
