@echo off
setlocal
call "%~dp0..\map-world\stage\msvc32.cmd"
if errorlevel 1 exit /b 1
cd /d "%~dp0"
if not exist obj mkdir obj
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 try.cpp /Fo:obj\try.obj /Fe:obj\try.exe
if errorlevel 1 exit /b 1
obj\try.exe
if errorlevel 1 exit /b 1
if not exist plugin.cpp exit /b 0
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /LD plugin.cpp /Fo:obj\plugin.obj /Fe:obj\FCBackpack.dll /link /DEF:plugin.def /IMPLIB:obj\plugin.lib
exit /b %errorlevel%
