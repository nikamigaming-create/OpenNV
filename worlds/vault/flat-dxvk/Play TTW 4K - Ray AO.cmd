@echo off
setlocal
cd /d "%~dp0"
echo TTW   /   OpenNV flat playtest   /   Experimental ray-traced ambient occlusion
echo Start Steam first. Keep this window open while playing.
if not exist "lighting\ray.json" (
  echo Use the local playtest folder with the lighting build installed.
  pause
  exit /b 1
)
"%ProgramFiles%\Git\bin\bash.exe" launcher/player.sh --ray-ao
if errorlevel 1 pause
