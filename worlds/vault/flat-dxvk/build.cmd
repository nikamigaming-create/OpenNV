@echo off
setlocal
pushd "%~dp0"
call "..\smooth-land\build.cmd"
if errorlevel 1 exit /b 1
popd
call "%~dp0..\map-world\stage\msvc32.cmd"
if errorlevel 1 exit /b 1
set "CC=cl"
set "CXX=cl"
set "PYTHONDONTWRITEBYTECODE=1"
python -B "%~dp0build.py" %*
exit /b %errorlevel%
