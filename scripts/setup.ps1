$ErrorActionPreference = "Stop"
$projectDir = Split-Path -Parent $PSScriptRoot
$environmentDir = Join-Path $projectDir ".venv"
$projectPython = Join-Path $environmentDir "Scripts\python.exe"

if (-not (Test-Path -LiteralPath $projectPython)) {
    py -3.12 -m venv $environmentDir
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $projectPython -m pip --disable-pip-version-check install -r (Join-Path $projectDir "requirements.txt")
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $projectPython -m pip check
exit $LASTEXITCODE
