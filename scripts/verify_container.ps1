param([string]$ImageTag = 'tiktok-reach-lab')

$ErrorActionPreference = 'Stop'
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$containerName = 'reach-lab-check-' + [guid]::NewGuid().ToString('N').Substring(0, 12)
$previousKey = $env:VIRALITY_API_KEY
if (-not $env:VIRALITY_API_KEY) { $env:VIRALITY_API_KEY = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N') }
Push-Location $repositoryRoot
try {
    docker build -t $ImageTag .
    if ($LASTEXITCODE -ne 0) { throw 'Container build failed' }
    docker run --detach --name $containerName --publish 127.0.0.1:18080:8000 --env VIRALITY_API_KEY --read-only --tmpfs /tmp --tmpfs /app/state:uid=1000,gid=1000,mode=0700 $ImageTag
    if ($LASTEXITCODE -ne 0) { throw 'Container startup failed' }
    $isReady = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $readiness = Invoke-RestMethod 'http://127.0.0.1:18080/health/ready' -TimeoutSec 2
            $isReady = $readiness.status -eq 'ready'
        } catch {
            $isReady = $false
        }
        if ($isReady) { break }
        Start-Sleep -Seconds 1
    }
    if (-not $isReady) { throw 'Container did not become ready' }
    python scripts/verify_project.py --base-url http://127.0.0.1:18080
    if ($LASTEXITCODE -ne 0) { throw 'Container API verification failed' }
} finally {
    docker logs $containerName
    docker rm --force $containerName
    Pop-Location
    $env:VIRALITY_API_KEY = $previousKey
}
