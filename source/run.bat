@echo off
setlocal
cd /d "%~dp0"
py -3 -c "import tkinter" >nul 2>&1
if errorlevel 1 goto try_python
py -3 msfs_tweaker.py %*
goto finish

:try_python
python -c "import tkinter" >nul 2>&1
if errorlevel 1 (
    echo SkyTune needs Python 3 with Tcl/Tk. Install it or open SkyTune.exe.
    pause
    exit /b 1
)
python msfs_tweaker.py %*

:finish
set "SKYTUNE_EXIT=%ERRORLEVEL%"
if not "%SKYTUNE_EXIT%"=="0" pause
exit /b %SKYTUNE_EXIT%
