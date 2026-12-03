@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0publish_to_github.ps1"
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo Publication failed. Read the PowerShell error above.
pause
exit /b %RC%
