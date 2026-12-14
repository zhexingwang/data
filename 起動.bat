@echo off
cd /d "%~dp0"
if not exist "%~dp0プログラム\python\python.exe" (
  echo [エラー] プログラム\python\python.exe がありません。フォルダごとコピーしてください。
  echo.
  pause
  exit /b 1
)
"%~dp0プログラム\python\python.exe" "%~dp0プログラム\起動.py"
echo.
pause
