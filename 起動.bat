@echo off
cd /d "%~dp0"
if not exist "%~dp0python\python.exe" (
  echo [エラー] python\python.exe がありません。フォルダごとコピーしてください。
  echo.
  pause
  exit /b 1
)
"%~dp0python\python.exe" "%~dp0起動.py"
echo.
pause
