# Run from Task Scheduler or from the project root.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Project .venv Python not found" }
& $python (Join-Path $PSScriptRoot "main.py") @args
exit $LASTEXITCODE
