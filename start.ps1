$ErrorActionPreference = "Stop"
$project = $PSScriptRoot
$docker = Get-Command docker -ErrorAction SilentlyContinue

if ($docker) {
    docker compose up --build -d
    if ($LASTEXITCODE -ne 0) {
        throw "Docker Compose failed. Check the error above and .env configuration."
    }
    $port = 8501
    if (Test-Path (Join-Path $project ".env")) {
        $portLine = Get-Content (Join-Path $project ".env") | Where-Object { $_ -match '^APP_PORT=' } | Select-Object -Last 1
        if ($portLine) { $port = [int](($portLine -split '=', 2)[1]) }
    }
} else {
    $python = Join-Path $project "backend/venv/Scripts/python.exe"
    if (-not (Test-Path $python)) {
        throw "Docker was not found and the project Python environment is missing. Install Docker Desktop or recreate backend/venv from backend/requirements.txt."
    }

    $logs = Join-Path $project "storage/logs"
    New-Item -ItemType Directory -Force -Path $logs | Out-Null
    $env:PYTHONPATH = Join-Path $project "backend"
    $env:DATABASE_URL = "sqlite:///./storage/documind.db"
    $env:UPLOAD_DIR = "storage/uploads"
    $env:EMBEDDING_MODEL = "local-hash-384"

    $apiAlreadyReady = $false
    try { $apiAlreadyReady = (Invoke-RestMethod -Uri "http://127.0.0.1:8000/readyz" -TimeoutSec 2).status -eq "ready" } catch { }
    if (-not $apiAlreadyReady) {
        $apiLog = Join-Path $logs "api.log"
        $apiErrorLog = Join-Path $logs "api-error.log"
        Start-Process -FilePath $python -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000") -WorkingDirectory $project -WindowStyle Hidden -PassThru -RedirectStandardOutput $apiLog -RedirectStandardError $apiErrorLog | Out-Null
    }

    $ready = $apiAlreadyReady
    for ($attempt = 0; $attempt -lt 45 -and -not $ready; $attempt++) {
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/readyz" -TimeoutSec 2
            if ($health.status -eq "ready") { $ready = $true; break }
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    if (-not $ready) {
        $details = if (Test-Path $apiErrorLog) { (Get-Content $apiErrorLog -Tail 30) -join "`n" } else { "No API log was created." }
        throw "DocuMind API did not become ready. $details"
    }

    $frontendAlreadyReady = $false
    try { $frontendAlreadyReady = (Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8502/_stcore/health" -TimeoutSec 2).StatusCode -eq 200 } catch { }
    if (-not $frontendAlreadyReady) {
        $frontendLog = Join-Path $logs "frontend.log"
        $frontendErrorLog = Join-Path $logs "frontend-error.log"
        $streamlit = Join-Path $project "backend/venv/Scripts/streamlit.exe"
        $uiFile = Join-Path $project "frontend/streamlit_app.py"
        Start-Process -FilePath $streamlit -ArgumentList @("run", "`"$uiFile`"", "--server.address=127.0.0.1", "--server.port=8502", "--server.headless=true", "--server.enableAgentApi=true") -WorkingDirectory $project -WindowStyle Hidden -RedirectStandardOutput $frontendLog -RedirectStandardError $frontendErrorLog | Out-Null
        for ($attempt = 0; $attempt -lt 20 -and -not $frontendAlreadyReady; $attempt++) {
            try { $frontendAlreadyReady = (Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8502/_stcore/health" -TimeoutSec 2).StatusCode -eq 200 } catch { Start-Sleep -Seconds 1 }
        }
    }
    $port = 8502
}

$url = "http://localhost:$port"
Write-Host "DocuMind is starting at $url"
try { Start-Process $url } catch { Write-Host "Open $url in your browser." }
