@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 arm_preset_server.py
) else (
  python arm_preset_server.py
)
pause
