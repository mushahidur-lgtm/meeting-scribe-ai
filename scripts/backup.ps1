<#
.SYNOPSIS
  Backs up, verifies or restores MeetingScribe AI data (SQLite database + original recordings).
.DESCRIPTION
  Backup : consistent database snapshot (SQLite online-backup API, safe in WAL mode while the app runs) plus
           all recordings, written to backups\meetingscribe-backup-<timestamp>.zip. Never overwrites an
           existing archive, then re-reads it to verify checksums and the database. Environment files, API
           keys, SMTP passwords, session secrets and temp files are NOT included.
  Restore: refuses while the app is running, verifies the archive first, MOVES (never deletes) the current
           database and recordings into storage\pre-restore-<timestamp>\, then restores from the archive.
.EXAMPLE
  .\scripts\backup.ps1
  .\scripts\backup.ps1 -Verify .\backups\meetingscribe-backup-20260101-120000.zip
  .\scripts\backup.ps1 -Restore .\backups\meetingscribe-backup-20260101-120000.zip
#>
param(
    [string]$Destination,
    [string]$Verify,
    [string]$Restore,
    [switch]$Yes
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib.ps1')

if (-not (Test-Path -LiteralPath $script:VenvPython)) { Stop-WithError 'Python environment not found.' 'Run .\scripts\setup.ps1 first.' }

function Invoke-Data([string[]]$DataArgs) {
    $r = Invoke-Capture -Exe $script:VenvPython -Arguments (@('-m', 'app.localdata') + $DataArgs) -WorkDir $script:Backend
    return $r
}

$mode = if ($Verify) { 'Verify' } elseif ($Restore) { 'Restore' } else { 'Backup' }
if ($Verify -and $Restore) { Stop-WithError 'Use either -Verify or -Restore, not both.' }
switch ($mode) {
    'Backup' {
        $dest = if ($Destination) { $Destination } else { Join-Path $script:Root 'backups' }
        Write-Host 'MeetingScribe AI - backup' -ForegroundColor White
        $r = Invoke-Data @('backup', '--dest', $dest)
        if ($r.Code -ne 0) { Stop-WithError ($r.Output -replace '^ERROR:\s*', '') 'Nothing was changed.' }
        $res = ConvertFrom-JsonLoose $r.Output
        Write-Ok "Backup written and verified: $($res.backup)"
        Write-Info ('{0:N1} MB. Contains: database snapshot, recordings, manifest with SHA-256 checksums. No secrets or .env files.' -f ($res.size / 1MB))
        Write-Info 'Copy the archive somewhere else too (external drive or cloud) - a backup on the same disk does not survive disk failure.'
    }
    'Verify' {
        $r = Invoke-Data @('verify', (Resolve-Path -LiteralPath $Verify).Path)
        $res = $null
        try { $res = ConvertFrom-JsonLoose $r.Output } catch { }
        if ($res -and $res.ok) { Write-Ok 'Archive is intact (checksums and database integrity verified).' }
        else { Stop-WithError ('Archive failed verification: ' + $(if ($res) { $res.problems -join '; ' } else { $r.Output })) }
    }
    'Restore' {
        Write-Host 'MeetingScribe AI - restore' -ForegroundColor White
        $archive = (Resolve-Path -LiteralPath $Restore).Path
        $running = @(Get-StateServices | Where-Object { Test-ServiceOwned $_ })
        if ($running.Count -gt 0 -or -not (Test-PortFree $script:ApiPort)) { Stop-WithError "The application (or something on port $($script:ApiPort)) is running." 'Run .\scripts\stop.ps1 first.' }
        if (-not $Yes) {
            Write-Warn 'Restore replaces the current database and recordings with the archive contents.'
            Write-Info 'Your current data is MOVED to storage\pre-restore-<timestamp>\ (not deleted), so you can undo this.'
            $answer = Read-Host "Type RESTORE to continue"
            if ($answer -ne 'RESTORE') { Stop-WithError 'Cancelled; nothing was changed.' }
        }
        $r = Invoke-Data @('restore', $archive)
        if ($r.Code -ne 0) { Stop-WithError ($r.Output -replace '^ERROR:\s*', '') 'Nothing was deleted.' }
        $res = ConvertFrom-JsonLoose $r.Output
        Write-Ok "Restored $($res.meetings) meeting(s), $($res.transcripts) transcript(s), $($res.restored_recordings) recording file(s)."
        Write-Info "Previous data was moved to: $($res.previous_data_moved_to)"
        Write-Host ''
        Write-Host 'Verify the restore:' -ForegroundColor White
        Write-Host '  1. .\scripts\start.ps1'
        Write-Host '  2. Open http://localhost:3000/meetings - your meetings should be listed.'
        Write-Host '  3. Open a meeting: the transcript, notes and exports should load.'
        Write-Host '  4. Once satisfied, you may delete the pre-restore folder yourself to reclaim disk space.'
    }
}
