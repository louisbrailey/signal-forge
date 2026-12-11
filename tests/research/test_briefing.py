"""Daily briefing: deterministic assembly + storage; LLM narrative is optional."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from signalforge.briefing import build_and_store_briefing, latest_briefing
from signalforge.data.adapters.fixture import FixtureMarketDataAdapter
from signalforge.data.ingest import ingest_universe
from signalforge.db.models import (
    BacktestMetric,
    BacktestRun,
    Candidate,
    DataSnapshot,
    Instrument,
    LlmCall,
    PaperAccount,
    RawPayloadCache,
    ScanRun,
)
from signalforge.domain import Direction, Horizon, QualityGate
from signalforge.research.briefing import build_briefing_facts, render_briefing_text
from signalforge.research.candidates import persist_scan
from signalforge.research.persistence import upsert_strategy_version
from signalforge.research.scan import run_scan
from signalforge.research.strategies import default_strategies
from tests.support import bind_matching_oos_scope

SYMS = ["SPY", "AAPL", "MSFT", "NVDA"]


def _seed(session: Session) -> None:
    session.add(PaperAccount(name="default", initial_cash=10_000, cash=10_000))
    ingest_universe(session, FixtureMarketDataAdapter(), SYMS, date(2021, 1, 1), date(2024, 6, 30))
    session.flush()
    for strat in default_strategies():
        ver = upsert_strategy_version(session, strat.spec())
        run = BacktestRun(
            strategy_version_id=ver.id,
            params_json={},
            date_start=date(2022, 1, 1),
            date_end=date(2024, 6, 30),
            config_hash="t",
        )
        session.add(run)
        session.flush()
        bind_matching_oos_scope(session, run, strat.spec(), symbols=SYMS)
        session.add(
            BacktestMetric(
                run_id=run.id,
                segment="all",
                phase="out_of_sample",
                metrics_json={"expectancy_r": -0.9, "n_trades": 150},
                ci_json={"expectancy_r": {"low": -1.0, "high": -0.7}},
            )
        )
    result = run_scan(session, Horizon.SHORT_SWING, as_of=date(2024, 6, 30), symbols=SYMS)
    persist_scan(session, result)
    session.flush()


def test_facts_and_text_are_complete_without_an_llm(session: Session) -> None:
    _seed(session)
    facts = build_briefing_facts(session, as_of=date(2024, 6, 30))
    assert facts["feeds"], "feed status present"
    assert facts["no_trade_total"] > 0
    assert any("NO TRADE" in w for w in facts["warnings"])

    text = render_briefing_text(facts)
    assert "daily briefing" in text.lower()
    assert "Research signal only — no order was placed." in text
    assert "Today's qualified candidates" in text
    assert "NONE." in text  # no qualified candidates on fixture data


def test_build_and_store_then_read_back(session: Session) -> None:
    _seed(session)
    payload = build_and_store_briefing(session, as_of=date(2024, 6, 30))
    assert payload["narrative"] is None  # no LLM configured
    stored = latest_briefing(session)
    assert stored is not None and stored["as_of"] == "2024-06-30"
    assert session.scalars(select(LlmCall)).first() is None


def test_briefing_flags_stale_feed(session: Session) -> None:
    _seed(session)
    from signalforge.db.models import DataFeedStatus
    from signalforge.db.types import utcnow

    for row in session.scalars(select(DataFeedStatus)):
        row.last_success_at = utcnow() - timedelta(days=30)
    session.flush()
    facts = build_briefing_facts(session, as_of=date(2024, 6, 30))
    assert facts["any_feed_stale"] is True
    assert facts["live_alerts_enabled"] is False


def _group(
    session: Session,
    key: str,
    symbols: list[str],
    *,
    excluded: int = 0,
    horizon: Horizon = Horizon.MEDIUM_SWING,
) -> ScanRun:
    snapshot = DataSnapshot(key=key, symbols_json=symbols)
    session.add(snapshot)
    session.flush()
    started = datetime(2024, 7, 2, 1, tzinfo=UTC)
    run = ScanRun(
        horizon=horizon,
        started_at=started,
        finished_at=started + timedelta(seconds=10),
        config_hash="fixture",
        dataset_snapshot_id=snapshot.id,
        universe_json=symbols,
        universe_size=len(symbols),
        scanned_count=len(symbols) - excluded,
        no_trade_count=len(symbols) - excluded,
        excluded_count=excluded,
        exclusions_json=(
            {"liquidity": {"count": excluded, "symbols": symbols[:excluded]}} if excluded else {}
        ),
    )
    session.add(run)
    session.flush()
    return run


def test_approved_briefing_keeps_both_scopes_and_only_their_candidates(session: Session) -> None:
    small = _group(session, "small", ["SPY"])
    large = _group(session, "large", SYMS, excluded=1)
    other = _group(session, "other", SYMS[:3], horizon=Horizon.SHORT_SWING, excluded=2)
    other.started_at -= timedelta(days=1)
    other.finished_at = other.started_at + timedelta(seconds=10)
    for run, symbol in ((small, "SPY"), (other, "MSFT")):
        inst = Instrument(symbol=symbol)
        session.add(inst)
        spec = next(s.spec() for s in default_strategies() if s.spec().horizon == run.horizon)
        ver = upsert_strategy_version(session, spec)
        session.flush()
        run.candidate_count = 1
        run.no_trade_count -= 1
        session.add(
            Candidate(
                scan_run_id=run.id,
                instrument_id=inst.id,
                strategy_version_id=ver.id,
                horizon=run.horizon,
                direction=Direction.LONG,
                entry_zone_low=99,
                entry_zone_high=101,
                invalidation_level=95,
                time_stop_days=10,
                reward_risk_estimate=2,
                risk_dollars=50,
                risk_pct_of_account=0.5,
                quality_gate_status=QualityGate.PASSED,
            )
        )
    session.flush()

    facts = build_briefing_facts(session, approved_runs=[large, small])
    assert [h["scan_run_id"] for h in facts["horizons"]] == [large.id, small.id]
    assert [c["symbol"] for c in facts["qualified_candidates"]] == ["SPY"]
    assert facts["qualified_candidates"][0]["scan_run_id"] == small.id
    assert facts["no_trade_total"] == 3
    assert facts["no_trade_reasons"] == {"liquidity": 1}
    text = render_briefing_text(facts)
    for group in (small, large):
        assert f"scan #{group.id} · snapshot #{group.dataset_snapshot_id}" in text
    assert "SHORT_SWING" not in text
    assert "scanned 3 of 4, excluded 1" in text and "liquidity 1" in text


def test_approved_briefing_distinguishes_zero_candidates_from_no_coverage(session: Session) -> None:
    with pytest.raises(ValueError, match="approved_runs"):
        build_briefing_facts(session, approved_runs=[])
    covered = _group(session, "covered", SYMS, excluded=1)
    excluded = _group(session, "excluded", ["SPY"], excluded=1)
    text = render_briefing_text(build_briefing_facts(session, approved_runs=[covered]))
    assert "NO TRADE for the symbols evaluated" in text
    assert "across all horizons" not in text and "coverage was partial" in text
    text = render_briefing_text(build_briefing_facts(session, approved_runs=[excluded]))
    assert "No symbols were evaluated" in text and "NONE." not in text
    assert "a normal, frequent result" not in text


def test_approved_context_uses_generation_time_after_utc_midnight(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    on = date(2024, 7, 1)
    now = datetime(2024, 7, 2, 2, tzinfo=UTC)
    monkeypatch.setattr("signalforge.research.briefing.utcnow", lambda: now)
    run = _group(session, "current", SYMS)
    for minutes, close in ((-10, 100), (10, 101)):
        bar = {"t": (now - timedelta(hours=6)).timestamp() * 1000, "o": 100, "h": 102, "l": 99}
        session.add(
            RawPayloadCache(
                provider="massive_context",
                endpoint="/v2/aggs/ticker/I:SPX/range/1/day/fixture",
                request_hash=str(minutes),
                received_at=now + timedelta(minutes=minutes),
                payload=json.dumps({"results": [{**bar, "c": close}]}),
            )
        )
    session.flush()
    current = build_briefing_facts(session, as_of=on, approved_runs=[run])
    legacy = build_briefing_facts(session, as_of=on)
    assert current["generated_at"] == now.isoformat()
    assert current["market"]["as_of"] == on.isoformat()
    assert [r["close"] for r in current["cross_asset_context"] if r["symbol"] == "I:SPX"] == [100]
    assert all(r["close"] is None for r in legacy["cross_asset_context"])
    assert all("scan_run_id" not in h for h in legacy["horizons"])
