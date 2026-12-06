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
$launch = @'
import os
import secrets
import sys
from pathlib import Path

import uvicorn

runtime = Path(sys.argv[1]).resolve()
key = runtime / 'preview-session.key'
try:
    with key.open('x', encoding='ascii') as stream:
        stream.write(secrets.token_urlsafe(48))
except FileExistsError:
    pass
value = key.read_text(encoding='ascii').strip()
if len(value) < 32:
    raise SystemExit('Windows preview session key is invalid')

os.environ.update(
    SIGNALFORGE_DATA_DIR=str(runtime),
    DATABASE_URL='sqlite+pysqlite:///' + (runtime / 'signalforge.sqlite').as_posix(),
    APP_ENV='dev',
    APP_HOST='127.0.0.1',
    APP_PORT='8788',
    APP_ALLOWED_HOSTS='127.0.0.1,localhost',
    APP_RUN_SCHEDULER='false',
    APP_ENCRYPTION_KEY=value,
    MARKET_DATA_PROVIDER='fixture',
    MARKET_DATA_PROVIDER_SECONDARY='',
    OPTIONS_PROVIDER='',
    NEWS_PROVIDER='',
    NOTIFICATION_PROVIDER='',
    LLM_PROVIDER='',
    DISCORD_WEBHOOK_URL='',
    STUDY_ACTIVE_REGISTRY_PATH='',
    KRONOS_COMPARISON_STATUS_PATH='',
)
# Resolve .env relative to the preview state, away from the checkout.
os.chdir(runtime)
uvicorn.run('signalforge.app.main:app', host='127.0.0.1', port=8788)
'@
& $python -I -c $launch $runtime
if ($LASTEXITCODE -ne 0) { throw "Dashboard exited with code $LASTEXITCODE." }
