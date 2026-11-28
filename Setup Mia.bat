@echo off
chcp 65001 >nul
title Project Mia - Setup
color 0A
setlocal
REM Work in the folder this file lives in, so the script also works
REM when it is started from another directory.
pushd "%~dp0"

echo ============================================================
echo       Project Mia - Automatic Setup Script
echo ============================================================
echo.

REM ------------------------------------------------------------
REM  1. find a base interpreter
REM ------------------------------------------------------------
set "BASE_PY="

if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" call :try_base "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined BASE_PY call :try_base "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined BASE_PY call :try_base "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not defined BASE_PY call :try_base "%ProgramFiles%\Python312\python.exe"
if not defined BASE_PY call :try_base "%ProgramFiles%\Python313\python.exe"

if not defined BASE_PY (
    py -3.12 -c "import sys" >nul 2>&1
    if not errorlevel 1 set "BASE_PY=py -3.12"
)
if not defined BASE_PY (
    python -c "import sys" >nul 2>&1
    if not errorlevel 1 set "BASE_PY=python"
)

if not defined BASE_PY goto no_python

echo [1/7] Base interpreter:
%BASE_PY% -c "import sys;print('   ',sys.executable);print('   ',sys.version)"
echo.

REM ------------------------------------------------------------
REM  2. the virtual environment
REM ------------------------------------------------------------
echo [2/7] Virtual environment...
set "VENV_OK=0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        set "VENV_OK=1"
    ) else (
        echo     [WARN] The existing .venv is broken - recreating it...
        rmdir /s /q ".venv" >nul 2>&1
    )
)
if "%VENV_OK%"=="1" echo     [OK] .venv already exists and works
if "%VENV_OK%"=="0" (
    echo     Creating .venv ...
    %BASE_PY% -m venv .venv
    if errorlevel 1 goto venv_failed
    echo     [OK] .venv created
)
if not exist ".venv\Scripts\python.exe" goto venv_failed
echo.

REM ------------------------------------------------------------
REM  3. dependencies - pinned, so an install cannot break a
REM     working environment by pulling newer packages
REM ------------------------------------------------------------
echo [3/7] Installing dependencies ...
echo ------------------------------------------------------
REM pip keeps its cache in the profile of the user.  When that
REM folder cannot be written - a locked down profile, a full disk -
REM pip does not fail, it waits for ever, and the installation
REM looks like it hangs without a single line of output.
REM A cache inside the project belongs to Mia and always works;
REM if even that cannot be written, pip runs without a cache.
set "PIP_CACHE_DIR=%CD%\.pip-cache"
set "PIP_NO_CACHE_DIR="
if not exist ".pip-cache" mkdir ".pip-cache" >nul 2>&1
if not exist ".pip-cache" set "PIP_NO_CACHE_DIR=1"
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-input -r requirements.txt
if errorlevel 1 (
    echo.
    echo [WARNING] Some packages failed to install.
    echo          Try again with: .venv\Scripts\python.exe -m pip install -r requirements.txt
    echo.
    pause
    popd
    endlocal
    exit /b 1
)
echo     [OK] dependencies installed
echo.

REM ------------------------------------------------------------
REM  4. the files and folders Mia needs
REM ------------------------------------------------------------
echo [4/7] Preparing the folders ...
if not exist ".env" goto make_env
echo     [OK] .env already exists - keeping it
goto env_done

:make_env
if not exist ".env.template" goto write_env
copy ".env.template" ".env" >nul
echo     [OK] .env created from .env.template
goto env_done

:write_env
(
    echo FREELMAPI_URL=http://127.0.0.1:31415
    echo FREELMAPI_KEY=
    echo GROQ_API_KEY=
    echo GEMINI_API_KEY=
    echo HF_TOKEN=
    echo TOGETHER_API_KEY=
    echo OPENAI_API_KEY=
    echo STABILITY_API_KEY=
) > .env
echo     [OK] .env created

:env_done
if not exist "data" mkdir "data"
if not exist "data\voices" mkdir "data\voices"
if not exist "data\gallery" mkdir "data\gallery"
if not exist ".tmp" mkdir ".tmp"
if not exist "models\avatars" mkdir "models\avatars"
if not exist "plugins\_disabled" mkdir "plugins\_disabled"
echo     [OK] the folders are ready
echo.

REM ------------------------------------------------------------
REM  5. the node packages of the REA server - this part is
REM     optional, Mia works without it
REM ------------------------------------------------------------
echo [5/7] The REA server ...
if not exist "rea\package-lock.json" goto no_rea
where node >nul 2>&1
if errorlevel 1 goto no_node
if exist "rea\node_modules\.package-lock.json" goto rea_done
echo     Installing the node packages ...
pushd "rea"
call npm ci --omit=dev --no-audit --no-fund
if errorlevel 1 (
    popd
    echo     [WARN] The node packages failed to install.
    echo            Mia still runs - only the reverse engineering
    echo            tools stay switched off.
    goto rea_done
)
popd
echo     [OK] the node packages are installed
goto rea_done

:no_rea
echo     [SKIP] there is no rea folder in this copy
goto rea_done

:no_node
echo     [SKIP] Node.js is not installed - the reverse engineering
echo            tools stay switched off.  Install Node.js 22 or
echo            newer if you want them.

:rea_done
echo.

REM ------------------------------------------------------------
REM  6. the browser for the checks - this part is optional, Mia
REM     herself does not need a browser
REM ------------------------------------------------------------
echo [6/7] The browser for the checks ...
if not exist "requirements-dev.txt" goto no_browser_tools
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --no-input -r requirements-dev.txt
if errorlevel 1 goto browser_tools_failed
".venv\Scripts\python.exe" -m playwright install chromium
if errorlevel 1 goto browser_failed
echo     [OK] the browser is ready
goto browser_done

:browser_tools_failed
echo     [WARN] The test tools could not be installed.
echo            Mia still runs - only the browser checks stay away.
goto browser_done

:browser_failed
echo     [WARN] The browser could not be downloaded.
echo            Mia still runs - only the browser checks stay away.
goto browser_done

:no_browser_tools
echo     [SKIP] there is no requirements-dev.txt in this copy

:browser_done
echo.

REM ------------------------------------------------------------
REM  7. smoke test - the app must import
REM ------------------------------------------------------------
echo [7/7] Checking the installation ...
".venv\Scripts\python.exe" -c "import streamlit,langchain,langgraph,google.genai,mcp,uvicorn;print('     [OK] all modules import')"
if errorlevel 1 (
    echo     [ERROR] The installation is incomplete - see the message above.
    echo.
    pause
    popd
    endlocal
    exit /b 1
)
".venv\Scripts\python.exe" -c "import core.brain,core.live_call,core.tts,ui.app,core.rea_integration.mcp_tools;print('     [OK] Mia herself imports')"
if errorlevel 1 (
    echo     [ERROR] Mia could not be imported - see the message above.
    echo.
    pause
    popd
    endlocal
    exit /b 1
)
echo.

echo ============================================================
echo       Setup Complete!
echo ============================================================
echo.
echo Add your API keys to .env or through the Settings page:
echo   - GEMINI_API_KEY  for chat, vision, speech and live calls
echo   - GROQ_API_KEY    for the Groq models, optional
echo.
echo The 3D models of Mia are not part of this copy - their licences
echo allow personal use only.  Drop your own into
echo   models\avatars\YOUR-NAME\
echo.
echo To run Mia, double-click "Run Mia.bat"
echo.
echo ============================================================
echo.
pause
popd
endlocal
exit /b 0

REM ------------------------------------------------------------
REM  helpers
REM ------------------------------------------------------------
:try_base
if defined BASE_PY goto :eof
if not exist "%~1" goto :eof
REM The pins of Mia need Python 3.12 or newer.  An older one would
REM fail later, in the middle of the install, with a confusing error.
%~1 -c "import sys;raise SystemExit(0 if sys.version_info>=(3,12) else 1)" >nul 2>&1
if errorlevel 1 goto :eof
set "BASE_PY=%~1"
goto :eof

:no_python
echo [ERROR] No usable Python 3.12+ found!
echo.
echo Please install Python 3.12 from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH", then run this file again.
echo.
pause
popd
endlocal
exit /b 1

:venv_failed
echo [ERROR] Could not create the virtual environment.
echo.
echo Try removing the folder .venv by hand and running this file again.
echo.
pause
popd
endlocal
exit /b 1
