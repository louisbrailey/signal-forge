"""Collect one exact NYSE session on the existing mechanical grid paper book."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from datetime import UTC, date, datetime, time, timedelta
from math import isfinite
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from signalforge.data.adapters.massive import completed_session_cutoff
from signalforge.data.calendar import rth_bounds_utc, sessions
from signalforge.db.models import AuditLog, BulkFile, Instrument, OHLCVDaily
from signalforge.db.retry import retry_on_lock
from signalforge.db.session import session_scope
from signalforge.gitinfo import git_sha
from signalforge.grid.live import run_grid_daily
from signalforge.grid.universe import load_universe, resolve_universe_file
from signalforge.killswitch import ensure_not_engaged
from signalforge.settings_store import effective_research_config
from signalforge.universe.normalize import normalize_symbols

NEW_YORK = ZoneInfo("America/New_York")
ACTION = "grid.session_collected"


def archive_prices(archive: BulkFile, field: str) -> dict[str, float]:
    raw = gzip.decompress(Path(archive.path).read_bytes())
    if hashlib.sha256(raw).hexdigest() != archive.sha256:
        raise ValueError("Grouped archive checksum changed")
    body = json.loads(raw)
    rows = body.get("results")
    if not rows or len(rows) != archive.row_count or body.get("status") not in {"OK", "DELAYED"}:
        raise ValueError("Grouped archive response is incomplete")
    midnight = datetime.combine(archive.session_date, time.min, NEW_YORK)
    start_ms = int(midnight.timestamp() * 1000)
    next_ms = int((midnight + timedelta(days=1)).timestamp() * 1000)
    symbols = set()
    prices = {}
    for row in rows:
        symbol = row.get("T")
        price = row.get(field)
        stamp = row.get("t")
        if not isinstance(stamp, int) or not start_ms <= stamp < next_ms:
            raise ValueError("Grouped archive contains off-session timestamps")
        if not isinstance(symbol, str) or not symbol or symbol in symbols:
            raise ValueError("Grouped archive contains invalid or duplicate symbols")
        symbols.add(symbol)
        if isinstance(price, int | float) and isfinite(price) and price > 0:
            prices[symbol] = float(price)
    return prices


def normalized_matches(
    db: Session,
    source: str,
    days: tuple[date, date],
    ordered: list[str],
    closes: dict[str, float],
    opens: dict[str, float],
) -> list[str]:
    previous, target = days
    rows = db.execute(
        select(Instrument.symbol, OHLCVDaily.session_date, OHLCVDaily.open, OHLCVDaily.close)
        .join(Instrument, OHLCVDaily.instrument_id == Instrument.id)
        .where(
            Instrument.symbol.in_(ordered),
            OHLCVDaily.source == source,
            OHLCVDaily.session_date.in_(days),
            OHLCVDaily.is_simulated.is_(False),
            OHLCVDaily.is_adjusted.is_(True),
        )
    )
    matches = {
        (symbol, day)
        for symbol, day, opening, closing in rows
        if (day == previous and closes.get(symbol) == closing)
        or (day == target and opens.get(symbol) == opening)
    }
    return [sym for sym in ordered if (sym, previous) in matches and (sym, target) in matches]


def collect(
    now: datetime, first_session: date, universe_path: Path, *, preflight: bool
) -> dict[str, Any]:
    ensure_not_engaged()
    day = now.astimezone(NEW_YORK).date()
    trading_days = sessions(day - timedelta(days=14), day)
    if day < first_session or len(trading_days) < 2 or trading_days[-1] != day:
        return {"status": "outside_schedule", "session": str(day)}
    previous = trading_days[-2]
    days = (previous, day)
    bounds = rth_bounds_utc(day)
    if bounds is None:
        raise ValueError("Current NYSE session has no trading hours")
    opening, close = bounds
    if not preflight and (now < close or completed_session_cutoff(now) != day):
        return {"status": "waiting_for_close", "session": str(day)}

    # The pinned worker must stay unable to resolve a rank file. This process
    # uses the explicitly supplied held copy and runs under a separate lock.
    try:
        resolve_universe_file()
    except FileNotFoundError:
        pass
    else:
        raise ValueError("Pinned grid worker still has a universe file")
    with session_scope() as db:
        cfg = effective_research_config(db)
        if cfg.execution.enabled or cfg.execution.adapter_name != "paper_reference":
            raise ValueError("Paper reference execution settings required")
        if not cfg.grid.enabled or cfg.grid.source != cfg.universe_pipeline.normalized_source:
            raise ValueError("Grid configuration is disabled or does not match the archive source")
        roster = load_universe(
            cfg.grid.universe_name, top=cfg.grid.universe_size, path=universe_path
        )
        if not roster or len(roster) != cfg.grid.universe_size:
            raise ValueError("Grid universe does not match its configured size")
        entity = f"{cfg.grid.account_name}:{day.isoformat()}"
        recorded = db.scalar(
            select(AuditLog.id).where(AuditLog.action == ACTION, AuditLog.entity == entity)
        )
        if recorded is not None:
            return {"status": "already_collected", "session": str(day), "receipt": recorded}
        archives = {
            row.session_date: row
            for row in db.scalars(
                select(BulkFile).where(
                    BulkFile.source == cfg.grid.source,
                    BulkFile.status == "ok",
                    BulkFile.session_date.in_(days),
                )
            )
        }
        prior = archives.get(previous)
        if (
            prior is None
            or prior.fetched_at >= opening
            or prior.fetched_at.astimezone(NEW_YORK).date() != previous
        ):
            return {"status": "missing_prior_before_open", "session": str(day)}
        closes = archive_prices(prior, "c")
        if preflight:
            return {
                "status": "preflight",
                "session": str(day),
                "previous_session": str(previous),
                "ranked_prior_closes": sum(sym in closes for sym in roster.symbols),
                "prior_fetched_at": prior.fetched_at.isoformat(),
            }
        current = archives.get(day)
        if current is None or not close <= current.fetched_at <= now:
            return {"status": "waiting_for_exact_archive", "session": str(day)}
        opens = archive_prices(current, "o")
        fingerprints = {str(row.session_date): row.sha256 for row in (prior, current)}
        acquired = {str(row.session_date): row.fetched_at.isoformat() for row in (prior, current)}

    ordered = [sym for sym in roster.symbols if sym in opens and sym in closes]
    if not ordered:
        raise ValueError("No ranked symbols in both verified archives")
    ensure_not_engaged()
    with session_scope(write=True) as db:
        normalization = normalize_symbols(
            db, ordered, cfg.universe_pipeline, extra=(), session_dates=days
        )
    with session_scope() as db:
        matched = normalized_matches(db, cfg.grid.source, days, ordered, closes, opens)
    if not matched:
        raise ValueError("No normalized prices agree with both verified archives")

    ensure_not_engaged()
    if datetime.now(NEW_YORK).date() != day:
        raise ValueError("Collection crossed the New York session date")
    with session_scope(write=True) as db:
        result = run_grid_daily(db, cfg=cfg.grid, as_of=day, symbols=matched)
        if not result.ran or result.sessions != {str(day): len(matched)}:
            raise ValueError("Grid evaluator did not process the verified session")
        receipt = {
            "status": "collected",
            "collector_git_sha": git_sha(),
            "session": str(day),
            "prior_session": str(previous),
            "archive_sha256": fingerprints,
            "archive_fetched_at": acquired,
            "normalized_new_rows": normalization.rows_written,
            "ranked_symbols": len(roster),
            "exact_pairs": len(matched),
            **result.to_dict(),
        }
        db.add(
            AuditLog(
                ts=datetime.now(UTC),
                actor="grid_collector",
                action=ACTION,
                entity=entity,
                before_json={"source": cfg.grid.source},
                after_json=receipt,
            )
        )
    return receipt


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--universe", type=Path, required=True)
    parser.add_argument("--first-session", type=date.fromisoformat, required=True)
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()

    def run() -> dict[str, Any]:
        return collect(
            datetime.now(UTC), args.first_session, args.universe, preflight=args.preflight
        )

    print(json.dumps(retry_on_lock(run, label="grid-collector")), flush=True)


if __name__ == "__main__":
    main()
