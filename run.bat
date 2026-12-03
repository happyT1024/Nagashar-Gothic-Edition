@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python nagashar.py
) else (
  py -3 nagashar.py
)
if errorlevel 1 pause
