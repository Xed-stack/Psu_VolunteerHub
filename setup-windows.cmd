@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup_windows.ps1" -Reset %*
set "code=%ERRORLEVEL%"
if not "%code%"=="0" pause
exit /b %code%
