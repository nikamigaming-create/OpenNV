@echo off
setlocal
set "root=%~f1"
if not exist "%root%\source\src\d3d9\opennv_query_spv.hpp" exit /b 1
if not exist "%root%\build" exit /b 1
if not exist "%root%\current" exit /b 1
if not defined VSINSTALLDIR (
  for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSINSTALLDIR=%%i\"
)
if not defined VSINSTALLDIR exit /b 1
call "%VSINSTALLDIR%VC\Auxiliary\Build\vcvars64.bat"
if errorlevel 1 exit /b 1
if /i not "%VSCMD_ARG_TGT_ARCH%"=="x64" exit /b 1
cl /nologo /std:c++17 /EHsc /O2 /MT /W4 /WX /wd4191 /I"%root%\source\include\vulkan\include" /I"%root%\source\src\d3d9" "%~dp0helper.cpp" /Fo:"%root%\build\OpenNVRay.obj" /Fe:"%root%\build\OpenNVRay.exe"
exit /b %errorlevel%
