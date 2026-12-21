@echo off
cd /d "%~dp0"
python rud_platform_gui.py
if errorlevel 1 pause
