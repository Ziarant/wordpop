@echo off
setlocal
cd /d "%~dp0"

where pyw >nul 2>nul
if not errorlevel 1 (
  start "" pyw -3 "%~dp0run_wordpop.py" %*
  exit /b 0
)

where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%~dp0run_wordpop.py" %*
  exit /b 0
)

echo WordPop needs Python 3.8 or newer with Tkinter.
echo Install Python from https://www.python.org/downloads/windows/ and try again.
pause
exit /b 1
