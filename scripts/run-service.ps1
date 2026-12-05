# Body of one service window. Started by start.ps1; you normally never run this directly.
# NOTE: no $ErrorActionPreference = 'Stop' here. On Windows PowerShell 5.1 a native program writing to stderr
# (uvicorn logs there) would otherwise be treated as a terminating error and kill the service.
param([string]$Name)
if ($Name -notin @('api', 'worker', 'web')) { Write-Host "Usage: run-service.ps1 -Name api|worker|web"; exit 2 }

. (Join-Path $PSScriptRoot 'lib.ps1')

$host.UI.RawUI.WindowTitle = "MeetingScribe AI - $Name"
if (-not (Test-Path -LiteralPath $script:LogDir)) { New-Item -ItemType Directory -Path $script:LogDir | Out-Null }
$log = Join-Path $script:LogDir "$Name.log"

$env:PYTHONUNBUFFERED = '1'
$env:PYTHONUTF8 = '1'

function Invoke-Service([string]$Exe, [string[]]$Arguments, [string]$WorkDir) {
    Set-Location -LiteralPath $WorkDir
    Write-Host ("[{0}] {1} {2}" -f $Name, $Exe, ($Arguments -join ' ')) -ForegroundColor Cyan
    # "$_" turns native stderr ErrorRecords into plain text lines; Tee-Object keeps a copy in logs\<name>.log
    & $Exe @Arguments 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $log -Append
    Write-Host ''
    Write-Host "[$Name] exited with code $LASTEXITCODE. See $log or scroll up for the error." -ForegroundColor Yellow
    # Keep the window (and the error text) visible; start.ps1 / stop.ps1 close it.
    [void](Read-Host 'Press Enter to close this window')
}

switch ($Name) {
    'api' {
        Invoke-Service $script:VenvPython @('-m', 'uvicorn', 'app.main:app', '--host', $script:AppListenHost, '--port', "$($script:ApiPort)") $script:Backend
    }
    'worker' {
        # One machine, one worker: jobs left "running" by a previous worker are requeued at start.
        $env:WORKER_REQUEUE_ON_START = 'true'
        Invoke-Service $script:VenvPython @('-m', 'app.worker') $script:Backend
    }
    'web' {
        $node = Get-CommandPath 'node'
        if (-not $node) { Write-Host 'node was not found on PATH.' -ForegroundColor Red; break }
        $env:BACKEND_URL = $script:BackendUrl
        $next = Join-Path $script:Frontend 'node_modules\next\dist\bin\next'
        # -H is essential: `next start` listens on 0.0.0.0 (all interfaces) unless told otherwise.
        Invoke-Service $node @($next, 'start', '-H', $script:AppListenHost, '-p', "$($script:WebPort)") $script:Frontend
    }
}
