@echo off
powershell.exe -NoProfile -File "%~dp0Fly.ps1"
if errorlevel 1 pause
