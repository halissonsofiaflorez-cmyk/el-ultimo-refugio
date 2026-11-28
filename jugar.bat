@echo off
rem El ultimo refugio: instala Pygame (solo la primera vez) y abre el juego.
rem Requiere Python 3.10 o superior instalado con la opcion "Add Python to PATH".
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo No se encontro Python.
    echo Instalalo desde https://www.python.org/downloads/ marcando "Add Python to PATH"
    echo y vuelve a abrir este archivo.
    pause
    exit /b 1
)
python -c "import pygame" >nul 2>nul
if errorlevel 1 (
    echo Instalando Pygame, solo la primera vez...
    python -m pip install -r requirements.txt
)
python juego.py
if errorlevel 1 pause
