@echo off
rem Double-click this file. The first start takes a few minutes while it installs.
cd /d "%~dp0"
set PY=
py -3 --version >nul 2>nul && set PY=py -3
if not defined PY (python --version >nul 2>nul && set PY=python)
if not defined PY (
  echo Python is missing. Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo Install failed. Copy the lines above and send them to Claude.
  pause
  exit /b 1
)
if not defined BLINK_REVIEWER_KEY set BLINK_REVIEWER_KEY=demo
set BLINK_OPEN=1
.venv\Scripts\python app.py
pause
