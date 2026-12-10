<#
.SYNOPSIS
Starts both the FastAPI backend (port 8000) and Vite React frontend (port 5173)
in separate PowerShell windows for local development and demoing.
#>

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"
$venvUvicorn = Join-Path $backendDir ".venv\Scripts\uvicorn.exe"

if (-not (Test-Path $venvUvicorn)) {
    Write-Error "Backend virtualenv not found at $venvUvicorn. Create backend\.venv and install requirements.txt first."
    exit 1
}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -WorkingDirectory $backendDir -ArgumentList @(
    "-NoExit",
    "-Command",
    "& '.venv\Scripts\uvicorn.exe' app.main:app --reload --host 127.0.0.1 --port 8000"
)

Write-Host "Starting React frontend on http://localhost:5173 ..." -ForegroundColor Green
Start-Process powershell -WorkingDirectory $frontendDir -ArgumentList @(
    "-NoExit",
    "-Command",
    "`$env:Path = 'C:\Program Files\nodejs;' + `$env:Path; npm.cmd run dev -- --host --port 5173"
)

Write-Host "Open http://localhost:5173 in your browser (API docs: http://127.0.0.1:8000/docs)." -ForegroundColor Yellow
