"""Verify and append late Massive bars solely as inputs for the next exchange session."""

from __future__ import annotations

import argparse
import json
import runpy
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import make_url

from signalforge.config import get_settings
from signalforge.data.ingest import _bar_quality_flags
from signalforge.db.models import AuditLog, IngestionRun, Instrument, OHLCVDaily
from signalforge.db.session import session_scope
from signalforge.domain import FeedType
from signalforge.killswitch import ensure_not_engaged

MODE = "late_predecessor_data_only"


def prepare(args, source, now):
    """Validate the archive and compute the next eligible exchange session."""
    source["load_dotenv"](args.env_file, override=False)
    source["code_identity"](args.release.resolve())
    url = make_url(get_settings().database_url)
    if (
        url.get_backend_name() != "sqlite"
        or not url.database
        or Path(url.database).resolve() != args.source_db.resolve(strict=True)
    ):
        raise RuntimeError("Configured database does not match the repair database")
    builder = source["load_decoder"](args.adapter, args.adapter_sha256)
    raw = args.packet.read_bytes()
    packet = json.loads(raw)
    if packet["mode"] != MODE or packet["adapter_sha256"] != args.adapter_sha256:
        raise RuntimeError("Wrong decoder or data recovery mode")
    day = date.fromisoformat(packet["target"])
    east = source["EASTERN"]
    completed_window = datetime.combine(day, source["COLLECTION_DEADLINE"], east)
    sessions = source["sessions"](day, day + timedelta(days=10))
    if len(sessions) < 2 or sessions[0] != day:
        raise RuntimeError("Historical input date is outside the exchange calendar")
    upcoming = sessions[1]
    deadline = datetime.combine(upcoming, source["EXPECTED_PUBLICATION"], east)
    started = datetime.fromisoformat(packet["started_at"])
    finished = datetime.fromisoformat(packet["finished_at"])
    if not completed_window <= started <= finished <= now < deadline:
        raise RuntimeError("Late archive times are outside the predecessor recovery window")
    payloads = packet["payloads"]
    decoder = source["inline_adapter"](builder, payloads, day)
    bars = {symbol: source["expected_bar"](decoder, symbol, day) for symbol in payloads}
    return day, upcoming, bars, packet, sha256(raw).hexdigest()


def check_scope(db, args, source, day, bars, packet):
    ensure_not_engaged()
    plan, _, _ = source["verify_plan"](db, args.study_root, day)
    if plan != packet["plan"] or set(bars) != set(plan["symbols"]):
        raise RuntimeError("Archived inputs do not match current approved scope")
    # Preserve any already recorded research evidence for this date.
    if source["scan_evidence"](db, day, plan):
        raise RuntimeError("The historical session already has approved scan evidence")
    source["compare_existing"](db, bars, day)


def append_missing(db, source, day, upcoming, bars, packet, digest):
    """Insert only missing source bars and record the truthful collection time."""
    instruments = dict(
        db.execute(
            select(Instrument.symbol, Instrument.id).where(Instrument.symbol.in_(bars))
        ).all()
    )
    if set(instruments) != set(bars):
        raise RuntimeError("Canonical instruments are missing from the approved scope")
    already = set(
        db.scalars(
            select(OHLCVDaily.instrument_id).where(
                OHLCVDaily.instrument_id.in_(instruments.values()),
                OHLCVDaily.session_date == day,
                OHLCVDaily.source == source["SOURCE"],
            )
        )
    )
    written = 0
    now = datetime.now(UTC)
    for symbol, bar in bars.items():
        if instruments[symbol] in already:
            continue
        db.add(
            OHLCVDaily(
                instrument_id=instruments[symbol],
                session_date=day,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume,
                adj_close=bar.adj_close,
                split_factor=bar.split_factor,
                div_cash=bar.div_cash,
                is_adjusted=True,
                source=source["SOURCE"],
                latency_category=bar.provenance.latency_category,
                is_simulated=False,
                ingested_at=now,
                quality_flags=_bar_quality_flags(bar),
            )
        )
        written += 1
    db.flush()
    source["compare_existing"](db, bars, day, require_complete=True)
    if written == 0:
        return 0
    provenance = {
        "mode": MODE,
        "historical_session": day.isoformat(),
        "intended_next_session": upcoming.isoformat(),
        "packet_sha256": digest,
        "staged_at": packet["finished_at"],
        "adapter_sha256": packet["adapter_sha256"],
        "source_revision": packet["plan"]["source_revision"],
        "bars_written": written,
    }
    db.add(
        IngestionRun(
            provider=source["SOURCE"],
            feed_type=FeedType.BAR_DAILY,
            kind=MODE,
            adjusted=True,
            requested_start=day,
            requested_end=day,
            coverage_first=day,
            coverage_last=day,
            started_at=now,
            finished_at=datetime.now(UTC),
            symbols_requested=sorted(bars),
            symbols_ok=sorted(bars),
            symbols_failed={},
            bars_written=written,
            bars_skipped=len(already),
            status="ok",
            gaps_json={"late_predecessor_recovery": provenance},
            notes="Late licensed source bars for future input. No historical scan or receipt.",
        )
    )
    db.add(
        AuditLog(
            ts=datetime.now(UTC),
            actor="operator",
            action="paper_source.predecessor_recovered",
            entity=f"massive:{day}",
            before_json={},
            after_json=provenance,
        )
    )
    return written


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("helper", "env-file", "release", "source-db", "study-root", "packet", "adapter"):
        parser.add_argument(f"--{key}", required=True, type=Path)
    parser.add_argument("--adapter-sha256", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    source = runpy.run_path(str(args.helper))
    now = datetime.now(UTC)
    day, upcoming, bars, packet, digest = prepare(args, source, now)
    if args.apply:
        # The pinned worker's 17:30 ET cutoff must already consider the next
        # session current. This keeps the recovered date out of its current-day scan lane.
        earliest = datetime.combine(upcoming, time(17, 35), source["EASTERN"])
        deadline = datetime.combine(upcoming, source["EXPECTED_PUBLICATION"], source["EASTERN"])
        with session_scope(write=True) as db:
            check_scope(db, args, source, day, bars, packet)
            if not earliest <= datetime.now(UTC) < deadline:
                raise RuntimeError("Wait for the next session's predecessor-only apply window")
            written = append_missing(db, source, day, upcoming, bars, packet, digest)
            ensure_not_engaged()
            if datetime.now(UTC) >= deadline:
                raise RuntimeError("Predecessor apply window ended before commit")
        print(
            f"Verified {len(bars)} predecessor inputs for {upcoming}, appended {written} late bars"
        )
    else:
        with source["read_source"](args.source_db) as db:
            check_scope(db, args, source, day, bars, packet)
            missing = source["missing_source_count"](db, bars, day)
        print(f"Validated {len(bars)} predecessor payloads for {upcoming}, {missing} missing")


if __name__ == "__main__":
    main()
