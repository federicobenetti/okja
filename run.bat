@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    py -3 -m venv .venv
    if errorlevel 1 python -m venv .venv
    if errorlevel 1 goto fail
)
fc /b requirements.txt .venv\forma_requirements.txt >nul 2>&1
if errorlevel 1 (
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    if errorlevel 1 goto fail
    copy /y requirements.txt .venv\forma_requirements.txt >nul
)
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.headless false --browser.gatherUsageStats false
if errorlevel 1 goto fail
exit /b 0
:fail
echo Forma could not start. See README.md for setup instructions.
pause
exit /b 1
