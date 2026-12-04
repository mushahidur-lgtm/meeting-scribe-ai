<#
.SYNOPSIS
  Diagnoses a MeetingScribe AI installation. Prints no secrets. Exit code 1 if any check FAILS.
.PARAMETER RequireRunning
  Treat a stopped API / worker / web UI as a failure (used by CI after start.ps1).
#>
param([switch]$RequireRunning)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib.ps1')

$script:Fails = 0
$script:Warns = 0
function Pass([string]$t) { Write-Ok $t }
function Warn([string]$t) { $script:Warns++; Write-Warn $t }
function Fail([string]$t, [string]$fix) { $script:Fails++; Write-Bad $t; if ($fix) { Write-Host "         fix: $fix" -ForegroundColor Yellow } }

Write-Host 'MeetingScribe AI - doctor' -ForegroundColor White
Write-Host "PowerShell $($PSVersionTable.PSVersion)  |  Windows $([Environment]::OSVersion.Version)"

# ---- Python / venv
Write-Step 'Python and backend'
if (-not (Test-Path -LiteralPath $script:VenvPython)) {
    Fail 'Virtual environment backend\.venv is missing.' 'Run .\scripts\setup.ps1'
    $venvVersion = $null
} else {
    $venvVersion = Get-PythonVersion $script:VenvPython
    if (-not $venvVersion) { Fail 'backend\.venv Python does not run.' 'Delete backend\.venv yourself and run setup.ps1 again.' }
    elseif (Test-PythonSupported $venvVersion) { Pass "Virtual environment uses Python $venvVersion$(if ($venvVersion.Minor -ne 12) { ' (3.12 is the tested version)' })" }
    else { Fail "Python $venvVersion is outside the supported range 3.11 - 3.13." 'Recreate backend\.venv with Python 3.12.' }
}
if ($venvVersion) {
    $mods = @('fastapi', 'uvicorn', 'sqlalchemy', 'alembic', 'docx', 'faster_whisper', 'av', 'imageio_ffmpeg', 'httpx', 'pydantic_settings')
    $code = 'import importlib.util as u,sys;print(chr(44).join(m for m in sys.argv[1:] if u.find_spec(m) is None))'
    $missing = (Invoke-Capture -Exe $script:VenvPython -Arguments (@('-c', $code) + $mods)).Output
    if ($missing) { Fail "Missing Python packages: $missing" 'Run .\scripts\setup.ps1' } else { Pass 'Backend dependencies are importable.' }
}

# ---- Node
Write-Step 'Node.js and frontend'
$node = Get-CommandPath 'node'
if (-not $node) { Fail 'Node.js not found on PATH.' 'winget install OpenJS.NodeJS.LTS, then reopen PowerShell.' }
else {
    $nv = (Invoke-Capture -Exe $node -Arguments @('--version')).Output.TrimStart('v')
    if ([version]($nv -replace '[^\d\.].*$', '') -ge [version]'22.0') { Pass "Node.js $nv" } else { Fail "Node.js $nv is older than 22." 'Install the current LTS.' }
}
$npm = Get-CommandPath 'npm'
if ($npm) { Pass "npm $((Invoke-Capture -Exe $npm -Arguments @('--version')).Output)" } else { Fail 'npm not found.' 'Reinstall Node.js.' }
if (Test-Path -LiteralPath (Join-Path $script:Frontend 'node_modules\next')) { Pass 'Frontend dependencies are installed.' }
else { Fail 'frontend\node_modules is missing.' 'Run .\scripts\setup.ps1' }

# ---- configuration (resolved by the app itself; booleans only)
Write-Step 'Configuration'
$info = $null
if ($venvVersion) { $info = Get-AppInfo }
if (-not (Test-Path -LiteralPath (Join-Path $script:Backend '.env'))) { Fail 'backend\.env is missing.' 'Run .\scripts\setup.ps1' } else { Pass 'backend\.env exists.' }
if (-not $info) { Fail 'The backend could not load its configuration.' "Run: cd backend; .\.venv\Scripts\python.exe -m app.localdata info" }
else {
    if (($info.cors_origins -split ',') -contains $script:WebOrigin) { Pass "CORS allows $($script:WebOrigin)" } else { Fail "CORS_ORIGINS does not include $($script:WebOrigin)." "Add CORS_ORIGINS=$($script:WebOrigin) to backend\.env" }
    $origin = Get-FrontendOrigin
    if ($origin -eq $script:ApiOrigin) { Pass "Frontend uploads go to $origin" }
    elseif ($origin) { Warn "NEXT_PUBLIC_API_ORIGIN is $origin (expected $($script:ApiOrigin))." }
    else { Warn 'NEXT_PUBLIC_API_ORIGIN is not set; large uploads would use the Next.js proxy and may reset. Run setup.ps1.' }
    if ($info.app_env -eq 'production' -and -not $info.admin_password_set) { Fail 'APP_ENV=production needs ADMIN_PASSWORD.' 'Set APP_ENV=development for local use.' }
    if ($info.session_secret_is_default) { Warn 'SESSION_SECRET is a default/short value. Run setup.ps1 on a fresh backend\.env or set a long random value.' } else { Pass 'SESSION_SECRET is set (value hidden).' }
    Write-Info ("Admin password: " + $(if ($info.admin_password_set) { 'set' } else { 'not set (OK for loopback-only personal use; setup.ps1 -SetAdminPassword adds one)' }))
    if ($info.transcription_engine -eq 'fake') { Warn 'TRANSCRIPTION_ENGINE=fake: placeholder transcripts (testing only).' } else { Pass "Transcription: $($info.transcription_engine), model '$($info.whisper_model)' on $($info.whisper_device)" }
    if ($info.summary_provider -eq 'fake') { Warn 'SUMMARY_PROVIDER=fake: notes are placeholders. Configure anthropic or an OpenAI-compatible endpoint.' }
    elseif (-not $info.ai_configured) { Fail "SUMMARY_PROVIDER=$($info.summary_provider) but no AI key / base URL is configured." 'Set AI_API_KEY (or AI_BASE_URL) in backend\.env' }
    else { Pass "Summaries: $($info.summary_provider) (key/endpoint configured, value hidden)" }
    if ($info.external_ai) { Warn 'PRIVACY: transcript TEXT is sent to the external AI provider when you generate notes. Audio is never sent.' }
}
if ($info -and $info.email_backend -eq 'smtp') { if ($info.smtp_configured) { Pass 'SMTP host and sender are configured (credentials hidden).' } else { Write-Info 'SMTP is not configured: emailing is unavailable, DOCX downloads still work.' } }

# ---- ffmpeg
Write-Step 'FFmpeg'
if ($info -and $info.ffmpeg) { Pass "FFmpeg available: $($info.ffmpeg)" } elseif ($info) { Fail 'FFmpeg not found.' 'pip install imageio-ffmpeg (setup.ps1 does this) or install ffmpeg on PATH.' }

# ---- storage
Write-Step 'Storage'
if ($info) {
    $dirs = @($info.storage_dir, $info.recordings_dir)
    foreach ($d in $dirs) {
        try {
            if (-not (Test-Path -LiteralPath $d)) { New-Item -ItemType Directory -Path $d -Force | Out-Null }
            $probe = Join-Path $d ('.doctor-' + [guid]::NewGuid().ToString('N') + '.tmp')
            [IO.File]::WriteAllText($probe, 'x'); Remove-Item -LiteralPath $probe -Force
            Pass "Writable: $d"
        } catch { Fail "Cannot write to $d" 'Check folder permissions or antivirus controlled-folder-access.' }
    }
    if ($info.database.path) {
        if (Test-Path -LiteralPath $info.database.path) { Pass ('Database file present ({0:N1} MB)' -f ((Get-Item -LiteralPath $info.database.path).Length / 1MB)) }
        else { Write-Info 'Database not created yet (it is created on first start).' }
    }
    $free = (Get-PSDrive -Name ($info.storage_dir.Substring(0, 1)) -ErrorAction SilentlyContinue).Free
    if ($null -ne $free) {
        $gb = [math]::Round($free / 1GB, 1)
        if ($gb -lt 1) { Fail "Only $gb GB free on the storage drive." 'Free some space; recordings and models need room.' }
        elseif ($gb -lt 5) { Warn "$gb GB free on the storage drive (recommended: 5 GB+ plus the size of your recordings)." }
        else { Pass "$gb GB free on the storage drive." }
    }
    $hf = Join-Path $env:USERPROFILE ".cache\huggingface\hub\models--Systran--faster-whisper-$($info.whisper_model)"
    if ($info.transcription_engine -eq 'faster_whisper') {
        if (Test-Path -LiteralPath $hf) { Pass "Whisper model '$($info.whisper_model)' is already downloaded." }
        else { Write-Info "Whisper model '$($info.whisper_model)' is not downloaded yet; it downloads on first transcription (internet needed once)." }
    }
}

# ---- ports and services
Write-Step 'Ports and services'
$tracked = @(Get-StateServices)
$ownedPids = @($tracked | Where-Object { Test-ServiceOwned $_ } | ForEach-Object { [int]$_.pid })
$running = $ownedPids.Count -gt 0
foreach ($pair in @(@('API', $script:ApiPort), @('Web UI', $script:WebPort))) {
    $name = $pair[0]; $port = [int]$pair[1]
    if (Test-PortFree $port) { if ($running) { Warn "$name port $port is free although a tracked instance exists." } else { Pass "Port $port is free." } }
    elseif ($running) { Pass "Port $port is in use by MeetingScribe AI (expected while running)." }
    else {
        $o = Get-PortOwnerPid $port; $pn = if ($o) { (Get-Process -Id $o -ErrorAction SilentlyContinue).ProcessName } else { 'unknown' }
        Fail "Port $port is held by another program ($pn, PID $o)." 'Close it before starting MeetingScribe AI.'
    }
}
function Down([string]$what) { if ($RequireRunning) { Fail "$what is not running." '.\scripts\start.ps1' } else { Write-Info "$what is not running (start it with .\scripts\start.ps1)." } }
if (Test-ApiHealthy) { Pass 'API health endpoint answers {"status":"ok"} (checks the database too).' } else { Down 'API' }
$age = if ($info) { Get-HeartbeatAge $info.heartbeat_file } else { $null }
if ($null -ne $age -and $age -lt 20) { Pass ('Worker is polling (heartbeat {0:N0}s ago).' -f $age) } else { Down 'Worker' }
if (Test-WebHealthy) { Pass 'Web UI answers /login and proxies /api/health.' } else { Down 'Web UI' }
if ($running -and -not (Test-ApiHealthy)) { Fail 'Processes are tracked but the API is not healthy.' 'See logs\api.log' }

Write-Step 'Notes'
Write-Info "Open the app at $($script:WebOrigin) (not 127.0.0.1:3000: browser uploads are allowed only from that origin)."
Write-Info "Execution policy (CurrentUser): $(Get-ExecutionPolicy -Scope CurrentUser). Use 'powershell -ExecutionPolicy Bypass -File .\scripts\<name>.ps1' if scripts are blocked."

Write-Host ''
if ($script:Fails -gt 0) { Write-Host "$($script:Fails) problem(s), $($script:Warns) warning(s)." -ForegroundColor Red; exit 1 }
Write-Host "No problems found ($($script:Warns) warning(s))." -ForegroundColor Green
