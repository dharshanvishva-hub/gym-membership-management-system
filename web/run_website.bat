@echo off
title FitZone Gym Management Web Portal
echo ========================================================
echo   FitZone - Gym Management ^& Analytics Web Portal
echo   Student: V. Dharshan ^| Reg No: 732925ITR027
echo ========================================================
echo.

cd /d "%~dp0"

python -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo Flask not found. Installing dependencies...
    python -m pip install -r "..\requirements.txt"
    echo.
)

echo Starting server for Laptop AND Mobile ^(same Wi-Fi^)...
echo.
python app.py
pause
