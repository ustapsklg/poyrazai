@echo off
cd /d "%~dp0"

:: Port 8501 kullaniliyorsa serbest birak
for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| findstr ":8501 "') do (
    taskkill /PID %%a /F >nul 2>&1
)

python -m streamlit run streamlit_app.py --server.port 8501 --browser.gatherUsageStats false
pause
