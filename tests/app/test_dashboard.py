"""Dashboard integration: pages render, auth-gated, paper actions, kill switch."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from tests.app.conftest import _csrf
from tests.support import bind_matching_oos_scope


def test_briefing_post_releases_auth_session_before_narration(
    registered_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sqlite3
    from contextlib import closing

    from sqlalchemy.engine import make_url

    import signalforge.briefing as briefing_mod
    from signalforge.config import get_settings
    from signalforge.llm.client import LlmResult
    from signalforge.llm.guards import AI_FOOTER

    database = make_url(get_settings().database_url).database
    assert database is not None
    reply = f"Nothing qualified today. {AI_FOOTER}"

    def narrate(*_args: object) -> LlmResult:
        with closing(sqlite3.connect(database, timeout=0.2, isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")
            other.execute("COMMIT")
        return LlmResult(text=reply, model="fake", prompt_tokens=1, completion_tokens=1)

    monkeypatch.setattr(briefing_mod, "explain_briefing", narrate)
    response = registered_client.post(
        "/briefing/build",
        data={"csrf_token": _csrf(registered_client, "/briefing")},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert reply in registered_client.get("/briefing").text


@pytest.fixture
def seeded(registered_client: TestClient) -> TestClient:
    """Registered client + a scan with NO-TRADE candidates and one PASSED candidate."""
    from signalforge.data.adapters.fixture import FixtureMarketDataAdapter
    from signalforge.data.ingest import ingest_universe
    from signalforge.db.models import (
        BacktestMetric,
        BacktestRun,
        Candidate,
        PaperAccount,
    )
    from signalforge.db.session import session_scope
    from signalforge.domain import Direction, Horizon, QualityGate
    from signalforge.research.candidates import persist_scan
    from signalforge.research.persistence import upsert_strategy_version
    from signalforge.research.scan import run_scan
    from signalforge.research.strategies import default_strategies

    syms = ["SPY", "AAPL", "MSFT", "NVDA"]
    with session_scope() as s:
        s.add(PaperAccount(name="default", initial_cash=10_000, cash=10_000))
        ingest_universe(s, FixtureMarketDataAdapter(), syms, date(2021, 1, 1), date(2024, 6, 30))
        for strat in default_strategies():
            ver = upsert_strategy_version(s, strat.spec())
            run = BacktestRun(
                strategy_version_id=ver.id,
                params_json={},
                date_start=date(2022, 1, 1),
                date_end=date(2024, 6, 30),
                config_hash="t",
            )
            s.add(run)
            s.flush()
            bind_matching_oos_scope(s, run, strat.spec(), symbols=syms)
            s.add(
                BacktestMetric(
                    run_id=run.id,
                    segment="all",
                    phase="out_of_sample",
                    metrics_json={"expectancy_r": -0.9, "n_trades": 150},
                    ci_json={"expectancy_r": {"low": -1.0, "high": -0.7}},
                )
            )
        result = run_scan(s, Horizon.SHORT_SWING, as_of=date(2024, 6, 30), symbols=syms)
        scan_run = persist_scan(s, result)

        # a hand-built PASSED candidate so the accept path can be exercised
        from signalforge.db.models import Instrument

        ver = upsert_strategy_version(s, default_strategies()[0].spec())
        aapl = s.scalar(select(Instrument).where(Instrument.symbol == "AAPL"))
        s.add(
            Candidate(
                scan_run_id=scan_run.id,
                instrument_id=aapl.id,
                strategy_version_id=ver.id,
                horizon=Horizon.SHORT_SWING,
                direction=Direction.LONG,
                entry_zone_low=99.0,
                entry_zone_high=101.0,
                invalidation_level=95.0,
                target_level=112.0,
                target_logic="x",
                time_stop_days=10,
                reward_risk_estimate=2.4,
                risk_dollars=50.0,
                risk_pct_of_account=0.5,
                liquidity_json={"last_price": 100.0},
                slippage_assumption_json={},
                event_risk_json={"upcoming_earnings": []},
                portfolio_context_json={},
                data_freshness_json={"fresh": True},
                ranking_json={"score": 0.4},
                reasons_qualify=["hand-built for the accept test"],
                reasons_fail=["synthetic"],
                quality_gate_status=QualityGate.PASSED,
                failed_gates=[],
                rank_in_horizon=1,
            )
        )
    return registered_client


def _first_candidate_id(client: TestClient) -> int:
    from signalforge.db.models import Candidate
    from signalforge.db.session import session_scope

    with session_scope() as s:
        return s.scalars(select(Candidate).order_by(Candidate.id).limit(1)).one().id


PAGES = [
    "/",
    "/scanner",
    "/portfolio",
    "/strategies",
    "/strategies/promotion",
    "/paper-probation",
    "/journal",
    "/options",
    "/news",
    "/ops",
    "/universe",
    "/grid",
    "/agents",
    "/settings",
]


def test_strategy_lab_discloses_evidence_scope_and_unknown_legacy_inputs(seeded):
    response = seeded.get("/strategies")
    assert response.status_code == 200
    assert "current equity strategies" in response.text
    assert "Negative OOS point estimate" in response.text
    assert "input type: unknown" in response.text
    assert "real-data status is unverified" in response.text
    assert "No recorded OOS backtest" not in response.text  # seeded for every current version
    assert "Research signal only — no order was placed." in response.text


@pytest.mark.parametrize("path", PAGES)
def test_pages_render_for_a_signed_in_user(seeded: TestClient, path: str) -> None:
    r = seeded.get(path)
    assert r.status_code == 200, path
    assert "not financial advice" in r.text.lower()


def test_pages_redirect_when_signed_out(client: TestClient) -> None:
    client.post(
        "/register",
        data={
            "username": "u",
            "password": "correct horse battery",  # pragma: allowlist secret
            "csrf_token": _csrf(client, "/register"),
        },
    )
    client.post("/logout", data={"csrf_token": _csrf(client, "/login")})
    r = client.get("/scanner", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")


def test_scanner_reports_no_trade_accounting(seeded: TestClient) -> None:
    r = seeded.get("/scanner?horizon=SHORT_SWING")
    assert r.status_code == 200
    assert "NO TRADE" in r.text  # the "universe scanned / excluded / NO TRADE" line
    assert "universe scanned" in r.text


def test_overview_lists_the_qualified_candidate(seeded: TestClient) -> None:
    r = seeded.get("/")
    assert "Today&#39;s qualified candidates" in r.text or "qualified candidate" in r.text
    assert "evidence" in r.text


def test_candidate_detail_shows_evidence_and_research_only_line(seeded: TestClient) -> None:
    cid = _first_candidate_id(seeded)
    r = seeded.get(f"/candidates/{cid}")
    assert r.status_code == 200
    assert "Research signal only — no order was placed." in r.text
    assert "Why it could fail" in r.text
    assert "Paper action" in r.text


def test_missing_candidate_is_404(seeded: TestClient) -> None:
    assert seeded.get("/candidates/999999").status_code == 404


def test_paper_accept_from_the_evidence_page(seeded: TestClient) -> None:
    from datetime import UTC, datetime, timedelta

    from signalforge.data.calendar import rth_bounds_utc, sessions
    from signalforge.db.models import Candidate, OHLCVDaily, PaperTrade, ScanRun
    from signalforge.db.session import session_scope
    from signalforge.domain import LatencyCategory, QualityGate

    with session_scope() as s:
        cid = (
            s.scalars(
                select(Candidate)
                .where(Candidate.quality_gate_status == QualityGate.PASSED)
                .limit(1)
            )
            .one()
            .id
        )
        # A live manual acceptance needs current source-qualified completed data.
        now = datetime.now(UTC)
        cand = s.get(Candidate, cid)
        run = s.get(ScanRun, cand.scan_run_id)
        run.started_at = run.finished_at = cand.created_at = now
        run.source = "fixture_accept"
        market_date = [
            d
            for d in sessions(now.date() - timedelta(days=14), now.date())
            if rth_bounds_utc(d)[1] <= now
        ][-1]
        s.add(
            OHLCVDaily(
                instrument_id=cand.instrument_id,
                session_date=market_date,
                open=100,
                high=101,
                low=99,
                close=100,
                adj_close=100,
                volume=1000000,
                source=run.source,
                ingested_at=now,
                latency_category=LatencyCategory.HISTORICAL,
                is_simulated=True,
                is_adjusted=True,
                quality_flags=[],
            )
        )
    r = seeded.post(
        f"/candidates/{cid}/accept",
        data={"csrf_token": _csrf(seeded, f"/candidates/{cid}")},
        follow_redirects=False,
    )
    assert r.status_code == 303
    with session_scope() as s:
        assert s.scalars(select(PaperTrade)).all()


@pytest.mark.safety
def test_kill_switch_blocks_state_changing_routes(seeded: TestClient) -> None:
    from signalforge.db.models import Candidate
    from signalforge.db.session import session_scope
    from signalforge.domain import QualityGate

    seeded.post(
        "/killswitch",
        data={"action": "engage", "reason": "test halt", "csrf_token": _csrf(seeded, "/")},
        follow_redirects=False,
    )
    with session_scope() as s:
        cid = (
            s.scalars(
                select(Candidate)
                .where(Candidate.quality_gate_status == QualityGate.PASSED)
                .limit(1)
            )
            .one()
            .id
        )
    r = seeded.post(f"/candidates/{cid}/accept", data={"csrf_token": _csrf(seeded, "/settings")})
    assert r.status_code == 423

    seeded.post(
        "/killswitch",
        data={"action": "release", "reason": "resume", "csrf_token": _csrf(seeded, "/")},
        follow_redirects=False,
    )
    assert seeded.get("/readyz").json()["kill_switch_active"] is False


def test_settings_override_is_persisted(seeded: TestClient) -> None:
    r = seeded.post(
        "/settings",
        data={
            "per_trade_risk_pct": "0.75",
            "watchlist": "AAPL, MSFT",
            "csrf_token": _csrf(seeded, "/settings"),
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    from signalforge.db.session import session_scope
    from signalforge.settings_store import effective_research_config

    with session_scope() as s:
        cfg = effective_research_config(s)
    assert cfg.risk.per_trade_risk_pct == 0.75
    assert cfg.watchlist == ("AAPL", "MSFT")


def test_settings_save_preserves_overrides_the_form_does_not_own(seeded: TestClient) -> None:
    """agents/universe_pipeline/execution/options overrides are set by audited CLI
    ceremonies; a Save on /settings must not silently reset them (found 2026-09-12)."""
    from signalforge.db.session import session_scope
    from signalforge.settings_store import (
        RESEARCH_OVERRIDES_KEY,
        effective_research_config,
        get_setting,
        set_setting,
    )

    with session_scope(write=True) as s:
        set_setting(
            s,
            RESEARCH_OVERRIDES_KEY,
            {
                "agents": {"enabled": True},
                "universe_pipeline": {"enabled": True},
                "execution": {"enabled": True},
                "watchlist": ["NVDA"],
                "risk": {"per_trade_risk_pct": 0.9},
            },
        )
    r = seeded.post(
        "/settings",
        data={"per_trade_risk_pct": "0.75", "csrf_token": _csrf(seeded, "/settings")},
        follow_redirects=False,
    )
    assert r.status_code == 303
    with session_scope() as s:
        stored = get_setting(s, RESEARCH_OVERRIDES_KEY)
        cfg = effective_research_config(s)
    assert stored["agents"] == {"enabled": True}
    assert stored["universe_pipeline"] == {"enabled": True}
    assert stored["execution"] == {"enabled": True}
    assert "watchlist" not in stored  # the form owns it and the field was left empty
    assert cfg.risk.per_trade_risk_pct == 0.75
    assert cfg.agents.enabled is True


def test_post_without_csrf_is_forbidden(seeded: TestClient) -> None:
    assert seeded.post("/killswitch", data={"action": "engage"}).status_code == 403


def test_ops_page_shows_not_ready_with_exact_reason_when_scan_gate_blocks(
    seeded: TestClient,
) -> None:
    """A PAPER_APPROVED strategy exists but there is no fresh daily-bar
    ingest -> the page must say NOT READY and print the gate's reason."""
    from signalforge.db.models import Strategy
    from signalforge.db.session import session_scope
    from signalforge.domain import Horizon, StrategyStatus

    with session_scope() as s:
        strat = s.scalar(select(Strategy).where(Strategy.horizon == Horizon.SHORT_SWING))
        assert strat is not None
        strat.status = StrategyStatus.PAPER_APPROVED
    r = seeded.get("/ops")
    assert r.status_code == 200
    assert "NOT READY" in r.text
    assert "Approved-scope scan is blocked:" in r.text
    assert "Last successful daily-bar ingest:" in r.text


def test_settings_persist_per_alert_type_switches(seeded: TestClient) -> None:
    from signalforge.alerts.dispatch import alert_type_states
    from signalforge.db.session import session_scope

    with session_scope() as s:
        assert not any(alert_type_states(s).values())
    seeded.post(
        "/settings",
        data={"csrf_token": _csrf(seeded, "/settings"), "alert_candidate": "true"},
    )
    with session_scope() as s:
        states = alert_type_states(s)
    assert states["candidate"] is True
    assert states["system_health"] is False and states["daily_briefing"] is False
    r = seeded.get("/settings")
    assert "approved paper-probation candidate" in r.text


def test_strategies_page_shows_insufficient_data_health_rows_as_a_note(
    seeded: TestClient,
) -> None:
    """An ``insufficient_data`` strategy_health row carries placeholder 0.0
    numbers (NOT NULL columns); the page shows its note, never "+0.000R / z +0.00"."""
    from signalforge.db.session import session_scope
    from signalforge.research.health_monitor import evaluate_strategy_health

    with session_scope(write=True) as s:
        evaluate_strategy_health(s)

    r = seeded.get("/strategies")
    assert r.status_code == 200
    assert "closed mechanically accepted paper trade(s) &lt; 20 required" in r.text
    assert "z +0.00" not in r.text


def test_paper_probation_shows_each_versions_own_health_and_no_placeholder_z(
    registered_client: TestClient,
) -> None:
    """Paper Probation renders one row per approved version, so it reads health
    per VERSION: a sibling version's newer row must not stand in for it. An
    ``insufficient`` row's 0.0 z is a placeholder, shown as a dash."""
    from datetime import timedelta

    from signalforge.db.models import Strategy, StrategyHealth
    from signalforge.db.session import session_scope
    from signalforge.db.types import utcnow
    from signalforge.domain import StrategyStatus
    from signalforge.research.health_monitor import evaluate_strategy_health
    from signalforge.research.persistence import upsert_strategy_version
    from signalforge.research.strategies import default_strategies

    spec = default_strategies()[0].spec()
    with session_scope(write=True) as s:
        ver = upsert_strategy_version(s, spec)
        strat = s.get(Strategy, ver.strategy_id)
        assert strat is not None
        strat.status = ver.status = StrategyStatus.PAPER_APPROVED
        sibling = upsert_strategy_version(s, replace(spec, version="9.9.9"))
        s.flush()
        evaluate_strategy_health(s)  # 0 trades -> an `insufficient` row per version
        s.add(
            StrategyHealth(
                strategy_version_id=sibling.id,
                window_label="last_40_paper_trades",
                paper_expectancy=-0.5,
                backtest_expectancy=0.3,
                z_score=-7.25,
                action="none",
                note="sibling-only assessment",
                evaluated_at=utcnow() + timedelta(minutes=5),
            )
        )

    r = registered_client.get("/paper-probation")
    assert r.status_code == 200
    assert "sibling-only assessment" not in r.text
    assert "-7.25" not in r.text
    assert "closed mechanically accepted paper trade(s) &lt; 20 required" in r.text
    assert '<dd class="font-mono">—</dd>' in r.text
    assert '<dd class="font-mono">0.0</dd>' not in r.text


def test_agent_news_source_evidence_displays_cutoff_and_local_record(registered_client):
    from datetime import UTC, datetime, timedelta

    from signalforge.agents.news_research import NewsResearchAgent
    from signalforge.db.models import NewsItem
    from signalforge.db.session import session_scope

    cutoff = datetime(2024, 7, 3, 17, tzinfo=UTC)
    earlier = cutoff - timedelta(minutes=15)
    with session_scope() as session:
        session.add(
            NewsItem(
                headline="Evidence headline",
                dedupe_key="evidence-headline",
                source="Benzinga",
                provider="massive_benzinga_news",
                published_at=earlier,
                retrieved_at=earlier,
                created_at=cutoff,
                url="https://example.com/evidence",
            )
        )
        NewsResearchAgent().run(session, as_of=cutoff)

    response = registered_client.get("/agents")
    assert response.status_code == 200
    assert "Source evidence (1)" in response.text
    assert "Evidence cutoff" in response.text and cutoff.isoformat() in response.text
    assert "Local record" in response.text and "massive_benzinga_news" in response.text
    assert "Retrieved" in response.text and earlier.isoformat() in response.text
    assert 'href="https://example.com/evidence"' in response.text
