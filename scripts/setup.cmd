@echo off
setlocal

rem Reliable launcher for setup.ps1.
rem Run this file instead of using Explorer's "Run with PowerShell" command.
set "OPENCODE_SETUP_FROM_CMD=1"

powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" %*
set "RC=%ERRORLEVEL%"

echo.
if /i not "%OPENCODE_SETUP_NO_PAUSE%"=="1" pause

exit /b %RC%
