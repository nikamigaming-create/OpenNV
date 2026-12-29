@echo off
setlocal
cd /d "%~dp0..\.."
echo THE LONG HAUL   /   Flat playtest
echo Start Steam first. Choose New. Keep this window open while playing.
python -B -u "%~dp0play_flat.py" --play
if errorlevel 1 pause
