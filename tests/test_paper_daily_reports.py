"""Offline checks for the reporting timer. No provider or broker access."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from scripts import paper_daily_reports as reports
from sqlalchemy import select
from sqlalchemy.orm import Session

from signalforge.briefing import latest_briefing
from signalforge.db.models import AuditLog, DataSnapshot, Instrument, JobRun, OHLCVDaily, ScanRun
from signalforge.db.session import session_scope
from signalforge.domain import Horizon, LatencyCategory
from signalforge.killswitch import KillSwitchEngaged, get_kill_switch
from signalforge.research.approved_scope_scan import ApprovedScanGroup
from signalforge.settings_store import effective_research_config

DAY = date(2026, 12, 10)
START = datetime(2026, 12, 11, 1, 45, tzinfo=UTC)
pytestmark = pytest.mark.safety


def test_evening_uses_exchange_session_despite_utc_rollover() -> None:
    assert reports.report_day(START) is None
    assert reports.report_day(START + timedelta(hours=2)) == DAY
    assert reports.report_day(START + timedelta(hours=6)) is None
    assert reports.report_day(datetime(2026, 12, 13, 4, tzinfo=UTC)) is None
    assert reports.report_day(datetime(2026, 12, 26, 4, tzinfo=UTC)) is None


@pytest.fixture
def approved(session: Session, monkeypatch: pytest.MonkeyPatch) -> Session:
    stamp = effective_research_config(session).config_hash
    instrument = Instrument(symbol="SPY")
    snapshot = DataSnapshot(key="tiny", symbols_json=["SPY"])
    session.add_all([instrument, snapshot])
    session.flush()
    group = ApprovedScanGroup(
        Horizon.SHORT_SWING, snapshot.id, snapshot.key, "massive", ("SPY",), (2,)
    )
    monkeypatch.setattr(reports, "approved_scan_groups", lambda _db: ([group], []))
    monkeypatch.setattr(reports, "report_day", lambda _now: DAY)
    job = JobRun(
        name="approved_scope_scan",
        status="ok",
        started_at=START,
        finished_at=START + timedelta(seconds=15),
    )
    scan = ScanRun(
        horizon=group.horizon,
        started_at=START + timedelta(seconds=1),
        finished_at=START + timedelta(seconds=10),
        config_hash=stamp,
        universe_size=1,
        scanned_count=1,
        no_trade_count=1,
        dataset_snapshot_id=snapshot.id,
        universe_json=["SPY"],
        source="massive",
    )
    session.add_all([job, scan])
    session.flush()
    session.add(
        AuditLog(
            ts=START + timedelta(seconds=12),
            action="approved_scope_scan.completed",
            entity="approved_scope_scan",
            before_json={},
            after_json={
                "readiness_enforced": True,
                "blocked_universes": [],
                "skipped_versions": [],
                "live_config_hash": stamp,
                "runs": [
                    {
                        "horizon": group.horizon.value,
                        "dataset_snapshot_id": snapshot.id,
                        "scan_run_id": scan.id,
                        "strategy_version_ids": [2],
                        "source": "massive",
                        "n_symbols": 1,
                        "scanned": 1,
                        "candidates": 0,
                        "no_trade": 1,
                    }
                ],
            },
        )
    )
    session.add(
        OHLCVDaily(
            instrument_id=instrument.id,
            session_date=DAY,
            open=10,
            high=11,
            low=9,
            close=10,
            volume=1000,
            source="massive",
            is_adjusted=True,
            latency_category=LatencyCategory.END_OF_DAY,
            ingested_at=START - timedelta(seconds=1),
        )
    )
    session.commit()
    return session


def test_current_report_is_idempotent_and_preserves_scan_rows(
    approved: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    monkeypatch.setattr(reports, "job_market_context", lambda: calls.append("context"))
    reports.run(DAY, apply=False)
    assert calls == []
    reports.run(DAY, apply=True)
    reports.run(DAY, apply=True)
    assert calls == ["context"]
    with session_scope() as db:
        payload = latest_briefing(db)
        assert payload and payload["as_of"] == DAY.isoformat()
        assert payload["facts"]["no_trade_total"] == 1
        assert "Live alerts: enabled" not in payload["text"]
        assert payload["facts"]["approved_scan_evidence"]["scan_ids"] == [1]
        assert list(db.scalars(select(ScanRun.id))) == [1]
        assert list(db.scalars(select(JobRun.name).order_by(JobRun.id))) == [
            "approved_scope_scan",
            "market_context",
            "daily_briefing",
        ]


def test_refuse_partial_or_obsolete_evidence(approved: Session) -> None:
    db = approved
    with pytest.raises(RuntimeError, match="No completed"):
        reports.evidence(db, DAY - timedelta(days=1))
    scan = db.scalars(select(ScanRun)).one()
    scan.scanned_count = 0
    db.flush()
    with pytest.raises(RuntimeError, match="saved run"):
        reports.evidence(db, DAY)
    db.rollback()
    bar = db.scalars(select(OHLCVDaily)).one()
    bar.ingested_at = START + timedelta(seconds=20)
    db.flush()
    with pytest.raises(RuntimeError, match="exact-session inputs"):
        reports.evidence(db, DAY)
    db.rollback()
    audit = db.scalars(select(AuditLog)).one()
    audit.after_json = {**audit.after_json, "blocked_universes": ["tiny"]}
    db.flush()
    with pytest.raises(RuntimeError, match="partial"):
        reports.evidence(db, DAY)


def test_active_writer_or_kill_switch_prevents_any_refresh(
    approved: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(reports, "job_market_context", lambda: pytest.fail("unexpected refresh"))
    approved.add(JobRun(name="daily_briefing", status="running", started_at=START))
    approved.commit()
    with pytest.raises(RuntimeError, match="already running"):
        reports.run(DAY, apply=True)
    get_kill_switch().engage("test")
    with pytest.raises(KillSwitchEngaged):
        reports.run(DAY, apply=True)
    assert latest_briefing(approved) is None


def test_execution_enabled_refuses_even_a_plan(
    approved: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace

    cfg = SimpleNamespace(execution=SimpleNamespace(enabled=True))
    monkeypatch.setattr(reports, "effective_research_config", lambda _db: cfg)
    with pytest.raises(RuntimeError, match="paper-only"):
        reports.plan(DAY)


def test_missing_candidate_is_not_reported_as_no_trade(
    approved: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    scan = approved.scalars(select(ScanRun)).one()
    audit = approved.scalars(select(AuditLog)).one()
    scan.candidate_count = 1
    scan.no_trade_count = 0
    amended = {**audit.after_json["runs"][0], "candidates": 1, "no_trade": 0}
    audit.after_json = {**audit.after_json, "runs": [amended]}
    approved.commit()
    monkeypatch.setattr(reports, "job_market_context", lambda: None)
    with pytest.raises(RuntimeError, match="candidate rows"):
        reports.run(DAY, apply=True)
    assert latest_briefing(approved) is None
