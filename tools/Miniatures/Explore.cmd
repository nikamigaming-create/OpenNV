@echo off
powershell.exe -NoProfile -File "%~dp0Explore.ps1"
if errorlevel 1 pause
