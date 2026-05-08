@echo off
REM build.bat — Baut helium-backup.exe für Windows.
REM Voraussetzung: Python 3.8+ muss installiert und im PATH sein.
REM
REM Nutzung:
REM   build.bat           baut ins Unterverzeichnis dist\
REM   build.bat --clean   löscht Build-Artefakte vorher

setlocal enabledelayedexpansion
cd /d "%~dp0"

REM Aufräumen falls --clean
if "%1"=="--clean" (
    echo Räume auf ...
    if exist build   rmdir /s /q build
    if exist dist    rmdir /s /q dist
    del /q *.pyc 2>nul
)

REM Python prüfen
python --version >nul 2>&1
if errorlevel 1 (
    echo FEHLER: Python nicht gefunden. Bitte von https://python.org installieren.
    pause
    exit /b 1
)

REM PyInstaller sicherstellen
python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo PyInstaller nicht gefunden -- wird installiert ...
    python -m pip install --quiet pyinstaller
    if errorlevel 1 (
        echo FEHLER: PyInstaller-Installation fehlgeschlagen.
        pause
        exit /b 1
    )
)

for /f "tokens=*" %%v in ('python -c "import PyInstaller; print(PyInstaller.__version__)"') do (
    set PYVER=%%v
)
echo PyInstaller !PYVER! gefunden.
echo Baue helium-backup.exe ...

python -m PyInstaller --clean --noconfirm helium-backup.spec
if errorlevel 1 (
    echo FEHLER: Build fehlgeschlagen.
    pause
    exit /b 1
)

REM Binärdatei in Skript-Verzeichnis kopieren
if exist "dist\helium-backup.exe" (
    copy /y "dist\helium-backup.exe" "helium-backup.exe" >nul
    echo.
    echo [OK] Fertig: %~dp0helium-backup.exe
    echo      Starten mit: helium-backup.exe
) else (
    echo FEHLER: dist\helium-backup.exe nicht gefunden.
    pause
    exit /b 1
)

pause
