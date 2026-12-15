@echo off
cd /d "%~dp0"
py -3.12 -m pip install endplay==0.5.12
if errorlevel 1 (
  echo Dependency installation failed. Install Python 3.12 64-bit or follow README.
  pause
  exit /b 1
)
py -3.12 dds_server.py
pause
