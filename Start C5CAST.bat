@echo off
rem C5CAST launcher: checks Python, the Python packages and ffmpeg, then opens the control panel in your browser.
cd /d "%~dp0"
title C5CAST

where py >nul 2>nul
if errorlevel 1 (
  echo Python is not installed. Installing Python 3.11 with winget...
  winget install -e --id Python.Python.3.11 --accept-package-agreements --accept-source-agreements
  echo.
  echo Python was installed. Close this window and double-click "Start C5CAST.bat" again.
  pause
  exit /b
)

py -m pip install --quiet --disable-pip-version-check pyserial esptool
if errorlevel 1 (
  echo Could not install the Python packages pyserial and esptool. Check the internet connection and try again.
  pause
  exit /b
)

if not exist "%~dp0ffmpeg.exe" if not exist "%~dp0ffmpeg\bin\ffmpeg.exe" (
  where ffmpeg >nul 2>nul
  if errorlevel 1 (
    echo ffmpeg is not installed. Installing it with winget...
    winget install -e --id Gyan.FFmpeg --accept-package-agreements --accept-source-agreements
    echo.
    echo ffmpeg was installed. Close this window and double-click "Start C5CAST.bat" again.
    pause
    exit /b
  )
)

echo Starting the C5CAST control panel. Your browser will open. Close this window to quit.
if exist host\c5cast.py (py host\c5cast.py) else (py c5cast.py)
pause
