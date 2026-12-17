@echo off
chcp 65001 >nul
title Telefonbuch Netzwerk-Server

REM Wechsle ins Skript-Verzeichnis
cd /d "%~dp0"

echo.
echo ==========================================
echo 🌐 TELEFONBUCH NETZWERK-SERVER
echo ==========================================
echo.

REM Behalte aktuelle Config bei und ändere nur HOST
echo 🔧 Konfiguriere Netzwerk-Zugriff...
powershell -Command "(Get-Content config.py) -replace \"HOST = '127.0.0.1'\", \"HOST = '0.0.0.0'\" | Set-Content config.py"
echo ✅ Netzwerk-Konfiguration aktiviert

REM Lösche Flask Cache für frische Templates
if exist "__pycache__" rmdir /s /q "__pycache__" >nul 2>&1
if exist "*.pyc" del /q "*.pyc" >nul 2>&1
echo 🔄 Template-Cache geleert

REM Stoppe alle laufenden Python-Prozesse (falls noch aktiv)
taskkill /f /im python.exe >nul 2>&1

echo.
echo 🔍 Ermittle lokale IP-Adresse...
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    for /f "tokens=1" %%b in ("%%a") do (
        set "LOCAL_IP=%%b"
        goto :found_ip
    )
)
:found_ip

if defined LOCAL_IP (
    echo 📍 Server-IP: %LOCAL_IP%
    echo.
    echo 🖥️  Andere Computer können zugreifen über:
    echo    http://%LOCAL_IP%:5001
    echo.
) else (
    echo ⚠️  IP-Adresse konnte nicht automatisch ermittelt werden
    echo    Verwenden Sie: ipconfig um Ihre IP zu finden
    echo.
)

echo 🚀 Starte Telefonbuch Server...
echo.
echo ⚠️  WICHTIG für Windows Firewall:
echo    Wenn Windows fragt, klicken Sie "Zugriff zulassen"
echo    für "Privates Netzwerk"
echo.
echo 🛑 Zum Beenden: Strg+C drücken
echo.

REM Aktiviere Virtual Environment und starte Server
call venv\Scripts\activate.bat
echo 🔄 Starte Server mit frischen Templates...
python app.py

pause
