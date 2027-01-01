@echo off
setlocal
call "%~dp0..\map-world\stage\msvc32.cmd"
if errorlevel 1 exit /b 1
cd /d "%~dp0"
if not exist mod\NVSE\Plugins mkdir mod\NVSE\Plugins
if not exist obj mkdir obj
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT test_land_swaps.cpp /Fo:obj\test_land_swaps.obj /Fe:obj\test_land_swaps.exe
if errorlevel 1 exit /b 1
obj\test_land_swaps.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT test_cell_index.cpp /Fo:obj\test_cell_index.obj /Fe:obj\test_cell_index.exe
if errorlevel 1 exit /b 1
obj\test_cell_index.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT test_free_page.cpp /Fo:obj\test_free_page.obj /Fe:obj\test_free_page.exe
if errorlevel 1 exit /b 1
obj\test_free_page.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT test_room_map.cpp /Fo:obj\test_room_map.obj /Fe:obj\test_room_map.exe
if errorlevel 1 exit /b 1
obj\test_room_map.exe
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT test_loading_pictures.cpp /Fo:obj\test_loading_pictures.obj /Fe:obj\test_loading_pictures.exe
if errorlevel 1 exit /b 1
obj\test_loading_pictures.exe
if errorlevel 1 exit /b 1
if /i "%~1"=="test" (
  cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /c plugin.cpp /Fo:obj\plugin.obj
  exit /b
)
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT /LD plugin.cpp /Fo:obj\plugin.obj /Fe:mod\NVSE\Plugins\OpenNVSmoothLand.dll /link winmm.lib /DEF:plugin.def /IMPLIB:obj\plugin.lib
if errorlevel 1 exit /b 1
copy /y OpenNVSmoothLand.ini mod\NVSE\Plugins >nul
exit /b 0
