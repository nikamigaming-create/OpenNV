@echo off
rem self.cmd <folder of baked versions>, or self.cmd <results folder> <journey.json>.
rem Start it from a real terminal, not from inside another program: the game looks for Steam. OPENNV is the main checkout.
setlocal
if "%OPENNV%"=="" set OPENNV=D:\code\OpenNV
set HERE=%~dp0.
set BAKED=%~f1
set "FC_BOSTON_JOURNEY=%~f2"
if "%FC_BOSTON_JOURNEY%"=="" (
    set "FC_BOSTON=%BAKED%\melded"
    set "FC_BOSTON_ROUTE=%BAKED%\route.json"
    set "FC_BOSTON_OUT=%BAKED%\walks"
) else (
    set "FC_BOSTON_OUT=%BAKED%"
)
set PYTHONIOENCODING=utf-8
set WIRE=%OPENNV%\local\boston-wire
if not exist "%FC_BOSTON_OUT%" mkdir "%FC_BOSTON_OUT%"
robocopy "%~dp0..\vault\game-wire" "%WIRE%" *.py *.txt *.hpp *.html /njh /njs /nfl /ndl /np >nul
robocopy "%OPENNV%\local\game-wire\obj\timing" "%WIRE%\obj\timing" /e /njh /njs /nfl /ndl /np >nul
"C:\Program Files\Git\bin\bash.exe" "%OPENNV%/local/bench/lane.sh" 18 9 python -B -u "%WIRE%\private_run.py" boston_self --trials "%HERE%" --hall "%OPENNV%\local\map-world\hall-check" --target ttw > "%FC_BOSTON_OUT%\self.log" 2>&1
echo self ended %errorlevel%
