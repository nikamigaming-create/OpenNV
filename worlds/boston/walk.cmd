@echo off
rem walk.cmd <folder of baked versions> <version> [more versions]: walks each in a private New Vegas, one after the other, in the shared queue.
rem Start it from a real terminal, not from inside another program: the game looks for Steam. OPENNV is the main checkout.
rem FC_BOSTON_GRAPHICS, if set, is the folder of our own graphics layer. Those walks are kept apart as <version>-layer, with FC_BOSTON_SMOOTH=1 as <version>-layer-smooth.
setlocal
if "%OPENNV%"=="" set OPENNV=D:\code\OpenNV
set HERE=%~dp0.
set BAKED=%~f1
set FC_BOSTON_ROUTE=%BAKED%\route.json
if not exist "%FC_BOSTON_ROUTE%" set FC_BOSTON_ROUTE=%BAKED%\..\route.json
set FC_BOSTON_DRAWS=%BAKED%\draws
if not exist "%FC_BOSTON_DRAWS%" set FC_BOSTON_DRAWS=%BAKED%\..\draws
set FC_BOSTON_FOLK=
if exist "%BAKED%\folk" set FC_BOSTON_FOLK=%BAKED%\folk
set FC_BOSTON_OUT=%BAKED%\walks
set PYTHONIOENCODING=utf-8
set WIRE=%OPENNV%\local\boston-wire
robocopy "%~dp0..\vault\game-wire" "%WIRE%" *.py *.txt *.hpp *.html /njh /njs /nfl /ndl /np >nul
robocopy "%OPENNV%\local\game-wire\obj\timing" "%WIRE%\obj\timing" /e /njh /njs /nfl /ndl /np >nul
if not exist "%FC_BOSTON_OUT%" mkdir "%FC_BOSTON_OUT%"
set LAYERED=
if not "%FC_BOSTON_GRAPHICS%"=="" set LAYERED=-layer
if "%LAYERED%"=="-layer" if "%FC_BOSTON_SMOOTH%"=="1" set LAYERED=-layer-smooth
:next
shift /1
if "%~1"=="" goto done
set FC_BOSTON=%BAKED%\%~1
set FC_BOSTON_REFERENCE=
if "%~1"=="light" set FC_BOSTON_REFERENCE=1
echo %~1
"C:\Program Files\Git\bin\bash.exe" "%OPENNV%/local/bench/lane.sh" 18 9 python -B -u "%WIRE%\private_run.py" boston_walk --trials "%HERE%" --hall "%OPENNV%\local\map-world\hall-check" --target ttw > "%FC_BOSTON_OUT%\%~1%LAYERED%.log" 2>&1
echo %~1 ended %errorlevel%
goto next
:done
echo WALKS_DONE
