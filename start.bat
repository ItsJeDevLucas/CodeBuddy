@echo off
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 run.pyw & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw run.pyw & exit /b 0)
echo Python was not found. Install Python 3.10 or newer from https://www.python.org/downloads/
pause
exit /b 1
