@echo off
setlocal

title DANKASTUR Cross-Harness Setup
cd /d "%~dp0"

echo ============================================================
echo              DANKASTUR CROSS-HARNESS SETUP
echo ============================================================
echo.

if not exist "%~dp0scripts\setup-harnesses.ps1" (
    echo [ERROR] Script not found:
    echo         "%~dp0scripts\setup-harnesses.ps1"
    echo.
    pause
    exit /b 1
)

where powershell.exe >nul 2>&1
if not errorlevel 1 (
    set "PS_EXE=powershell.exe"
    goto run_setup
)

where pwsh.exe >nul 2>&1
if not errorlevel 1 (
    set "PS_EXE=pwsh.exe"
    goto run_setup
)

echo [ERROR] PowerShell was not found.
echo Install Windows PowerShell 5.1 or PowerShell 7, then try again.
echo.
pause
exit /b 1

:run_setup
echo [INFO] Launching setup-harnesses.ps1...
echo [INFO] Any PowerShell errors will remain visible in this window.
echo.

"%PS_EXE%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup-harnesses.ps1" %*
set "EXIT_CODE=%ERRORLEVEL%"

echo.
echo ============================================================
if "%EXIT_CODE%"=="0" (
    echo [SUCCESS] Cross-harness setup completed.
) else (
    echo [ERROR] Setup failed with exit code %EXIT_CODE%.
    echo Review the error output above before closing this window.
)
echo ============================================================
echo.
pause

exit /b %EXIT_CODE%
