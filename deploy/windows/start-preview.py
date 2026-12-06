import os
import secrets
import sys
from pathlib import Path

import uvicorn

runtime = Path(sys.argv[1]).resolve()
if sys.stdout is None or sys.stderr is None:
    log = (runtime / "dashboard.log").open("a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = log
key = runtime / "preview-session.key"
try:
    with key.open("x", encoding="ascii") as stream:
        stream.write(secrets.token_urlsafe(48))
except FileExistsError:
    pass
value = key.read_text(encoding="ascii").strip()
if len(value) < 32:
    raise SystemExit("Windows preview session key is invalid")

os.environ.update(
    SIGNALFORGE_DATA_DIR=str(runtime),
    DATABASE_URL="sqlite+pysqlite:///" + (runtime / "signalforge.sqlite").as_posix(),
    APP_ENV="dev",
    APP_HOST="127.0.0.1",
    APP_PORT="8788",
    APP_ALLOWED_HOSTS="127.0.0.1,localhost",
    APP_RUN_SCHEDULER="false",
    APP_ENCRYPTION_KEY=value,
    MARKET_DATA_PROVIDER="fixture",
    MARKET_DATA_PROVIDER_SECONDARY="",
    OPTIONS_PROVIDER="",
    NEWS_PROVIDER="",
    NOTIFICATION_PROVIDER="",
    LLM_PROVIDER="",
    DISCORD_WEBHOOK_URL="",
    STUDY_ACTIVE_REGISTRY_PATH="",
    KRONOS_COMPARISON_STATUS_PATH="",
)
# Resolve .env relative to the preview state, away from the checkout.
os.chdir(runtime)
uvicorn.run("signalforge.app.main:app", host="127.0.0.1", port=8788)
