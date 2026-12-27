# Reproducible isolated ED-RC-01 Release Candidate startup script
# Never targets protected runtime (data/edunavika_runtime.db) or historical (edunavika.db).

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

$env:ENV = "demo"
$env:DATABASE_URL = "sqlite:///./data/demo/edunavika_release_candidate.db"
$env:ALLOW_DEV_DEMO_FIXTURES = "true"
if (-not $env:SECRET_KEY) {
    $env:SECRET_KEY = "edunavika-rc-demo-secret-key-at-least-32-chars"
}
$env:VITE_PORT = "3013"
$env:VITE_API_PROXY_TARGET = "http://127.0.0.1:8013"

Write-Host "Starting EduNavika RC Backend on http://127.0.0.1:8013 (DB: data/demo/edunavika_release_candidate.db)..."
$be = Start-Process -FilePath "$RepoRoot\.venv\Scripts\python.exe" -ArgumentList "-m uvicorn backend.app.main:app --host 127.0.0.1 --port 8013" -WorkingDirectory $RepoRoot -PassThru

Write-Host "Starting EduNavika RC Frontend on http://127.0.0.1:3013..."
$fe = Start-Process -FilePath "npm.cmd" -ArgumentList "run dev -- --port 3013" -WorkingDirectory "$RepoRoot\frontend" -PassThru

Write-Host "Release Candidate running. Press Enter to stop both services..."
Read-Host | Out-Null

Stop-Process -Id $be.Id -Force -ErrorAction SilentlyContinue
Stop-Process -Id $fe.Id -Force -ErrorAction SilentlyContinue
Write-Host "Stopped RC services."
