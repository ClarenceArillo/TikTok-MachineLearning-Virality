param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    throw "Port $Port is already in use. Stop the older app or choose -Port 8001."
}
Write-Host "Reach Lab landing: http://127.0.0.1:$Port/"
Write-Host "Sign in: http://127.0.0.1:$Port/login"
Write-Host "Use this FastAPI server instead of opening web/index.html directly."
python -m uvicorn src.api:app --host 127.0.0.1 --port $Port --reload
