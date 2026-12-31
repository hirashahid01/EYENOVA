# EyeNova AI - one-time setup (Windows PowerShell)
# Usage:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "Creating virtual environment (.venv)..."
python -m venv .venv
if (-not (Test-Path ".\.venv\Scripts\python.exe")) { throw "venv creation failed - is Python 3.12+ on PATH?" }

Write-Host "Installing dependencies..."
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

Write-Host "Running tests..."
.\.venv\Scripts\python.exe -m pytest -q
Write-Host "Setup complete. Start the app with:  .\run.ps1"
