@echo off
setlocal

rem Double-click-friendly launcher for the cross-harness selector.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup-harnesses.ps1" %*
set "RC=%ERRORLEVEL%"

echo.
if /i not "%OPENCODE_SETUP_NO_PAUSE%"=="1" pause

exit /b %RC%
