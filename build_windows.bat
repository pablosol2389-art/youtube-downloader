@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================================
echo  YouTube Downloader - Windows installer build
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

:build
echo.
echo === Building YouTubeDownloader.exe (takes a minute or two) ===
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name YouTubeDownloader --collect-all yt_dlp --collect-all yt_dlp_ejs ytdl.py
if errorlevel 1 goto fail

echo.
echo === Building the Windows installer ===
set "ISCC="
for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
if not defined ISCC (
    echo Inno Setup not found - trying to install it with winget...
    call :install JRSoftware.InnoSetup
    call :refreshpath
    for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
)
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC goto fail_inno

"%ISCC%" /DAppVersion=0.0.0 installer\installer.iss
if errorlevel 1 goto fail
if not exist release mkdir release
copy /y "dist\YouTubeDownloader.exe" "release\YouTubeDownloader-Windows-portable.exe" >nul
if errorlevel 1 goto fail
%PY% -c "import hashlib,pathlib; p=pathlib.Path('release/YouTubeDownloader-Setup.exe'); p.with_name(p.name+'.sha256').write_text(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n', encoding='ascii')"
if errorlevel 1 goto fail

echo.
echo ============================================================
echo  Done! Installer and portable app are in %~dp0release\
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

:fail_inno
echo.
echo Inno Setup could not be installed automatically.
echo Install it from https://jrsoftware.org/isinfo.php, then run this again.
pause
exit /b 1

:fail
echo.
echo Build failed - read the messages above.
pause
exit /b 1
