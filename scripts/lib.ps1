# Shared helpers for the MeetingScribe AI Windows scripts. Dot-source this file; do not run it.
# Compatible with Windows PowerShell 5.1 and PowerShell 7. ASCII only (5.1 reads BOM-less files as ANSI).
# Deliberately does not set $ErrorActionPreference: callers decide (service windows must not use 'Stop').

$script:Root = Split-Path -Parent $PSScriptRoot
$script:Backend = Join-Path $script:Root 'backend'
$script:Frontend = Join-Path $script:Root 'frontend'
$script:VenvPython = Join-Path $script:Backend '.venv\Scripts\python.exe'
$script:RunDir = Join-Path $script:Root '.run'
$script:LogDir = Join-Path $script:Root 'logs'
$script:StateFile = Join-Path $script:RunDir 'state.json'

# Defaults are fixed (8000 / 3000). MS_API_PORT / MS_WEB_PORT exist for CI and for machines where those ports are
# taken; if you change them, also set CORS_ORIGINS and NEXT_PUBLIC_API_ORIGIN to match (process env wins over files).
$script:ApiPort = if ($env:MS_API_PORT) { [int]$env:MS_API_PORT } else { 8000 }
$script:WebPort = if ($env:MS_WEB_PORT) { [int]$env:MS_WEB_PORT } else { 3000 }
$script:ApiOrigin = "http://localhost:$($script:ApiPort)"
$script:WebOrigin = "http://localhost:$($script:WebPort)"
$script:BackendUrl = "http://127.0.0.1:$($script:ApiPort)"
$script:AppListenHost = '127.0.0.1'

# ------------------------------------------------------------------ output
function Write-Step([string]$Text) { Write-Host ''; Write-Host "== $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "  [ OK ] $Text" -ForegroundColor Green }
function Write-Info([string]$Text) { Write-Host "  [info] $Text" -ForegroundColor Gray }
function Write-Warn([string]$Text) { Write-Host "  [WARN] $Text" -ForegroundColor Yellow }
function Write-Bad([string]$Text) { Write-Host "  [FAIL] $Text" -ForegroundColor Red }

function Stop-WithError([string]$Message, [string]$Hint) {
    Write-Bad $Message
    if ($Hint) { Write-Host "         $Hint" -ForegroundColor Yellow }
    exit 1
}

# ------------------------------------------------------------------ files
function Write-TextFile([string]$Path, [string]$Text) {
    # UTF-8 WITHOUT BOM. Out-File / '>' would write UTF-16 or add a BOM on 5.1 and break dotenv parsers.
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

function Read-TextFile([string]$Path) {
    return [System.IO.File]::ReadAllText($Path)  # detects and strips a BOM
}

# Returns the dotenv line value for a password, or throws with the reason it is not acceptable.
# Single-quoted dotenv value: no interpolation, so '#', '$', spaces and double quotes survive.
function ConvertTo-DotenvPassword([string]$Plain) {
    if ($Plain.Length -lt 8) { throw 'Password must be at least 8 characters; nothing was changed.' }
    if ($Plain -match "[\r\n]") { throw 'Password must not contain line breaks.' }
    if ($Plain.Contains('${')) { throw 'Password must not contain the sequence ${ (the .env loader would treat it as a variable reference).' }
    return ("'" + ($Plain -replace '\\', '\\' -replace "'", "\'") + "'")
}

# Writes or replaces ADMIN_PASSWORD in an env file without touching other lines.
function Set-AdminPasswordInEnv([string]$EnvFile, [string]$Plain) {
    $quoted = ConvertTo-DotenvPassword $Plain
    $t = Read-TextFile $EnvFile
    if ($t -match '(?m)^\s*ADMIN_PASSWORD\s*=') { $t = [regex]::Replace($t, '(?m)^\s*ADMIN_PASSWORD\s*=.*$', { param($m) "ADMIN_PASSWORD=$quoted" }) }
    else { $t = $t.TrimEnd() + "`r`nADMIN_PASSWORD=$quoted`r`n" }
    Write-TextFile $EnvFile $t
}

# ------------------------------------------------------------------ native commands
function Invoke-Capture {
    # Run a native command, return @{ Code; Output } without letting stderr become a terminating error on 5.1.
    param([string]$Exe, [string[]]$Arguments, [string]$WorkDir)
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $pushed = $false
    try {
        if ($WorkDir) { Push-Location $WorkDir; $pushed = $true }
        $lines = & $Exe @Arguments 2>&1 | ForEach-Object { "$_" }
        $code = $LASTEXITCODE
    } catch {
        $lines = @("$($_.Exception.Message)")
        $code = 127
    } finally {
        if ($pushed) { Pop-Location }
        $ErrorActionPreference = $old
    }
    return @{ Code = $code; Output = (($lines | Out-String).Trim()) }
}

function Get-CommandPath([string]$Name) {
    $c = Get-Command $Name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return $c.Source }
    return $null
}

function Get-PythonVersion([string]$Exe) {
    $r = Invoke-Capture -Exe $Exe -Arguments @('-c', 'import sys;print(*sys.version_info[:3],sep=chr(46))')
    if ($r.Code -eq 0 -and $r.Output -match '^\d+\.\d+\.\d+$') { return [version]$r.Output }
    return $null
}

function Find-Python([string]$Override) {
    # Prefer 3.12, accept 3.11 - 3.13. Returns @{ Path; Version } or $null.
    if ($Override) {
        $v = Get-PythonVersion $Override
        if ($v) { return @{ Path = $Override; Version = $v } }
        return $null
    }
    $py = Get-CommandPath 'py'
    if ($py) {
        foreach ($minor in '3.12', '3.13', '3.11') {
            $r = Invoke-Capture -Exe $py -Arguments @("-$minor", '-c', 'import sys;print(sys.executable)')
            if ($r.Code -eq 0 -and (Test-Path -LiteralPath $r.Output)) {
                $v = Get-PythonVersion $r.Output
                if ($v) { return @{ Path = $r.Output; Version = $v } }
            }
        }
    }
    foreach ($n in 'python', 'python3') {
        $p = Get-CommandPath $n
        if ($p -and ($p -notmatch 'WindowsApps')) {
            $v = Get-PythonVersion $p
            if ($v -and $v.Major -eq 3 -and $v.Minor -ge 11 -and $v.Minor -le 13) { return @{ Path = $p; Version = $v } }
        }
    }
    return $null
}

function Test-PythonSupported([version]$V) { return ($V.Major -eq 3 -and $V.Minor -ge 11 -and $V.Minor -le 13) }

# Python may print warnings to stderr, which Invoke-Capture merges into the output; keep only the JSON object.
function ConvertFrom-JsonLoose([string]$Text) {
    # Try each line starting with '{' as the start and each '}' (last first) as the end, so stray braces in warnings are skipped.
    $ends = @()
    for ($i = $Text.Length - 1; $i -ge 0; $i--) { if ($Text[$i] -eq '}') { $ends += $i } }
    $pos = 0
    foreach ($line in ($Text -split "`n")) {
        if ($line.StartsWith('{')) {
            foreach ($e in $ends) {
                if ($e -le $pos) { break }
                try { return ($Text.Substring($pos, $e - $pos + 1) | ConvertFrom-Json -ErrorAction Stop) } catch { }
            }
        }
        $pos += $line.Length + 1
    }
    throw 'no JSON object in output'
}

# Resolved, non-secret configuration as the app itself sees it (relative paths, process-env overrides, defaults).
function Get-AppInfo {
    if (-not (Test-Path -LiteralPath $script:VenvPython)) { return $null }
    $r = Invoke-Capture -Exe $script:VenvPython -Arguments @('-m', 'app.localdata', 'info') -WorkDir $script:Backend
    if ($r.Code -ne 0) { return $null }
    try { return (ConvertFrom-JsonLoose $r.Output) } catch { return $null }
}

# ------------------------------------------------------------------ network
function Get-ListenerPorts {
    return @([System.Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | ForEach-Object { $_.Port })
}

function Test-PortFree([int]$Port) { return (-not ((Get-ListenerPorts) -contains $Port)) }

function Get-PortOwnerPid([int]$Port) {
    $c = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return [int]$c.OwningProcess }
    return $null
}

function Get-Http([string]$Url, [int]$TimeoutSec = 5) {
    try {
        $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec $TimeoutSec -ErrorAction Stop
        return @{ Ok = ($r.StatusCode -ge 200 -and $r.StatusCode -lt 300); Status = [int]$r.StatusCode; Body = [string]$r.Content }
    } catch {
        $code = 0
        if ($_.Exception.Response) { try { $code = [int]$_.Exception.Response.StatusCode } catch { $code = 0 } }
        return @{ Ok = $false; Status = $code; Body = '' }
    }
}

function Test-ApiHealthy([int]$TimeoutSec = 3) {
    $r = Get-Http "http://$($script:AppListenHost):$($script:ApiPort)/api/health" $TimeoutSec
    return ($r.Ok -and $r.Body -match '"status"\s*:\s*"ok"')
}

# Through the Next.js rewrite: proves the frontend server, the proxy and the API together.
function Test-WebHealthy([int]$TimeoutSec = 5) {
    $page = Get-Http "http://$($script:AppListenHost):$($script:WebPort)/login" $TimeoutSec
    $prox = Get-Http "http://$($script:AppListenHost):$($script:WebPort)/api/health" $TimeoutSec
    return ($page.Ok -and $prox.Ok -and $prox.Body -match '"status"\s*:\s*"ok"')
}

function Get-HeartbeatAge([string]$HeartbeatFile) {
    if (-not $HeartbeatFile -or -not (Test-Path -LiteralPath $HeartbeatFile)) { return $null }
    return ((Get-Date) - (Get-Item -LiteralPath $HeartbeatFile).LastWriteTime).TotalSeconds
}

# ------------------------------------------------------------------ process tracking
function Get-ProcInfo([int]$ProcId) {
    return Get-CimInstance Win32_Process -Filter "ProcessId=$ProcId" -ErrorAction SilentlyContinue
}

function Get-Descendants([int]$ProcId) {
    $all = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    $found = New-Object System.Collections.Generic.List[int]
    $queue = New-Object System.Collections.Generic.Queue[int]
    $queue.Enqueue($ProcId)
    while ($queue.Count -gt 0) {
        $cur = $queue.Dequeue()
        foreach ($p in $all) {
            if ($p.ParentProcessId -eq $cur -and $p.ProcessId -ne $cur -and -not $found.Contains([int]$p.ProcessId)) {
                $found.Add([int]$p.ProcessId)
                $queue.Enqueue([int]$p.ProcessId)
            }
        }
    }
    return @($found)
}

function Read-State {
    if (Test-Path -LiteralPath $script:StateFile) {
        try { return (Read-TextFile $script:StateFile | ConvertFrom-Json) } catch { return $null }
    }
    return $null
}

function Save-State($State) {
    if (-not (Test-Path -LiteralPath $script:RunDir)) { New-Item -ItemType Directory -Path $script:RunDir | Out-Null }
    Write-TextFile $script:StateFile ($State | ConvertTo-Json -Depth 6)
}

function Get-StateServices {
    $st = Read-State
    if (-not $st -or -not $st.services) { return @() }
    return @($st.services)
}

# A tracked service is "owned" only if the PID still exists, was created when we recorded it (guards against
# PID reuse), and its command line points into this repository (the service windows run scripts\run-service.ps1).
function Test-ServiceOwned($Svc) {
    $p = Get-ProcInfo ([int]$Svc.pid)
    if (-not $p) { return $false }
    try {
        $recorded = [datetime]::Parse($Svc.started, [System.Globalization.CultureInfo]::InvariantCulture, [System.Globalization.DateTimeStyles]::RoundtripKind)
        if ([math]::Abs(($p.CreationDate.ToUniversalTime() - $recorded.ToUniversalTime()).TotalSeconds) -gt 2) { return $false }
    } catch { return $false }
    return ($p.CommandLine -and $p.CommandLine.ToLowerInvariant().Contains($script:Root.ToLowerInvariant()))
}

function Stop-ProcessTree([int]$ProcId) {
    $null = Invoke-Capture -Exe 'taskkill.exe' -Arguments @('/PID', "$ProcId", '/T', '/F')
    if (Get-Process -Id $ProcId -ErrorAction SilentlyContinue) {
        Stop-Process -Id $ProcId -Force -ErrorAction SilentlyContinue
    }
}

function Get-OwnPidChain {
    $chain = New-Object System.Collections.Generic.List[int]
    $cur = $PID
    for ($i = 0; $i -lt 12 -and $cur; $i++) {
        $chain.Add([int]$cur)
        $p = Get-ProcInfo $cur
        if (-not $p -or -not $p.ParentProcessId -or $p.ParentProcessId -eq $cur) { break }
        $cur = [int]$p.ParentProcessId
    }
    return @($chain)
}

# Untracked leftovers of THIS repository only: service windows, the API on :8000 and the web server on :3000.
function Get-ProjectOrphans {
    $root = $script:Root.ToLowerInvariant()
    $own = Get-OwnPidChain
    $hits = @()
    foreach ($p in @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)) {
        if (-not $p.CommandLine -or $own -contains [int]$p.ProcessId) { continue }
        $cl = $p.CommandLine.ToLowerInvariant()
        if (-not $cl.Contains($root)) { continue }
        $isWindow = $cl.Contains('scripts\run-service.ps1')
        $isApi = $cl.Contains('uvicorn app.main:app') -and $cl.Contains("--port $($script:ApiPort)")
        $isWeb = $cl.Contains('next') -and $cl.Contains(' start') -and $cl.Contains("-p $($script:WebPort)")
        if ($isWindow -or $isApi -or $isWeb) { $hits += $p }
    }
    return $hits
}

# ------------------------------------------------------------------ frontend build bookkeeping
function Get-EnvLocalValue([string]$Key) {
    $f = Join-Path $script:Frontend '.env.local'
    if (-not (Test-Path -LiteralPath $f)) { return $null }
    foreach ($line in (Read-TextFile $f) -split "`r?`n") {
        if ($line -match "^\s*$([regex]::Escape($Key))\s*=\s*(.*?)\s*$") { return $Matches[1].Trim('"').Trim("'") }
    }
    return $null
}

function Get-FrontendOrigin {
    if ($env:NEXT_PUBLIC_API_ORIGIN) { return $env:NEXT_PUBLIC_API_ORIGIN }  # process env wins over .env.local in Next.js
    return (Get-EnvLocalValue 'NEXT_PUBLIC_API_ORIGIN')
}

function Get-BuildStampPath { return (Join-Path $script:Frontend '.next\ms-build-stamp.json') }

# NEXT_PUBLIC_* values are inlined into the JS bundle at build time, so a build made for another API origin
# (for example by `npm run e2e`, which uses http://127.0.0.1:8100) would send uploads to the wrong place.
function Test-FrontendBuildCurrent {
    $idFile = Join-Path $script:Frontend '.next\BUILD_ID'
    $stampFile = Get-BuildStampPath
    if (-not (Test-Path -LiteralPath $idFile) -or -not (Test-Path -LiteralPath $stampFile)) { return $false }
    try { $stamp = Read-TextFile $stampFile | ConvertFrom-Json } catch { return $false }
    $buildId = (Read-TextFile $idFile).Trim()
    if ($stamp.build_id -ne $buildId) { return $false }
    if ($stamp.origin -ne (Get-FrontendOrigin)) { return $false }
    if ($stamp.backend -ne $script:BackendUrl) { return $false }  # rewrites are also fixed at build time
    $built = (Get-Item -LiteralPath $idFile).LastWriteTime
    $watch = @((Join-Path $script:Frontend 'package-lock.json'), (Join-Path $script:Frontend 'next.config.ts'))
    $newer = Get-ChildItem -LiteralPath (Join-Path $script:Frontend 'src') -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object { $_.LastWriteTime -gt $built } | Select-Object -First 1
    if ($newer) { return $false }
    foreach ($w in $watch) { if ((Test-Path -LiteralPath $w) -and (Get-Item -LiteralPath $w).LastWriteTime -gt $built) { return $false } }
    return $true
}

function Save-FrontendBuildStamp {
    $idFile = Join-Path $script:Frontend '.next\BUILD_ID'
    $stamp = @{ build_id = (Read-TextFile $idFile).Trim(); origin = (Get-FrontendOrigin); backend = $script:BackendUrl }
    Write-TextFile (Get-BuildStampPath) ($stamp | ConvertTo-Json)
}
