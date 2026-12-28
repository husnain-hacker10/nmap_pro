@echo off
REM Nmap Pro — Windows launcher. Double-click, or run from a terminal: run.bat --fast
REM The scanner auto-installs its Python packages on first run.
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [!] Python is not installed. Get it from https://www.python.org/downloads/
    echo     During setup, tick "Add Python to PATH".
    pause
    exit /b 1
)

REM nmap is required on Windows too — tell the user where to get it
where nmap >nul 2>nul
if %errorlevel% neq 0 (
    echo [!] nmap not found. Install it from https://nmap.org/download.html ^(include Npcap^).
    echo     Then run this again.
    pause
    exit /b 1
)

python nmap_pro.py %*
pause
