$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$PythonExe = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $PythonExe)) {
    Write-Host "Backend virtual environment not found at $PythonExe" -ForegroundColor Red
    Write-Host "Run: cd backend; uv venv --python 3.11 .venv; uv pip install --python .venv\Scripts\python.exe -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

Write-Host "Starting AttendAI Backend (http://127.0.0.1:8000)..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath $PythonExe `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -PassThru

Write-Host "Starting AttendAI Frontend (http://127.0.0.1:5173)..." -ForegroundColor Cyan
$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" `
    -WorkingDirectory $FrontendDir `
    -PassThru

Write-Host ""
Write-Host "AttendAI is running:" -ForegroundColor Green
Write-Host "  Frontend : http://localhost:5173/login"
Write-Host "  Backend  : http://127.0.0.1:8000/health"
Write-Host "  Teacher  : teacher@attendai.edu / Teacher@12345"
Write-Host "  Admin    : admin@attendai.edu / Admin@12345"
Write-Host ""
Write-Host "Press Ctrl+C to stop both servers." -ForegroundColor Yellow

try {
    while (-not $backendProc.HasExited -and -not $frontendProc.HasExited) {
        Start-Sleep -Seconds 1
    }
}
finally {
    if ($backendProc -and -not $backendProc.HasExited) {
        Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
    }
    if ($frontendProc -and -not $frontendProc.HasExited) {
        Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue
    }
    Write-Host "AttendAI stopped." -ForegroundColor Yellow
}
