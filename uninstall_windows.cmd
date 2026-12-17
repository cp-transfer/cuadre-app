
@echo off
setlocal

set "INSTALL_DIR=%~dp0"
if "%INSTALL_DIR:~-1%"=="\" set "INSTALL_DIR=%INSTALL_DIR:~0,-1%"

for %%I in ("%INSTALL_DIR%") do set "INSTALL_NAME=%%~nxI"

echo.
echo ========================================
echo       CUADRE APP - WINDOWS REMOVAL
echo ========================================
echo.

if /i not "%INSTALL_NAME%"=="cuadre-app" goto invalid_folder

where.exe git.exe >nul 2>&1
if errorlevel 1 goto git_missing

if not exist "%INSTALL_DIR%\.git" goto invalid_repository

set "REPOSITORY_ORIGIN="
for /f "delims=" %%I in ('git.exe -C "%INSTALL_DIR%" remote get-url origin 2^>nul') do set "REPOSITORY_ORIGIN=%%I"

if /i not "%REPOSITORY_ORIGIN%"=="https://github.com/cp-transfer/cuadre-app.git" goto invalid_repository

echo This will remove the Cuadre application folder:
echo.
echo %INSTALL_DIR%
echo.
echo The following user data will be preserved:
echo - Store configuration in %%APPDATA%%\Cuadre
echo - Reconciliation history in Downloads\Cuadre\Historial
echo - Python and Git installations
echo.

set /p "CONFIRM=Type YES to remove Cuadre: "

if /i not "%CONFIRM%"=="YES" goto cancelled

echo.
echo Removing desktop shortcut...

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; try { $desktop=[Environment]::GetFolderPath('Desktop'); $shortcut=Join-Path $desktop 'Cuadre.lnk'; if (Test-Path -LiteralPath $shortcut) { Remove-Item -LiteralPath $shortcut -Force }; exit 0 } catch { Write-Error $_; exit 1 }"

if errorlevel 1 goto shortcut_failed

echo.
echo Preparing application folder removal...

set "REMOVE_SCRIPT=%TEMP%\cuadre-remove-%RANDOM%-%RANDOM%.cmd"

(
    echo @echo off
    echo timeout /t 2 /nobreak ^>nul
    echo cd /d "%TEMP%"
    echo rmdir /s /q "%INSTALL_DIR%"
    echo del "%%~f0"
) > "%REMOVE_SCRIPT%"

if not exist "%REMOVE_SCRIPT%" goto scheduling_failed

rem Leave the installation directory before starting its removal.
cd /d "%TEMP%"
if errorlevel 1 goto scheduling_failed

start "" /b cmd.exe /c ""%REMOVE_SCRIPT%""

if errorlevel 1 goto scheduling_failed

echo.
echo Cuadre removal has been scheduled.
echo The application folder will disappear shortly.
echo.
endlocal
exit /b 0

:invalid_folder
echo ERROR: This script must run from the cuadre-app folder.
endlocal
exit /b 1

:git_missing
echo ERROR: Git for Windows is required to verify this installation.
endlocal
exit /b 1

:invalid_repository
echo ERROR: This folder is not the official Cuadre repository.
echo No application files were removed.
endlocal
exit /b 1

:shortcut_failed
echo ERROR: Could not remove the desktop shortcut.
echo The application folder was not removed.
endlocal
exit /b 1

:scheduling_failed
echo ERROR: Could not schedule application folder removal.
echo The desktop shortcut may already have been removed.
endlocal
exit /b 1

:cancelled
echo.
echo Removal cancelled. No changes were made.
endlocal
exit /b 0
