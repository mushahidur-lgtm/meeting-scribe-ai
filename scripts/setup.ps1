<#
.SYNOPSIS
  One-time (and safely repeatable) setup of MeetingScribe AI on Windows.
.DESCRIPTION
  Checks Git, Python and Node, creates the Python virtual environment, installs backend and frontend
  dependencies, and creates backend\.env and frontend\.env.local ONLY when they are missing. Existing
  configuration, passwords and API keys are never overwritten.
.PARAMETER Python
  Full path to a Python 3.11-3.13 interpreter (default: auto-detect, preferring 3.12).
.PARAMETER SetAdminPassword
  Prompt for an optional local admin password and store it in backend\.env (only if none is set yet).
.PARAMETER Force
  With -SetAdminPassword: replace an existing admin password.
.PARAMETER NoInstall
  Skip pip and npm installs (configuration files only).
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
#>
param(
    [string]$Python,
    [switch]$SetAdminPassword,
    [switch]$Force,
    [switch]$NoInstall
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib.ps1')

Write-Host 'MeetingScribe AI - Windows setup' -ForegroundColor White
Write-Host "Folder: $($script:Root)"

# ------------------------------------------------------------------ prerequisites
Write-Step 'Checking prerequisites'

$git = Get-CommandPath 'git'
if ($git) { Write-Ok ((Invoke-Capture -Exe $git -Arguments @('--version')).Output) }
else { Write-Warn 'Git was not found. It is not needed to run the app, only to update it. Install: winget install Git.Git' }

$py = Find-Python $Python
if (-not $py) {
    $hint = 'Install Python 3.12 from https://www.python.org/downloads/windows/ (tick "Add python.exe to PATH" and "py launcher"), or run: winget install Python.Python.3.12'
    if ($Python) { Stop-WithError "The interpreter given with -Python is not usable: $Python" $hint }
    Stop-WithError 'No suitable Python (3.11 - 3.13) was found.' $hint
}
if (-not (Test-PythonSupported $py.Version)) { Stop-WithError "Python $($py.Version) is not supported (need 3.11 - 3.13)." 'Install Python 3.12 and pass -Python <path> if it is not detected.' }
Write-Ok "Python $($py.Version) at $($py.Path)"
if ($py.Version.Minor -ne 12) { Write-Warn "Python 3.12 is the tested version; $($py.Version.Major).$($py.Version.Minor) is accepted but less exercised. Install 3.12 and re-run if you hit problems." }
if (-not (Get-CommandPath 'py')) { Write-Warn 'The Python launcher (py.exe) is not installed. Setup works without it, but it makes multiple Python versions easier.' }

$node = Get-CommandPath 'node'
$npm = Get-CommandPath 'npm'
if (-not $node -or -not $npm) { Stop-WithError 'Node.js 22+ and npm were not found.' 'Install from https://nodejs.org/ (LTS) or run: winget install OpenJS.NodeJS.LTS  - then open a new PowerShell window.' }
$nodeVersion = (Invoke-Capture -Exe $node -Arguments @('--version')).Output.TrimStart('v')
$npmVersion = (Invoke-Capture -Exe $npm -Arguments @('--version')).Output
if ([version]($nodeVersion -replace '[^\d\.].*$', '') -lt [version]'22.0') { Stop-WithError "Node.js $nodeVersion is too old (need 22 or newer)." 'Install the current LTS from https://nodejs.org/.' }
Write-Ok "Node.js $nodeVersion, npm $npmVersion"
Write-Info 'Docker Desktop is NOT required for local use.'

# ------------------------------------------------------------------ python environment
Write-Step 'Python virtual environment (backend\.venv)'
if (Test-Path -LiteralPath $script:VenvPython) {
    $vv = Get-PythonVersion $script:VenvPython
    if (-not $vv) { Stop-WithError 'backend\.venv exists but its Python does not run (it may have been created for a Python that is gone).' 'Rename or delete the backend\.venv folder yourself, then run setup again. Setup never deletes it for you.' }
    if (-not (Test-PythonSupported $vv)) { Stop-WithError "backend\.venv uses unsupported Python $vv." 'Rename or delete backend\.venv yourself, then run setup again.' }
    Write-Ok "Reusing existing environment (Python $vv)."
} else {
    $r = Invoke-Capture -Exe $py.Path -Arguments @('-m', 'venv', (Join-Path $script:Backend '.venv'))
    if ($r.Code -ne 0) { Stop-WithError "Could not create the virtual environment: $($r.Output)" 'Make sure the Python installation includes the venv module (re-run the Python installer and choose Modify).' }
    Write-Ok 'Created backend\.venv'
}

if (-not $NoInstall) {
    Write-Step 'Installing backend dependencies (pip)'
    Write-Info 'This downloads faster-whisper, ctranslate2, FastAPI and test tools; several hundred MB on a first run.'
    Push-Location $script:Backend
    try {
        & $script:VenvPython -m pip install --disable-pip-version-check -r requirements-dev.txt
        if ($LASTEXITCODE -ne 0) { Stop-WithError 'pip install failed.' 'Check your internet connection and any proxy/VPN, then re-run setup. The message above shows the failing package.' }
    } finally { Pop-Location }
    Write-Ok 'Backend dependencies installed.'

    Write-Step 'Installing frontend dependencies (npm ci)'
    Push-Location $script:Frontend
    try {
        & npm ci --no-fund --no-audit
        if ($LASTEXITCODE -ne 0) { Stop-WithError 'npm ci failed.' 'Check your internet connection. If a previous install was interrupted, delete frontend\node_modules and retry.' }
    } finally { Pop-Location }
    Write-Ok 'Frontend dependencies installed.'
}

# ------------------------------------------------------------------ configuration files (never overwritten)
Write-Step 'Configuration'
$envFile = Join-Path $script:Backend '.env'
$example = Join-Path $script:Root '.env.example'
if (-not (Test-Path -LiteralPath $envFile)) {
    if (-not (Test-Path -LiteralPath $example)) { Stop-WithError '.env.example is missing from the repository root.' 'Re-clone the repository.' }
    $secret = (Invoke-Capture -Exe $script:VenvPython -Arguments @('-c', 'import secrets;print(secrets.token_urlsafe(48))')).Output
    $text = Read-TextFile $example
    $text = [regex]::Replace($text, '(?m)^SESSION_SECRET=.*$', "SESSION_SECRET=$secret")
    $text = [regex]::Replace($text, '(?m)^TRANSCRIPTION_ENGINE=.*$', 'TRANSCRIPTION_ENGINE=faster_whisper')
    if ($text -match '(?m)^CORS_ORIGINS=') { $text = [regex]::Replace($text, '(?m)^CORS_ORIGINS=.*$', "CORS_ORIGINS=$($script:WebOrigin)") }
    else { $text = $text.TrimEnd() + "`r`n`r`n# --- Local (Windows) mode ---`r`nCORS_ORIGINS=$($script:WebOrigin)`r`n" }
    $text = [regex]::Replace($text, '(?m)^WORKER_REQUEUE_ON_START=.*$', 'WORKER_REQUEUE_ON_START=true')
    Write-TextFile $envFile $text
    Write-Ok 'Created backend\.env (random session secret generated; secrets stay in this git-ignored file).'
} else {
    Write-Ok 'backend\.env already exists and was left unchanged.'
    $existing = Read-TextFile $envFile
    if ($existing -notmatch '(?m)^\s*CORS_ORIGINS\s*=') {
        $sep = if ($existing.EndsWith("`n")) { '' } else { "`r`n" }
        Write-TextFile $envFile ($existing + $sep + "CORS_ORIGINS=$($script:WebOrigin)`r`n")
        Write-Warn "CORS_ORIGINS was missing; appended CORS_ORIGINS=$($script:WebOrigin) (nothing else changed)."
    } elseif ($existing -notmatch [regex]::Escape($script:WebOrigin)) {
        Write-Warn "CORS_ORIGINS exists but does not list $($script:WebOrigin). Browser uploads may fail. Edit backend\.env yourself."
    }
}

$envLocal = Join-Path $script:Frontend '.env.local'
$wanted = "NEXT_PUBLIC_API_ORIGIN=$($script:ApiOrigin)"
if (-not (Test-Path -LiteralPath $envLocal)) {
    Write-TextFile $envLocal ($wanted + "`r`n")
    Write-Ok "Created frontend\.env.local ($wanted)."
} else {
    $cur = Get-EnvLocalValue 'NEXT_PUBLIC_API_ORIGIN'
    if (-not $cur) {
        $t = Read-TextFile $envLocal
        $sep = if ($t.Length -eq 0 -or $t.EndsWith("`n")) { '' } else { "`r`n" }
        Write-TextFile $envLocal ($t + $sep + $wanted + "`r`n")
        Write-Warn "frontend\.env.local lacked NEXT_PUBLIC_API_ORIGIN; appended $wanted."
    } elseif ($cur -ne $script:ApiOrigin) {
        Write-Warn "frontend\.env.local sets NEXT_PUBLIC_API_ORIGIN=$cur (expected $($script:ApiOrigin)). Left unchanged."
    } else { Write-Ok 'frontend\.env.local already configured.' }
}

# ------------------------------------------------------------------ optional admin password
if ($SetAdminPassword) {
    Write-Step 'Local admin password (optional)'
    $current = (Read-TextFile $envFile) -split "`r?`n" | Where-Object { $_ -match '^\s*ADMIN_PASSWORD\s*=\s*[^#\s]' } | Select-Object -First 1
    if ($current -and -not $Force) {
        Write-Warn 'An admin password is already configured. Use -Force with -SetAdminPassword to replace it.'
    } else {
        $a = Read-Host 'New admin password (min 8 characters)' -AsSecureString
        $b = Read-Host 'Repeat password' -AsSecureString
        $pa = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($a))
        $pb = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($b))
        if ($pa -ne $pb) { Stop-WithError 'The passwords do not match; nothing was changed.' }
        if ($pa.Length -lt 8) { Stop-WithError 'Password must be at least 8 characters; nothing was changed.' }
        if ($pa -match "[\r\n]") { Stop-WithError 'Password must not contain line breaks.' }
        if ($pa.Contains('${')) { Stop-WithError 'Password must not contain the sequence ${ (the .env loader would treat it as a variable reference).' }
        # Single-quoted dotenv value: no interpolation, so '#', '$', spaces and double quotes survive.
        $quoted = "'" + ($pa -replace '\\', '\\' -replace "'", "\'") + "'"
        $t = Read-TextFile $envFile
        if ($t -match '(?m)^\s*ADMIN_PASSWORD\s*=') { $t = [regex]::Replace($t, '(?m)^\s*ADMIN_PASSWORD\s*=.*$', { param($m) "ADMIN_PASSWORD=$quoted" }) }
        else { $t = $t.TrimEnd() + "`r`nADMIN_PASSWORD=$quoted`r`n" }
        Write-TextFile $envFile $t
        $pa = $null; $pb = $null
        $check = Get-AppInfo
        if ($check -and $check.admin_password_set) { Write-Ok 'Admin password saved to backend\.env (git-ignored). The web UI will ask for it at login.' }
        else { Write-Warn 'Saved, but could not confirm it loads; run .\scripts\doctor.ps1.' }
    }
}

# ------------------------------------------------------------------ summary
Write-Step 'Verifying configuration'
$info = Get-AppInfo
if (-not $info) { Write-Warn 'The backend could not load its configuration yet (dependencies skipped?). Run .\scripts\doctor.ps1.' }
else {
    Write-Ok "Database : $($info.database.path)"
    Write-Ok "Recordings: $($info.recordings_dir)"
    if ($info.ffmpeg) { Write-Ok "FFmpeg   : $($info.ffmpeg)" } else { Write-Warn 'FFmpeg not found (the bundled imageio-ffmpeg is installed with the dependencies; re-run without -NoInstall).' }
    if ($info.summary_provider -eq 'fake') { Write-Warn 'SUMMARY_PROVIDER=fake: meeting notes use a simple placeholder generator. Choose a real provider in backend\.env (see docs\LOCAL-WINDOWS.md).' }
}

Write-Host ''
Write-Host 'About transcription models' -ForegroundColor White
Write-Host "  Transcription runs on this PC with Faster-Whisper. The model ('$(if ($info) { $info.whisper_model } else { 'base' })' by default) is downloaded once from Hugging Face"
Write-Host '  the FIRST time you transcribe a recording (base is roughly 150 MB; small ~500 MB; large-v3 ~3 GB).'
Write-Host '  That one download needs internet; afterwards transcription works offline and recordings are never uploaded.'
Write-Host ''
Write-Host 'Setup finished.' -ForegroundColor Green
Write-Host '  Check:   powershell -ExecutionPolicy Bypass -File .\scripts\doctor.ps1'
Write-Host '  Start:   powershell -ExecutionPolicy Bypass -File .\scripts\start.ps1   (opens http://localhost:3000)'
Write-Host '  If PowerShell blocks scripts, either keep using "-ExecutionPolicy Bypass -File" as above, or run once:'
Write-Host '    Set-ExecutionPolicy -Scope CurrentUser RemoteSigned'
