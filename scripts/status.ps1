<#
.SYNOPSIS
  Shows the state of each component and where your data lives.
.PARAMETER Quiet
  Exit code only: 0 when API, worker and web are all healthy, else 1.
#>
param([switch]$Quiet)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib.ps1')

$info = Get-AppInfo
$tracked = @(Get-StateServices)
function Get-Tracked([string]$Name) { return ($tracked | Where-Object { $_.name -eq $Name } | Select-Object -First 1) }
function Get-Proc($Svc) { if ($Svc -and (Test-ServiceOwned $Svc)) { return "PID $($Svc.pid)" } return $null }

$apiHealthy = Test-ApiHealthy
$webHealthy = Test-WebHealthy
$age = if ($info) { Get-HeartbeatAge $info.heartbeat_file } else { $null }
$workerHealthy = ($null -ne $age -and $age -lt 20)

$rows = @(
    [pscustomobject]@{ Component = 'API'; State = $(if ($apiHealthy) { 'healthy' } else { 'DOWN' }); Detail = "http://127.0.0.1:$($script:ApiPort)/api/health  $(Get-Proc (Get-Tracked 'api'))" },
    [pscustomobject]@{ Component = 'Worker'; State = $(if ($workerHealthy) { 'healthy' } else { 'DOWN' }); Detail = $(if ($null -ne $age) { "heartbeat {0:N0}s ago  {1}" -f $age, (Get-Proc (Get-Tracked 'worker')) } else { 'no heartbeat' }) },
    [pscustomobject]@{ Component = 'Web UI'; State = $(if ($webHealthy) { 'healthy' } else { 'DOWN' }); Detail = "$($script:WebOrigin)  $(Get-Proc (Get-Tracked 'web'))" }
)
$all = $apiHealthy -and $workerHealthy -and $webHealthy
if ($Quiet) { if ($all) { exit 0 } else { exit 1 } }

Write-Host 'MeetingScribe AI - status' -ForegroundColor White
$rows | Format-Table -AutoSize | Out-String | ForEach-Object { $_.TrimEnd() } | Write-Host
if ($all) { Write-Ok "Everything is running: $($script:WebOrigin)" } else { Write-Warn 'Not fully running. Start with .\scripts\start.ps1 (diagnose with .\scripts\doctor.ps1).' }

if ($info) {
    Write-Step 'Storage locations'
    $recs = @()
    if (Test-Path -LiteralPath $info.recordings_dir) { $recs = @(Get-ChildItem -LiteralPath $info.recordings_dir -Recurse -File -ErrorAction SilentlyContinue) }
    $recBytes = ($recs | Measure-Object -Property Length -Sum).Sum
    Write-Host ('  Database    : {0}' -f $(if ($info.database.path) { $info.database.path } else { $info.database.kind }))
    if ($info.database.path -and (Test-Path -LiteralPath $info.database.path)) { Write-Host ('                {0:N1} MB' -f ((Get-Item -LiteralPath $info.database.path).Length / 1MB)) }
    Write-Host "  Recordings  : $($info.recordings_dir)  ($($recs.Count) file(s), $('{0:N1}' -f ($recBytes / 1MB)) MB)"
    Write-Host "  Backups     : $(Join-Path $script:Root 'backups')"
    Write-Host "  Logs        : $($script:LogDir)"
    Write-Step 'Configuration (secrets are never shown)'
    Write-Host "  Transcription : $($info.transcription_engine) / model $($info.whisper_model) on $($info.whisper_device)"
    Write-Host "  Summaries     : $($info.summary_provider)  (transcript text leaves this PC: $($info.external_ai))"
    Write-Host "  Admin password: $(if ($info.admin_password_set) { 'set' } else { 'not set (local, loopback-only use)' })"
}
