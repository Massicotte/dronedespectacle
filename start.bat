@echo off
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
    python launcher.py
) else (
    where py >nul 2>nul
    if %errorlevel%==0 (
        py launcher.py
    ) else (
        echo Python introuvable. Installez Python depuis https://www.python.org/downloads/
        echo en cochant "Add Python to PATH".
    )
)
pause
