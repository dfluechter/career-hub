[CmdletBinding()]
param(
    [ValidateRange(1, 200)]
    [int]$MaxResults = 25,

    [string]$Provider = "",

    [switch]$JobsOnly,

    [ValidateRange(102400, 52428800)]
    [int]$MaxLogBytes = 1048576
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $repoRoot "logs"
$logFile = Join-Path $logDir "gmail-import.log"
$rotatedLogFile = Join-Path $logDir "gmail-import.log.1"

New-Item -ItemType Directory -Path $logDir -Force | Out-Null

# Einfache Größen-Rotation, damit das lokale Log nicht unbegrenzt wächst
if ((Test-Path -LiteralPath $logFile) -and ((Get-Item -LiteralPath $logFile).Length -ge $MaxLogBytes)) {
    Move-Item -LiteralPath $logFile -Destination $rotatedLogFile -Force
}

$timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Add-Content -LiteralPath $logFile -Encoding UTF8 -Value "[$timestamp] Starte Gmail-Import (MaxResults=$MaxResults, Provider='$Provider', JobsOnly=$JobsOnly)"

$argsList = @(
    "run",
    "python",
    "manage.py",
    "import_gmail_jobs",
    "--non-interactive",
    "--max-results",
    "$MaxResults"
)

if ($Provider.Trim()) {
    $argsList += @("--provider", $Provider.Trim())
}

if ($JobsOnly) {
    $argsList += "--jobs-only"
}

Push-Location -LiteralPath $repoRoot
try {
    $output = & uv @argsList 2>&1
    $exitCode = $LASTEXITCODE

    foreach ($line in $output) {
        $lineStamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
        Add-Content -LiteralPath $logFile -Encoding UTF8 -Value "[$lineStamp] $line"
    }

    $endStamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Add-Content -LiteralPath $logFile -Encoding UTF8 -Value "[$endStamp] Beendet mit Exit-Code $exitCode"
    exit $exitCode
}
catch {
    $errStamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Add-Content -LiteralPath $logFile -Encoding UTF8 -Value "[$errStamp] FEHLER: $($_.Exception.Message)"
    exit 1
}
finally {
    Pop-Location
}
