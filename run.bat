@echo off
title Gestures Air
cd /d "%~dp0"
python main.py
if errorlevel 1 (
    echo.
    echo  ERROR: Make sure to run install.bat first!
    pause
)
