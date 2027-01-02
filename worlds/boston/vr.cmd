@echo off
rem vr.cmd <folder of baked versions> [film|plain] ["takes"]: the melded block in the VR edition with a simulated headset, in the shared queue.
rem film: also films takes with both hands, all three unless some are named: street (a walk), square (people round a fire), guest (one of Fallout 4's people), wrist (the Wrist-Boy), machine (a tap on a cigarette machine). plain: without ray tracing. The renderer comes out of the player's own archive into a throwaway folder.
rem A folder folk beside the versions (people.py) puts people into the block. PLACE is the place in the queue: 18 unless the owner lets this run go first.
rem Start it from a real terminal, not from inside another program: the game looks for Steam. OPENNV is the main checkout.
setlocal
if "%OPENNV%"=="" set OPENNV=D:\code\OpenNV
set HERE=%~dp0.
set BAKED=%~f1
set FC_BOSTON=%BAKED%\melded
set FC_BOSTON_QUEST=
if exist "%BAKED%\hunt" set FC_BOSTON_QUEST=%BAKED%\hunt
set FC_BOSTON_FOLK=
if exist "%BAKED%\folk" set FC_BOSTON_FOLK=%BAKED%\folk
set FC_BOSTON_OUT=%BAKED%\walks
set FC_BOSTON_NAME=vr
if "%~2"=="plain" set FC_BOSTON_NAME=vr-plain
set FC_RAY=on
if "%~2"=="film" set FC_BOSTON_FILM=street wrist machine
if "%~2"=="film" if not "%~3"=="" set FC_BOSTON_FILM=%~3
if "%~2"=="film" set FC_QA_REPEATS=.6
if "%~2"=="plain" set FC_RAY=off
if "%PLACE%"=="" set PLACE=18
set PYTHONIOENCODING=utf-8
set WIRE=%OPENNV%\local\boston-wire
if not exist "%FC_BOSTON_OUT%" mkdir "%FC_BOSTON_OUT%"
robocopy "%~dp0..\vault\game-wire" "%WIRE%" *.py *.txt *.hpp *.html /njh /njs /nfl /ndl /np >nul
robocopy "%OPENNV%\local\game-wire\obj\timing" "%WIRE%\obj\timing" /e /njh /njs /nfl /ndl /np >nul
"C:\Program Files\Git\bin\bash.exe" "%OPENNV%/local/bench/lane.sh" %PLACE% 9 python -B -u "%WIRE%\private_run.py" boston_vr --trials "%HERE%" --hall "%OPENNV%\local\map-world\hall-check" --target ttw > "%FC_BOSTON_OUT%\%FC_BOSTON_NAME%.log" 2>&1
echo vr ended %errorlevel%
