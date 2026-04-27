@echo off
echo Starting Reporting AI Backend...
call .\backend\venv\Scripts\activate.bat
cd backend
set PYTHONPATH=%cd%
uvicorn app.main:app --reload --port 8000
