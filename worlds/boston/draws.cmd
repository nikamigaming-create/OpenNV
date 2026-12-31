@echo off
rem Builds the draw counter into the folder given, as a mod: draws.cmd <folder>. Needs the C++ build tools for 32 bits.
setlocal
if "%~1"=="" exit /b 2
call "D:\code\ttwvr-seated-controls\msvc32.cmd"
if errorlevel 1 exit /b 1
set "out=%~f1"
if not exist "%out%\NVSE\Plugins" mkdir "%out%\NVSE\Plugins"
cd /d "%~dp0"
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /LD draws.cpp /Fo:"%out%\draws.obj" /Fe:"%out%\NVSE\Plugins\OpenNVDraws.dll" /link /DEF:draws.def /IMPLIB:"%out%\draws.lib"
if errorlevel 1 exit /b 1
del "%out%\draws.obj" "%out%\draws.lib" "%out%\draws.exp" "%out%\NVSE\Plugins\*.lib" "%out%\NVSE\Plugins\*.exp" 2>nul
exit /b 0
