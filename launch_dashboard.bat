@echo off
REM Double-click this file to start the dashboard and open it in your browser.
REM Keep this window open while using the dashboard; close it to stop the dashboard.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo The virtual environment is missing. Set it up first - see README.md.
    pause
    exit /b 1
)
echo Starting the S^&P 500 Inclusion Model dashboard at http://localhost:8501 ...
".venv\Scripts\python.exe" -m streamlit run dashboard.py --server.port 8501
pause
