@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo  RUD PLATFORM: установка одним кликом
echo ============================================
python tools/setup.py
if errorlevel 1 (
  echo.
  echo Установка прошла с ошибками - смотри вывод выше.
  pause
)
echo.
echo Запускаю пульт...
start "" pythonw rud_platform_gui.py
