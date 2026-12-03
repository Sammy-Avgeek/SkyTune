@echo off
setlocal
REM Build the one-file windowed exe without UPX.
cd /d "%~dp0"
set "SKYTUNE_PY=py -3"
%SKYTUNE_PY% -c "import PyInstaller, tkinter" >nul 2>&1
if errorlevel 1 set "SKYTUNE_PY=python"
%SKYTUNE_PY% -c "import PyInstaller, tkinter" >nul 2>&1
if errorlevel 1 (
    echo Install PyInstaller in a Python 3 environment with Tcl/Tk: python -m pip install pyinstaller
    exit /b 1
)
%SKYTUNE_PY% -m PyInstaller --onefile --windowed --name SkyTune --icon assets\app.ico --version-file assets\version_info.txt --add-data "assets\app.ico;." --add-data "assets\app.png;assets" --noupx --noconfirm msfs_tweaker.py
exit /b %ERRORLEVEL%
