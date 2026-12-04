<#
.SYNOPSIS
  Stops MeetingScribe AI. Only processes this script can prove belong to this repository are terminated:
  tracked service windows (PID + creation time + command line inside the repo), their child processes, and
  untracked leftovers whose command line is this repo's API (:8000), web server (:3000) or service window.
  Unrelated python/node processes are never touched.
#>
param([switch]$Quiet)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib.ps1')

function Say([string]$Kind, [string]$Text) {
    if ($Quiet -and $Kind -ne 'bad') { return }
    switch ($Kind) { 'ok' { Write-Ok $Text } 'warn' { Write-Warn $Text } 'bad' { Write-Bad $Text } default { Write-Info $Text } }
}

if (-not $Quiet) { Write-Host 'MeetingScribe AI - stop' -ForegroundColor White }
$stopped = 0
$tracked = @(Get-StateServices)
# Stop in reverse start order: web, worker, api.
foreach ($svc in @($tracked | Sort-Object { switch ($_.name) { 'web' { 0 } 'worker' { 1 } default { 2 } } })) {
    if (Test-ServiceOwned $svc) {
        $kids = @(Get-Descendants ([int]$svc.pid))
        Stop-ProcessTree ([int]$svc.pid)
        $stopped += 1 + $kids.Count
        Say 'ok' "Stopped $($svc.name) (PID $($svc.pid) and $($kids.Count) child process(es))."
    } elseif (Get-Process -Id ([int]$svc.pid) -ErrorAction SilentlyContinue) {
        Say 'warn' "PID $($svc.pid) recorded for '$($svc.name)' is now a different program; left alone."
    } else {
        Say 'info' "$($svc.name) was not running."
    }
}

foreach ($p in @(Get-ProjectOrphans)) {
    if (Get-Process -Id ([int]$p.ProcessId) -ErrorAction SilentlyContinue) {
        Stop-ProcessTree ([int]$p.ProcessId)
        $stopped += 1
        Say 'ok' "Stopped leftover project process $($p.Name) (PID $($p.ProcessId))."
    }
}

Remove-Item -LiteralPath $script:StateFile -Force -ErrorAction SilentlyContinue
$info = Get-AppInfo
if ($info -and $info.heartbeat_file) { Remove-Item -LiteralPath $info.heartbeat_file -Force -ErrorAction SilentlyContinue }

# Verify: ports released, nothing of ours left.
$deadline = (Get-Date).AddSeconds(15)
do {
    $busy = @($script:ApiPort, $script:WebPort | Where-Object { -not (Test-PortFree $_) })
    $left = @(Get-ProjectOrphans)
    if ($busy.Count -eq 0 -and $left.Count -eq 0) { break }
    Start-Sleep -Milliseconds 500
} while ((Get-Date) -lt $deadline)

if ($busy.Count -gt 0) {
    $who = @($busy | ForEach-Object { $o = Get-PortOwnerPid $_; if ($o) { $q = Get-Process -Id $o -ErrorAction SilentlyContinue; "port $_ held by $(if ($q) { $q.ProcessName } else { 'PID ' + $o }) (PID $o)" } })
    Say 'bad' ('Port(s) still in use after stop: ' + ($who -join '; ') + '. They belong to another program and were not touched.')
    exit 1
}
if ($left.Count -gt 0) { Say 'bad' "$($left.Count) project process(es) did not exit."; exit 1 }
if ($stopped -eq 0) { Say 'info' 'Nothing was running.' } else { Say 'ok' "MeetingScribe AI is stopped; ports $($script:ApiPort) and $($script:WebPort) are free." }
