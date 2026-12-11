# Run Rantai Siaga locally in replay mode (no MAGMA credentials needed).
#   powershell -ExecutionPolicy Bypass -File scripts/run_local.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$env:MAGMA_MODE = "replay"
$env:DB_PATH = "var/local.db"
if (-not $env:JWT_SECRET) { $env:JWT_SECRET = [Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Max 256 })) }
if (-not $env:JURI_PASSWORD) { $env:JURI_PASSWORD = "juri-lokal-123" }
if (-not $env:ADMIN_PASSWORD) { $env:ADMIN_PASSWORD = "admin-lokal-123" }
New-Item -ItemType Directory -Force var | Out-Null
uv sync
uv run rantai-seed --reset
uv run rantai-worker --once
Start-Process -NoNewWindow uv -ArgumentList "run", "rantai-api"
Start-Process -NoNewWindow uv -ArgumentList "run", "rantai-worker"
Set-Location frontend
npm ci
Write-Host "Buka http://localhost:5173  (BPBD: juri / $env:JURI_PASSWORD)"
npm run dev
