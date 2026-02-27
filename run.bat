@echo off
chcp 65001 >nul 2>&1
title MATRIX WHISPER
cd /d "%~dp0"
python whisper_stt.py
if errorlevel 1 pause