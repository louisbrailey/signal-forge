"""A late input append preserves past rows and never creates research activity."""

from datetime import UTC, date, datetime

from scripts.massive_paper_recovery import SOURCE, compare_existing
from scripts.massive_predecessor_repair import MODE, append_missing
from sqlalchemy import select

from signalforge.data.adapters.base import DailyBar, Provenance
from signalforge.db.models import (
    AuditLog,
    IngestionRun,
    Instrument,
    JobRun,
    OHLCVDaily,
    PaperTrade,
    ScanRun,
)
from signalforge.domain import LatencyCategory


def test_late_predecessor_append_is_idempotent(session):
    day = date(2026, 12, 15)
    upcoming = date(2026, 12, 16)
    now = datetime.now(UTC)
    spy = Instrument(symbol="SPY")
    qqq = Instrument(symbol="QQQ")
    session.add_all([spy, qqq])
    session.flush()
    session.add(
        OHLCVDaily(
            instrument_id=spy.id,
            session_date=day,
            open=100,
            high=102,
            low=99,
            close=101,
            volume=150,
            adj_close=101,
            is_adjusted=True,
            source=SOURCE,
            latency_category=LatencyCategory.END_OF_DAY,
            is_simulated=False,
            ingested_at=now,
        )
    )
    session.flush()
    source = {"SOURCE": SOURCE, "compare_existing": compare_existing}
    bars = {
        symbol: DailyBar(
            symbol,
            day,
            100,
            102,
            99,
            101,
            150,
            Provenance(SOURCE, LatencyCategory.END_OF_DAY, now),
            adj_close=101,
        )
        for symbol in ("SPY", "QQQ")
    }
    packet = {
        "finished_at": now.isoformat(),
        "adapter_sha256": "test-adapter",
        "plan": {"source_revision": "test-pin"},
    }
    assert append_missing(session, source, day, upcoming, bars, packet, "receipt-digest") == 1
    assert append_missing(session, source, day, upcoming, bars, packet, "receipt-digest") == 0
    session.flush()
    kept = session.scalars(select(OHLCVDaily).where(OHLCVDaily.instrument_id == spy.id)).one()
    assert kept.ingested_at == now
    audit = session.scalars(select(AuditLog)).one()
    assert audit.action == "paper_source.predecessor_recovered"
    assert audit.after_json["packet_sha256"] == "receipt-digest"
    ingestion = session.scalars(select(IngestionRun)).one()
    assert (ingestion.kind, ingestion.bars_written, ingestion.bars_skipped) == (MODE, 1, 1)
    for model in (ScanRun, PaperTrade, JobRun):
        assert session.scalars(select(model)).first() is None
