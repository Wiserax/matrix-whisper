@echo off
chcp 65001 >nul 2>&1
title MATRIX WHISPER - Setup
echo.
echo   ╔══════════════════════════════════════════╗
echo   ║      MATRIX WHISPER — Installation       ║
echo   ╚══════════════════════════════════════════╝
echo.

:: ── Check Python ──
where python >nul 2>&1
if errorlevel 1 (
    echo   [ERROR] Python not found.
    echo.
    echo   Install Python 3.9+ from https://python.org
    echo   Make sure to check "Add to PATH" during install.
    echo.
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo   [OK] Python %PYVER% found
echo.

:: ── Install Dependencies ──
echo   [1/3] Installing dependencies...
python -m pip install -r requirements.txt -q
if errorlevel 1 (
    echo   [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)
echo   [OK] All dependencies installed
echo.

:: ── API Key Setup ──
if exist .env (
    echo   [2/3] API key already configured (.env found^)
) else (
    echo   [2/3] API Key Setup
    echo.
    echo   You need a FREE Groq API key (takes 30 seconds^):
    echo.
    echo     1. Go to  https://console.groq.com/keys
    echo     2. Sign up / log in
    echo     3. Click "Create API Key"
    echo     4. Copy the key (starts with gsk_...^)
    echo.
    set /p "GROQ_KEY=  Paste your API key here: "
    if "%GROQ_KEY%"=="" (
        echo.
        echo   [SKIP] No key entered. Create .env manually later:
        echo          GROQ_API_KEY=gsk_your_key_here
    ) else (
        echo GROQ_API_KEY=%GROQ_KEY%> .env
        echo.
        echo   [OK] API key saved to .env
    )
)
echo.

:: ── Windows Terminal Theme ──
echo   [3/3] Windows Terminal theme
echo.
choice /c YN /m "  Install Matrix theme for Windows Terminal? (Y/N)"
if errorlevel 2 goto :skip_theme
if errorlevel 1 (
    powershell -ExecutionPolicy Bypass -File "terminal\install-theme.ps1"
)
:skip_theme
echo.

:: ── Done ──
echo   ╔══════════════════════════════════════════╗
echo   ║           Setup Complete!                ║
echo   ╠══════════════════════════════════════════╣
echo   ║                                          ║
echo   ║   Run:   run.bat                         ║
echo   ║   Or:    python whisper_stt.py            ║
echo   ║                                          ║
echo   ║   Hotkey: Ctrl+Shift+Space               ║
echo   ║                                          ║
echo   ╚══════════════════════════════════════════╝
echo.
pause