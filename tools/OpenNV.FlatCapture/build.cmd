@echo off
setlocal
pushd "%~dp0"
if not defined VSCMD_ARG_TGT_ARCH (
  if defined FC_VCVARS32 (
    call "%FC_VCVARS32%"
  ) else (
    if not exist "D:\code\ttwvr-seated-controls\msvc32.cmd" exit /b 2
    call "D:\code\ttwvr-seated-controls\msvc32.cmd"
  )
)
if errorlevel 1 exit /b 1
set "out=%CD%\..\..\local\flat-capture\build"
if not exist "%out%" mkdir "%out%"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%CD%\Write-Forwarders.ps1" -OutputDirectory "%out%"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /O2 /permissive- /MD /LD /I"%out%" projection.cpp /Fo:"%out%\projection.obj" /Fe:"%out%\d3d9.dll" /link /DEF:presentation.def /IMPLIB:"%out%\projection.lib"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /O2 /permissive- /MD /LD session.cpp /Fo:"%out%\session.obj" /Fe:"%out%\OpenNVPrivateSession.dll" /link /IMPLIB:"%out%\session.lib"
if errorlevel 1 exit /b 1
cl /nologo /std:c++17 /EHsc /W4 /O2 /permissive- /MD /LD direct_sound.cpp /Fo:"%out%\direct_sound.obj" /Fe:"%out%\dsound.dll" /link /DEF:sound.def /IMPLIB:"%out%\voice.lib"
if errorlevel 1 exit /b 1
if exist display.cpp (
  cl /nologo /std:c++17 /EHsc /W4 /O2 /permissive- /MD display.cpp /Fo:"%out%\display.obj" /Fe:"%out%\display.exe"
  if errorlevel 1 exit /b 1
)
exit /b 0
