@echo off
setlocal EnableExtensions
chcp 65001 >nul
title Quote System
cd /d "%~dp0"

rem ============================================================
rem  Quote System - Windows one-click launcher (webui2 desktop)
rem  First run unpacks a portable Python, pip and webui2 into
rem  .runtime\ . No admin rights, no changes to system Python.
rem
rem  Double-click          -> opens the two webui2 desktop windows
rem  start.bat preview --demo -> runs a chosen quotesys subcommand
rem ============================================================

set "ROOT=%CD%"
set "RUNTIME=%ROOT%\.runtime"
set "PYDIR=%RUNTIME%\python"
set "PY=%PYDIR%\python.exe"
set "PYVER=3.12.10"
set "PTH=python312._pth"
set "ZIP=%RUNTIME%\python-embed.zip"
set "URL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-embed-amd64.zip"

echo.
echo  ==========================================
echo   Quote System
echo  ==========================================
echo.

rem ---------- 1. portable Python ----------
set "NEED_PY=1"
if exist "%PY%" (
  "%PY%" -c "import sys" >nul 2>&1
  if not errorlevel 1 set "NEED_PY="
)
if not defined NEED_PY goto :check_pip

echo [1/3] Downloading portable Python %PYVER% (about 11 MB, once only)...
if exist "%PYDIR%" rmdir /s /q "%PYDIR%"
if not exist "%RUNTIME%" mkdir "%RUNTIME%"
mkdir "%PYDIR%"

call :download "%URL%" "%ZIP%"
if errorlevel 1 goto :fail_python

echo     Extracting...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; Expand-Archive -LiteralPath '%ZIP%' -DestinationPath '%PYDIR%' -Force"
if errorlevel 1 goto :fail_python
if not exist "%PY%" goto :fail_python

rem _pth controls sys.path for the embeddable Python: add site-packages,
rem the project root (..\.. from .runtime\python) and enable site.
(
  echo python312.zip
  echo .
  echo Lib\site-packages
  echo ..\..
  echo import site
) > "%PYDIR%\%PTH%"

del /f /q "%ZIP%" >nul 2>&1
"%PY%" -c "import sys" >nul 2>&1
if errorlevel 1 goto :fail_python
echo     Done.

:check_pip
rem ---------- 2. pip ----------
"%PY%" -m pip --version >nul 2>&1
if not errorlevel 1 goto :check_deps

echo [2/3] Preparing pip...
call :download "https://bootstrap.pypa.io/get-pip.py" "%RUNTIME%\get-pip.py"
if errorlevel 1 goto :fail_pip
"%PY%" "%RUNTIME%\get-pip.py" --no-warn-script-location --disable-pip-version-check
if errorlevel 1 goto :fail_pip
del /f /q "%RUNTIME%\get-pip.py" >nul 2>&1
"%PY%" -m pip --version >nul 2>&1
if errorlevel 1 goto :fail_pip
echo     Done.

:check_deps
rem ---------- 3. webui2 ----------
"%PY%" -c "from webui import webui" >nul 2>&1
if not errorlevel 1 goto :launch

echo [3/3] Installing webui2 (about 1 MB, once only)...
"%PY%" -m pip install --disable-pip-version-check --no-input --no-cache-dir -r "%ROOT%\requirements.txt"
if errorlevel 1 goto :fail_pip
"%PY%" -c "from webui import webui" >nul 2>&1
if errorlevel 1 goto :fail_pip
echo     Done.

:launch
echo.
if not "%~1"=="" goto :launch_custom
title Quote System - starting

rem WebView2 is required by webui2 on Windows; Windows 11 ships with it.
set "WEBVIEW2="
for %%K in (
  "HKLM\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
  "HKLM\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
  "HKCU\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
) do (
  reg query %%K /v pv >nul 2>&1
  if not errorlevel 1 set "WEBVIEW2=1"
)
if not defined WEBVIEW2 goto :no_webview2

"%PY%" -m quotesys desktop
if errorlevel 1 goto :desktop_failed
exit /b 0

:launch_custom
"%PY%" -m quotesys %*
if errorlevel 1 pause
exit /b 0

:no_webview2
echo WebView2 Runtime not found. Falling back to browser preview mode.
goto :preview_fallback

:desktop_failed
echo.
echo Desktop mode failed to start. Falling back to browser preview mode.

:preview_fallback
echo.
echo Preview URL: http://127.0.0.1:5080/pages/server.html
echo The preview server runs in another minimized window; close it to stop.
start "quotesys preview" /min "%PY%" -m quotesys preview
timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:5080/pages/server.html"
start "" "http://127.0.0.1:5080/pages/chat.html"
start "" "http://127.0.0.1:5080/pages/quote.html"
timeout /t 2 /nobreak >nul
exit /b 0

rem ---------- helpers ----------
:download
set "DL_URL=%~1"
set "DL_DEST=%~2"
where curl.exe >nul 2>&1
if errorlevel 1 goto :download_ps
curl.exe -fL --retry 2 --connect-timeout 15 -o "%DL_DEST%" "%DL_URL%"
if errorlevel 1 exit /b 1
exit /b 0

:download_ps
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; try { Invoke-WebRequest -Uri '%DL_URL%' -OutFile '%DL_DEST%' -UseBasicParsing -ErrorAction Stop; exit 0 } catch { exit 1 }"
if errorlevel 1 exit /b 1
exit /b 0

:fail_python
echo.
echo [ERROR] Could not prepare portable Python.
echo Please check the network connection and write access to: %ROOT%
pause
exit /b 1

:fail_pip
echo.
echo [ERROR] Could not install webui2.
echo Please check the network connection and run this file again.
pause
exit /b 1
