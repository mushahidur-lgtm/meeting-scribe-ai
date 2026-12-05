<#
.SYNOPSIS
  Validates that every script in this folder parses (and is ASCII-only) under the PowerShell running it.
  CI runs it under both Windows PowerShell 5.1 and PowerShell 7.
#>
$bad = 0
foreach ($f in Get-ChildItem -LiteralPath $PSScriptRoot -Filter *.ps1) {
    $bytes = [IO.File]::ReadAllBytes($f.FullName)
    if ($bytes | Where-Object { $_ -gt 127 }) { Write-Host "NON-ASCII characters: $($f.Name)"; $bad++ }
    $errs = $null
    [void][System.Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$null, [ref]$errs)
    foreach ($e in $errs) { Write-Host "$($f.Name) line $($e.Extent.StartLineNumber): $($e.Message)"; $bad++ }
}
Write-Host "PowerShell $($PSVersionTable.PSVersion): $bad problem(s)"
if ($bad -gt 0) { exit 1 }
