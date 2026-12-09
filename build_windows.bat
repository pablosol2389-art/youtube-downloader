@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================================
echo  YouTube Downloader - local Windows build
echo ============================================================
echo.

set "HAVE_WINGET=0"
where winget >nul 2>nul && set "HAVE_WINGET=1"

rem ---------- 1. Python ----------
call :findpy
if not defined PY (
    echo Python not found - trying to install it with winget...
    call :install Python.Python.3.12
    call :refreshpath
    call :findpy
)
if not defined PY goto fail_python
echo [OK] Python command: %PY%
%PY% --version

%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 goto fail_tk

rem ---------- 2. Build tools ----------
echo.
echo === Installing build tools (PyInstaller + yt-dlp) ===
%PY% -m pip install -U pyinstaller "yt-dlp[default]"
if errorlevel 1 goto fail

rem ---------- 3. ffmpeg + Deno + aria2 (needed when you USE the app, not to build it) ----------
echo.
echo === Checking ffmpeg, Deno and aria2 ===
%PY% "%~dp0ytdl.py" --check
set /a RC=%errorlevel%
if %RC%==0 goto build

set /a "NEED_FFMPEG=RC & 1"
set /a "NEED_DENO=(RC & 2) >> 1"
set /a "NEED_ARIA=(RC & 4) >> 2"
if %NEED_FFMPEG%==1 (
    echo ffmpeg not found - installing it...
    call :install Gyan.FFmpeg
)
if %NEED_DENO%==1 (
    echo Deno not found - installing it...
    call :install DenoLand.Deno
)
if %NEED_ARIA%==1 (
    echo aria2 not found - installing it for faster downloads...
    call :install aria2.aria2
)
call :refreshpath
echo.
echo Re-checking:
%PY% "%~dp0ytdl.py" --check
set /a RC=%errorlevel%
set /a "STILL=RC & 3"
if not %STILL%==0 (
    echo.
    echo NOTE: ffmpeg or Deno is still marked NOT FOUND. The exe will still be built,
    echo but it will ask you to install that tool when you try to download.
)

:build
echo.
echo === Building YouTubeDownloader.exe (takes a minute or two) ===
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name YouTubeDownloader --collect-all yt_dlp --collect-all yt_dlp_ejs ytdl.py
if errorlevel 1 goto fail

echo.
echo ============================================================
echo  Done!  Your app:  %~dp0dist\YouTubeDownloader.exe
echo ============================================================
pause
exit /b 0


rem ======================= helpers =======================

:findpy
rem Sets PY to the first Python (3.8+) that actually runs, or leaves it empty.
set "PY="
call :trypy py -3
call :trypy python
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do call :trypy "%%D\python.exe"
for /d %%D in ("%ProgramFiles%\Python3*") do call :trypy "%%D\python.exe"
for /d %%D in ("C:\Python3*") do call :trypy "%%D\python.exe"
exit /b 0

:trypy
if defined PY exit /b 0
%* -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3, 8) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=%*"
exit /b 0

:install
rem %1 = winget package id ("already installed" is fine - we re-check afterwards)
if "%HAVE_WINGET%"=="0" (
    echo winget is not available, so %1 cannot be installed automatically.
    exit /b 1
)
winget install -e --id %1 --accept-source-agreements --accept-package-agreements
exit /b 0

:refreshpath
rem Reload PATH from the registry so new installs are found without reopening the window.
for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')"`) do set "PATH=%%P"
exit /b 0


rem ======================= failures =======================

:fail_python
echo.
echo No working Python 3.8+ was found, and it could not be installed automatically.
echo Install it from https://www.python.org/downloads/ (tick "Add python.exe to PATH"),
echo then run this again.
echo.
echo If you DO have Python, please tell me the output of these two commands:
echo     py --version
echo     python --version
pause
exit /b 1

:fail_tk
echo.
echo Your Python has no tkinter (needed for the app's window).
echo Reinstall Python from https://www.python.org/downloads/ and make sure
echo "tcl/tk and IDLE" is ticked in the optional features, then run this again.
pause
exit /b 1

:fail
echo.
echo Build failed - read the messages above.
pause
exit /b 1
