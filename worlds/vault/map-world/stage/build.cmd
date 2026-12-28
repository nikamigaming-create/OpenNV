@echo off
setlocal
call "%~dp0msvc32.cmd"
if errorlevel 1 exit /b 1
cd /d "%~dp0"
if not exist obj mkdir obj
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 rehearse.cpp /Fo:obj\rehearse.obj /Fe:obj\rehearse.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 tell.cpp /Fo:obj\tell.obj /Fe:obj\tell.exe
if errorlevel 1 exit /b 1
for %%t in (tales\*.txt) do obj\tell.exe %%t || exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /LD plugin.cpp /Fo:obj\plugin.obj /Fe:obj\OpenNVStage.dll /link /DEF:plugin.def /IMPLIB:obj\plugin.lib
exit /b %errorlevel%
