@echo off
title Telefonbuch Server
echo 📞 Telefonbuch wird gestartet...
echo ===============================

REM Prüfe ob virtuelle Umgebung existiert, erstelle sie falls nicht
if not exist "venv" (
    echo 📦 Erstelle virtuelle Umgebung...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo ❌ Fehler beim Erstellen der virtuellen Umgebung!
        pause
        exit /b 1
    )
)

REM Aktiviere virtuelle Umgebung
call venv\Scripts\activate.bat

REM Installiere/aktualisiere Dependencies
echo 📦 Prüfe Dependencies...
pip install -r requirements.txt

echo.
echo 🚀 Starte Flask-Server...
echo 📱 Öffnen Sie: http://localhost:5001
echo 🌐 Für Netzwerk-Zugriff verwenden Sie Ihre IP-Adresse
echo.

python app.py

if %errorlevel% neq 0 (
    echo.
    echo ❌ Fehler beim Starten!
    echo Bitte prüfen Sie:
    echo - Ist Python installiert?
    echo - Wurden die Pakete installiert? (install.bat ausführen)
    echo.
    pause
)
