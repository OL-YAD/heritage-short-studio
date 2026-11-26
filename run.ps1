param(
    [ValidateSet("full", "radio", "dry-run", "test")]
    [string]$Mode = "full"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $RepoRoot

$Py = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    Write-Host "Creating .venv and installing pinned dependencies..."
    python -m venv .venv
    & (Join-Path $RepoRoot ".venv\Scripts\pip.exe") install -r requirements.txt
}

if ($Mode -eq "test") {
    & $Py -m pytest -v
} elseif ($Mode -eq "dry-run") {
    & $Py -m pipeline.run --mode full --dry-run
} else {
    & $Py -m pipeline.run --mode $Mode
}

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
