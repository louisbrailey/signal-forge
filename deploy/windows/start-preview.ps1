$ErrorActionPreference = 'Stop'

$project = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$python = Join-Path $project '.venv/Scripts/python.exe'
$runtime = Join-Path $env:LOCALAPPDATA 'SignalForge/WindowsPreview'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Install the locked dependencies with uv sync --frozen --extra llm.'
}
if (-not (Test-Path -LiteralPath (Join-Path $runtime 'signalforge.sqlite') -PathType Leaf)) {
    throw 'Initialize the Windows preview database first. See docs/DEPLOYMENT.md.'
}

# Set preview environment variables inside Python so they cannot leak into the
# PowerShell session that launches the preview.
& $python -I (Join-Path $PSScriptRoot "start-preview.py") $runtime
if ($LASTEXITCODE -ne 0) { throw "Dashboard exited with code $LASTEXITCODE." }
