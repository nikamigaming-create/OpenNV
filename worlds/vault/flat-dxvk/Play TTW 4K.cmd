@echo off
setlocal
cd /d "%~dp0"
echo TTW   /   OpenNV flat playtest
echo Start Steam first. Keep this window open while playing.
echo Edit Flat.ini while the game is closed to change picture settings.
if not exist "launcher\playtest.py" (
  echo Use the installed copy in the local playtest folder.
  pause
  exit /b 1
)
"%ProgramFiles%\Git\bin\bash.exe" launcher/player.sh
if errorlevel 1 pause
