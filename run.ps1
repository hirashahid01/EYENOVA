# EyeNova AI - start the app (Windows PowerShell)
# Usage:  powershell -ExecutionPolicy Bypass -File .\run.ps1
Set-Location $PSScriptRoot
.\.venv\Scripts\python.exe -m streamlit run app.py
