@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
if exist "%LocalAppData%\Programs\Python\Python311\python.exe" (
  "%LocalAppData%\Programs\Python\Python311\python.exe" bot.py
) else (
  where py >nul 2>nul
  if errorlevel 1 (
    python bot.py
  ) else (
    py -3 bot.py
  )
)
if errorlevel 1 pause
