@echo off
rem Starts the Old Worlds Builder with a Python of its own, so nothing else on this PC changes.
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  py -3 -m venv .venv 2>nul || python -m venv .venv
)
if not exist "%PY%" (
  echo Python 3.11 or newer is missing. Install the 64-bit version from python.org and start this again.
  pause
  exit /b 1
)
"%PY%" -c "import numpy, PIL, pyffi" 2>nul || "%PY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 (
  echo The three Python packages could not be installed. The first start needs an internet connection.
  pause
  exit /b 1
)
"%PY%" -m worlds.classic.worlds %*
if errorlevel 1 pause
