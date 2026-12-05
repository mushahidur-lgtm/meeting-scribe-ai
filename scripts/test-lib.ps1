<#
.SYNOPSIS
  Self-test for scripts\lib.ps1 helpers (admin-password dotenv writing, tolerant JSON parsing).
  Needs backend\.venv (run setup.ps1 first). Writes only to a temp folder. Exits 1 on failure.
#>
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'lib.ps1')
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) { Write-Host 'backend\.venv missing; run scripts\setup.ps1 first.'; exit 1 }

$dir = Join-Path $env:TEMP ('ms-libtest-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $dir | Out-Null
$envFile = Join-Path $dir 'test.env'
$fail = 0
function Check([string]$Name, [bool]$Cond) {
    if ($Cond) { Write-Host "PASS $Name" } else { Write-Host "FAIL $Name"; $script:fail++ }
}

$cases = @("p#ss `$w`"ord\x'y {braces}", 'plain-pass-123', 'with space & # $HOME', "it's a \ test")
$i = 0
foreach ($pw in $cases) {
    $i++
    Write-TextFile $envFile "SESSION_SECRET=abc`r`nADMIN_PASSWORD=`r`nOTHER=1`r`n"
    Set-AdminPasswordInEnv $envFile $pw
    Set-AdminPasswordInEnv $envFile $pw   # replace path must not duplicate the line
    # Env var, not an argument: Windows PowerShell 5.1 mangles embedded double quotes in native-command arguments.
    $env:MS_PW_EXPECT = $pw
    $code = "import sys, os; sys.path.insert(0, r'$root\backend'); from app.config import Settings; print(Settings(_env_file=sys.argv[1]).admin_password == os.environ['MS_PW_EXPECT'])"
    $out = (& $py -I -c $code $envFile) -join ''
    Remove-Item Env:\MS_PW_EXPECT
    $text = Read-TextFile $envFile
    $n = @($text -split "`r?`n" | Where-Object { $_ -match '^ADMIN_PASSWORD' }).Count
    Check "admin password case $i round-trips through the app settings" ($out -eq 'True')
    Check "admin password case $i keeps exactly one ADMIN_PASSWORD line and other settings" (($n -eq 1) -and ($text -match 'OTHER=1'))
}
foreach ($bad in @('short', 'has${var}inside', "line`nbreak-long")) {
    $rejected = $false
    try { Set-AdminPasswordInEnv $envFile $bad } catch { $rejected = $true }
    Check 'unacceptable password rejected' $rejected
}
Check 'JSON with stray braces before and after' ((ConvertFrom-JsonLoose "warn {x} y`n{`n  `"a`": 1`n}`ntrailing {z}").a -eq 1)
Check 'JSON after a one-line brace warning' ((ConvertFrom-JsonLoose "UserWarning {oops}`n{`"a`": 2}").a -eq 2)
Check 'no JSON throws' (& { try { ConvertFrom-JsonLoose 'nothing here' | Out-Null; $false } catch { $true } })

Remove-Item -LiteralPath $dir -Recurse -Force
if ($fail -gt 0) { Write-Host "$fail check(s) failed."; exit 1 }
Write-Host 'All lib checks passed.'
