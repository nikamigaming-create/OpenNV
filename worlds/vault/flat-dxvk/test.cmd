@echo off
setlocal
pushd "%~dp0"
call "..\map-world\stage\msvc32.cmd"
if errorlevel 1 exit /b 1
call "..\..\..\tools\OpenNV.FlatCapture\build.cmd"
if errorlevel 1 exit /b 1
cd /d "%~dp0"
set "out=%CD%\..\..\..\local\flat-capture\build"
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT test_texture_chunks.cpp /Fo:"%out%\test_texture_chunks.obj" /Fe:"%out%\test_texture_chunks.exe"
if errorlevel 1 exit /b 1
"%out%\test_texture_chunks.exe"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /wd4191 /O2 /MT test_adapter.cpp /Fo:"%out%\test_adapter.obj" /Fe:"%out%\test_adapter.exe" /link user32.lib
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT present_test.cpp /Fo:"%out%\present_test.obj" /Fe:"%out%\present_test.exe" /link d3d9.lib user32.lib
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /WX /O2 /MT test_rays.cpp /Fo:"%out%\test_rays.obj" /Fe:"%out%\test_rays.exe" /link d3d9.lib user32.lib
if errorlevel 1 exit /b 1
popd
exit /b 0
