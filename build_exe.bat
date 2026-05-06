@echo off
title Gestures Air - Build EXE
echo.
echo  [1/3] Installing PyInstaller...
pip install pyinstaller >nul 2>&1
echo  Done.
echo.
echo  [2/3] Building EXE (this may take a few minutes)...
echo.
pyinstaller --onefile --windowed ^
    --name "GesturesAir" ^
    --collect-all mediapipe ^
    --collect-all cv2 ^
    --hidden-import PIL ^
    --hidden-import pyautogui ^
    --hidden-import numpy ^
    --hidden-import ctypes ^
    main.py
echo.
echo  [3/3] Done!
echo  The EXE is located in:  dist\GesturesAir.exe
echo.
pause
