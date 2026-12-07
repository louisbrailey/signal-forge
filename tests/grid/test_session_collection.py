"""The desktop grid sidecar accepts and records only a verified session."""

from __future__ import annotations

import gzip
import hashlib
import json
from datetime import UTC, date, datetime, time
from decimal import Decimal
from pathlib import Path
from runpy import run_path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from signalforge.config.research import GridConfig, ResearchConfig
from signalforge.db.models import AuditLog, BulkFile, GridPosition, GridTradeRow, OHLCVDaily
from signalforge.grid.live import ensure_grid_account

TARGET = date(2026, 12, 7)
PREVIOUS = date(2026, 12, 4)
EARLIER = date(2026, 12, 3)
AFTER_CLOSE = datetime(2026, 12, 8, 2, 30, tzinfo=UTC)


@pytest.fixture
def collector(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    path = Path(__file__).resolve().parents[2] / "scripts" / "collect_grid_session.py"
    scope = run_path(str(path))["collect"].__globals__

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[no-untyped-def]
            return AFTER_CLOSE.astimezone(tz)

    cfg = ResearchConfig(grid=GridConfig(enabled=True, universe_size=1))
    monkeypatch.setitem(scope, "datetime", Clock)
    monkeypatch.setitem(scope, "effective_research_config", lambda _db: cfg)
    return scope


def archive(
    tmp_path: Path,
    collector: dict[str, Any],
    day: date,
    fetched_at: datetime,
    price: float,
    *,
    bar_day: date | None = None,
) -> BulkFile:
    stamp = datetime.combine(bar_day or day, time.min, collector["NEW_YORK"]).timestamp()
    data = {"T": "AAA", "o": price, "h": price, "l": price, "c": price, "v": 1e6}
    payload = json.dumps({"status": "DELAYED", "results": [{**data, "t": int(stamp * 1000)}]})
    raw = payload.encode()
    blob = gzip.compress(raw)
    path = tmp_path / f"{day}.json.gz"
    path.write_bytes(blob)
    return BulkFile(
        source="massive_grouped",
        session_date=day,
        path=str(path),
        sha256=hashlib.sha256(raw).hexdigest(),
        bytes_gz=len(blob),
        bytes_raw=len(raw),
        row_count=1,
        adjusted_as_of=day,
        fetched_at=fetched_at,
        status="ok",
    )


def test_collects_only_verified_dates_and_commits_once(
    session: Session, tmp_path: Path, collector: dict[str, Any]
) -> None:
    rank = tmp_path / "held.json"
    rank.write_text('["AAA"]', encoding="utf-8")
    account = ensure_grid_account(session, GridConfig(enabled=True))
    session.add(
        GridPosition(
            account_id=account.id,
            symbol="AAA",
            qty=Decimal(0),
            cost_basis=Decimal(0),
            anchor_price=Decimal(100),
            opened_at=AFTER_CLOSE,
            updated_at=AFTER_CLOSE,
        )
    )
    session.add_all(
        [
            archive(tmp_path, collector, EARLIER, datetime(2026, 12, 4, tzinfo=UTC), 100),
            archive(tmp_path, collector, PREVIOUS, datetime(2026, 12, 5, 2, tzinfo=UTC), 90),
            archive(tmp_path, collector, TARGET, datetime(2026, 12, 8, 2, tzinfo=UTC), 91),
        ]
    )
    session.commit()

    run = collector["collect"]
    result = run(AFTER_CLOSE, TARGET, rank, preflight=False)
    assert result["status"] == "collected"
    assert result["exact_pairs"] == result["evaluated"] == result["buys"] == 1
    assert run(AFTER_CLOSE, TARGET, rank, preflight=False)["status"] == "already_collected"
    written = list(
        session.scalars(select(OHLCVDaily.session_date).order_by(OHLCVDaily.session_date))
    )
    assert written == [PREVIOUS, TARGET]
    assert list(session.scalars(select(GridTradeRow.session_date))) == [TARGET]
    receipt = session.scalar(select(AuditLog).where(AuditLog.action == collector["ACTION"]))
    assert receipt is not None
    assert receipt.after_json == result


def test_late_prior_archive_cannot_be_used(
    session: Session, tmp_path: Path, collector: dict[str, Any]
) -> None:
    rank = tmp_path / "held.json"
    rank.write_text('["AAA"]', encoding="utf-8")
    session.add(archive(tmp_path, collector, PREVIOUS, datetime(2026, 12, 7, 15, tzinfo=UTC), 90))
    session.commit()
    result = collector["collect"](AFTER_CLOSE, TARGET, rank, preflight=False)
    assert result["status"] == "missing_prior_before_open"
    assert session.scalar(select(OHLCVDaily)) is None
    assert session.scalar(select(GridTradeRow)) is None


def test_archive_timestamps_must_agree_with_registered_session(
    tmp_path: Path, collector: dict[str, Any]
) -> None:
    bad = archive(tmp_path, collector, PREVIOUS, AFTER_CLOSE, 90, bar_day=EARLIER)
    with pytest.raises(ValueError, match="off-session"):
        collector["archive_prices"](bad, "c")
