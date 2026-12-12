@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
if exist "%LocalAppData%\Programs\Python\Python311\python.exe" (
  "%LocalAppData%\Programs\Python\Python311\python.exe" demo.py
) else (
  where py >nul 2>nul
  if errorlevel 1 (
    python demo.py
  ) else (
    py -3 demo.py
  )
)
if errorlevel 1 pause
