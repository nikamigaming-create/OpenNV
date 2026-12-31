@echo off
setlocal
set T=D:\code\ttwvr-seated-controls
call "%T%\msvc32.cmd"
if errorlevel 1 exit /b 1
cd /d "%~dp0"
set "driver="
if /i "%~1"=="turns" set "driver=turns"
if /i "%~1"=="doors" set "driver=doors"
if /i "%~1"=="reel" set "driver=reel"
if defined driver (
    if not exist obj\%driver%\NVSE\Plugins mkdir obj\%driver%\NVSE\Plugins
    cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT test_turn_course.cpp /Fo:obj\test_turn_course.obj /Fe:obj\test_turn_course.exe
    if errorlevel 1 exit /b 1
    obj\test_turn_course.exe
    if errorlevel 1 exit /b 1
    cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /LD /DOPENNV_PRIVATE_KEYS /DOPENNV_PRIVATE_TURNS /I"%T%" /I"..\..\..\tools\OpenNV.FlatCapture" plugin.cpp /Fo:obj\%driver%.obj /Fe:obj\%driver%\NVSE\Plugins\OpenNVWire.dll /link dxguid.lib dinput8.lib user32.lib winmm.lib /DEF:plugin.def /IMPLIB:obj\%driver%.lib
    if errorlevel 1 exit /b 1
    exit /b 0
)
if /i "%~1"=="timing" (
    if not exist obj\timing\NVSE\Plugins mkdir obj\timing\NVSE\Plugins
    cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /LD /I"%T%" plugin.cpp /Fo:obj\timing.obj /Fe:obj\timing\NVSE\Plugins\OpenNVWire.dll /link dxguid.lib winmm.lib /DEF:plugin.def /IMPLIB:obj\timing.lib
    if errorlevel 1 exit /b 1
    exit /b 0
)
if not exist mod\NVSE\Plugins mkdir mod\NVSE\Plugins
if not exist obj mkdir obj
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /LD /I"%T%" plugin.cpp /Fo:obj\plugin.obj /Fe:obj\OpenNVWire.dll /link dxguid.lib winmm.lib /DEF:plugin.def /IMPLIB:obj\plugin.lib
exit /b %errorlevel%
