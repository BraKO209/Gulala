@echo off
setlocal
title Instalador de Escritorio - GULALA

set "SRC_EXE=%~dp0dist\GULALA.exe"
set "INSTALL_DIR=%LOCALAPPDATA%\Programs\GULALA"
set "DEST_EXE=%INSTALL_DIR%\GULALA.exe"

if not exist "%SRC_EXE%" (
    echo [ERROR] No se encontro "%SRC_EXE%".
    echo Primero ejecuta: python build_desktop_app.py
    pause
    exit /b 1
)

echo Instalando GULALA en "%INSTALL_DIR%"...
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
copy /Y "%SRC_EXE%" "%DEST_EXE%" >nul
if errorlevel 1 (
    echo [ERROR] No se pudo copiar GULALA.exe. Cierra GULALA si esta abierto e intenta de nuevo.
    pause
    exit /b 1
)

echo Creando accesos directos en el Escritorio y Menu Inicio...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell; " ^
  "$desktop = [Environment]::GetFolderPath('Desktop'); " ^
  "$startMenu = [Environment]::GetFolderPath('Programs'); " ^
  "foreach ($dir in @($desktop, $startMenu)) { " ^
  "  $sc = $ws.CreateShortcut((Join-Path $dir 'GULALA.lnk')); " ^
  "  $sc.TargetPath = '%DEST_EXE%'; " ^
  "  $sc.WorkingDirectory = '%INSTALL_DIR%'; " ^
  "  $sc.IconLocation = '%DEST_EXE%,0'; " ^
  "  $sc.Description = 'GULALA - Sistema de Punto de Venta'; " ^
  "  $sc.Save(); " ^
  "}"

echo.
echo ============================================================
echo   GULALA se instalo correctamente como aplicacion de escritorio.
echo   - Programa: %DEST_EXE%
echo   - Datos guardados en: %LOCALAPPDATA%\GULALA\gulala.db
echo   - Acceso directo creado en Escritorio y Menu Inicio.
echo ============================================================
echo.
pause
