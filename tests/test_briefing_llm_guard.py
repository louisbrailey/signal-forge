"""The AI narrative pass must be grounded in the frozen facts (S3 / §11)."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import select
from sqlalchemy.engine import make_url

from signalforge.llm.client import LlmResult
from signalforge.llm.explain import explain_briefing
from signalforge.llm.guards import AI_FOOTER

pytestmark = pytest.mark.safety

FACTS = {"no_trade_total": 20, "paper_account": {"equity_estimate": 10000.0}, "warnings": []}
TEXT = "deterministic briefing text"


class _FakeClient:
    model = "fake-model"

    def __init__(self, reply: str) -> None:
        self._reply = reply

    def complete(self, *, system: str, prompt: str, max_tokens: int = 900) -> LlmResult:
        return LlmResult(text=self._reply, model=self.model, prompt_tokens=10, completion_tokens=5)


def test_grounded_narrative_is_accepted() -> None:
    reply = f"20 setups were evaluated and rejected. Paper equity is 10000.0. {AI_FOOTER}"
    res = explain_briefing(FACTS, TEXT, client=_FakeClient(reply))
    assert res is not None and AI_FOOTER in res.text


def test_fabricated_number_is_rejected() -> None:
    reply = f"The model shows a 73% win rate this week. {AI_FOOTER}"
    assert explain_briefing(FACTS, TEXT, client=_FakeClient(reply)) is None


def test_missing_footer_is_rejected() -> None:
    reply = "20 setups were evaluated and rejected."
    assert explain_briefing(FACTS, TEXT, client=_FakeClient(reply)) is None


def test_no_client_means_no_narrative() -> None:
    assert explain_briefing(FACTS, TEXT, client=None) is None


def test_build_and_store_records_an_llm_call_when_narrative_succeeds(
    session, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import date

    from sqlalchemy import select

    import signalforge.briefing as briefing_mod
    from signalforge.db.models import LlmCall, PaperAccount

    session.add(PaperAccount(name="default", initial_cash=10_000, cash=10_000))
    session.flush()

    reply = f"Nothing qualified today. {AI_FOOTER}"
    monkeypatch.setattr(
        briefing_mod,
        "explain_briefing",
        lambda *a, **k: _FakeClient(reply).complete(system="", prompt=""),
    )
    payload = briefing_mod.build_and_store_briefing(session, as_of=date(2024, 1, 2))
    assert payload["narrative"] == reply
    assert session.scalars(select(LlmCall)).first() is not None


def test_scheduler_briefing_allows_another_sqlite_writer_during_narration(
    db_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    import signalforge.briefing as briefing_mod
    from signalforge.db.models import JobRun, LlmCall
    from signalforge.db.session import session_scope
    from signalforge.scheduler import job_daily_briefing

    database = make_url(db_url).database
    assert database is not None
    reply = f"Nothing qualified today. {AI_FOOTER}"

    def narrate(*_args: object) -> LlmResult:
        with closing(sqlite3.connect(database, timeout=0.2, isolation_level=None)) as other:
            other.execute("BEGIN IMMEDIATE")
            other.execute(
                "INSERT INTO job_run (name, started_at, status, detail) VALUES (?, ?, ?, ?)",
                ("competing_writer", "2026-11-29 00:00:00", "ok", ""),
            )
            other.execute("COMMIT")
        return _FakeClient(reply).complete(system="", prompt="")

    monkeypatch.setattr(briefing_mod, "explain_briefing", narrate)
    job_daily_briefing()

    with session_scope() as db:
        payload = briefing_mod.latest_briefing(db)
        assert payload is not None and payload["narrative"] == reply
        assert db.scalar(select(JobRun).where(JobRun.name == "competing_writer")) is not None
        assert db.scalar(select(LlmCall)) is not None


def test_publication_rechecks_kill_switch_on_retry_without_repeating_narration(
    db_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.exc import OperationalError

    import signalforge.briefing as briefing_mod
    from signalforge.db.models import LlmCall
    from signalforge.db.session import session_scope
    from signalforge.killswitch import KillSwitchEngaged, ensure_not_engaged, get_kill_switch

    with session_scope() as reader:
        facts = briefing_mod.build_briefing_facts(reader)
    events: list[str] = []

    def narrate(*_args: object) -> LlmResult:
        events.append("narrate")
        return _FakeClient(f"Nothing qualified today. {AI_FOOTER}").complete(system="", prompt="")

    def guard() -> None:
        events.append("guard")
        ensure_not_engaged()
        # Simulate contention on the first attempt and a stop before the retry.
        get_kill_switch().engage("stop before retry")
        raise OperationalError("write", (), sqlite3.OperationalError("database is locked"))

    monkeypatch.setattr(briefing_mod, "explain_briefing", narrate)
    with pytest.raises(KillSwitchEngaged, match="stop before retry"):
        briefing_mod.publish_briefing(facts, before_store=guard)

    assert events == ["narrate", "guard", "guard"]
    with session_scope() as reader:
        assert briefing_mod.latest_briefing(reader) is None
        assert reader.scalar(select(LlmCall)) is None


def test_a_slow_narrative_cannot_replace_a_newer_briefing(
    db_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import timedelta

    import signalforge.briefing as briefing_mod
    from signalforge.db.models import LlmCall
    from signalforge.db.session import session_scope
    from signalforge.db.types import utcnow
    from signalforge.settings_store import set_setting

    newer = {"generated_at": (utcnow() + timedelta(seconds=10)).isoformat(), "narrative": "newer"}

    def narrate(*_args: object) -> LlmResult:
        with session_scope(write=True) as writer:
            set_setting(writer, briefing_mod.LAST_BRIEFING_KEY, newer)
        return _FakeClient(f"Nothing qualified today. {AI_FOOTER}").complete(system="", prompt="")

    monkeypatch.setattr(briefing_mod, "explain_briefing", narrate)
    assert briefing_mod.build_and_store_briefing() == newer
    with session_scope() as reader:
        assert briefing_mod.latest_briefing(reader) == newer
        assert reader.scalar(select(LlmCall)) is None
