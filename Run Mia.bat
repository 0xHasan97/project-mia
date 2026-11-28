@echo off
chcp 65001 >nul
title Project Mia - Running
color 0E
setlocal
REM Always work in the folder this file lives in, no matter where the
REM user (or another script) started it from.
pushd "%~dp0"

echo ============================================================
echo         Project Mia is starting...
echo ============================================================
echo.

set "MIA_PY="

if exist ".venv\Scripts\python.exe" goto have_venv
goto no_venv

:have_venv
".venv\Scripts\python.exe" -c "import sys" >nul 2>&1
if errorlevel 1 goto venv_broken
set "MIA_PY=.venv\Scripts\python.exe"
echo [OK] Using virtual environment: .venv
goto have_python

:venv_broken
echo [ERROR] The .venv in this folder is broken - its interpreter is gone.
echo         Run "Setup Mia.bat" to rebuild it.
echo.
pause
popd
endlocal
exit /b 1

:no_venv
echo [WARN] No .venv found - trying the system Python.
echo        Run "Setup Mia.bat" for a clean, reproducible environment.
python -c "import sys" >nul 2>&1
if errorlevel 1 goto no_python
set "MIA_PY=python"
goto have_python

:no_python
echo [ERROR] No usable Python found. Run "Setup Mia.bat" first.
echo.
pause
popd
endlocal
exit /b 1

:have_python
echo.
REM If Mia is already running, don't start a second copy - just open
REM the browser and leave the existing window alone.
netstat -an | findstr ":8501" | findstr "LISTENING" >nul
if errorlevel 1 goto start_mia
echo [INFO] Mia is already running on port 8501.
echo        Opening http://localhost:8501 ...
start "" "http://localhost:8501"
echo.
popd
endlocal
exit /b 0

:start_mia
echo Launching Mia - the address is printed and the browser opens by itself.
echo Press Ctrl+C in this window to stop Mia.
echo.
"%MIA_PY%" mia.py
set "MIA_EXIT=%ERRORLEVEL%"

REM Mia may have found an instance that was already running and returned
REM without starting anything. If the port still answers, that is not an
REM error - just open the browser.
netstat -an | findstr ":8501" | findstr "LISTENING" >nul
if not errorlevel 1 goto already_running

echo.
echo ============================================================
echo         Project Mia has stopped
echo ============================================================
if not "%MIA_EXIT%"=="0" echo   Exit code: %MIA_EXIT%
if not "%MIA_EXIT%"=="0" echo   Scroll up for the error message.
echo.
pause
popd
endlocal
exit /b %MIA_EXIT%

:already_running
echo.
echo Mia is already running on http://localhost:8501
echo Opening your browser ...
start "" "http://localhost:8501"
echo.
pause
popd
endlocal
exit /b 0
