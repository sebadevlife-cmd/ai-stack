@echo off
rem ===========================================================================
rem  AI-Stack - one-click build
rem  1) PyInstaller  -> dist\AI-Stack-Dashboard\  (one-dir app)
rem  2) Inno Setup   -> dist\AI-Stack-Setup-<version>.exe (master installer)
rem
rem  Prerequisites: Python 3.10+ on PATH, Inno Setup 6 (ISCC.exe).
rem ===========================================================================
setlocal
cd /d "%~dp0.."

echo.
echo [1/4] Checking prerequisites ...
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found on PATH. Install Python 3.10+ and retry.
    exit /b 1
)

if not exist "assets\icon.ico" (
    echo [WARN ] assets\icon.ico missing - building without a custom icon.
)

echo.
echo [2/4] Preparing virtual environment ...
if not exist ".venv" (
    python -m venv .venv
    if errorlevel 1 ( echo [ERROR] venv creation failed & exit /b 1 )
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 ( echo [ERROR] dependency installation failed & exit /b 1 )

echo.
echo [3/4] PyInstaller ...
python -m PyInstaller build\pyinstaller.spec --noconfirm --clean
if errorlevel 1 ( echo [ERROR] PyInstaller failed & exit /b 1 )

echo.
echo [4/4] Inno Setup ...
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" (
    where ISCC.exe >nul 2>nul && (
        for /f "delims=" %%i in ('where ISCC.exe') do set "ISCC=%%i"
    )
)
if not exist "%ISCC%" (
    echo [ERROR] Inno Setup 6 not found. Install it from https://jrsoftware.org/isdl.php
    echo         The PyInstaller output is ready at dist\AI-Stack-Dashboard\ -
    echo         re-run this script after installing Inno Setup.
    exit /b 1
)
"%ISCC%" build\installer.iss
if errorlevel 1 ( echo [ERROR] Inno Setup compilation failed & exit /b 1 )

echo.
echo ============================================================
echo  Build OK - installer ready:
echo  dist\AI-Stack-Setup-1.0.0.exe
echo ============================================================
endlocal
