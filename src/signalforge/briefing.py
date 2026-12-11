"""Daily-briefing orchestrator.

Ties the deterministic assembly (:mod:`signalforge.research.briefing`) to the
optional LLM narrative (:mod:`signalforge.llm.explain`). This module lives at the
top level precisely so it can import both — ``research`` itself must not import
``llm`` (invariant S3).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from signalforge.db.models import LlmCall
from signalforge.db.retry import retry_on_lock
from signalforge.db.session import session_scope
from signalforge.db.types import utcnow
from signalforge.llm.client import LlmResult
from signalforge.llm.explain import explain_briefing
from signalforge.observability import get_logger
from signalforge.research.briefing import build_briefing_facts, render_briefing_text
from signalforge.settings_store import get_setting, set_setting

_log = get_logger("briefing")
LAST_BRIEFING_KEY = "last_briefing"


def _store_briefing(
    session: Session,
    payload: dict[str, Any],
    result: LlmResult | None,
    before_store: Callable[[], None] | None,
) -> dict[str, Any]:
    current = latest_briefing(session)
    # The read starts the writer's transaction. Recheck after any lock wait.
    if before_store is not None:
        before_store()
    previous_stamp = current.get("generated_at") if current else None
    if (
        current is not None
        and isinstance(previous_stamp, str)
        and previous_stamp >= payload["generated_at"]
    ):
        return current

    facts = payload["facts"]
    if result is not None:
        session.add(
            LlmCall(
                purpose="daily_briefing",
                model=result.model,
                prompt_sha=hashlib.sha256(
                    json.dumps(facts, sort_keys=True, default=str).encode()
                ).hexdigest(),
                input_snapshot_ref=LAST_BRIEFING_KEY,
                output_ref="app_setting:last_briefing.narrative",
                prompt_tokens=result.prompt_tokens,
                completion_tokens=result.completion_tokens,
                created_at=utcnow(),
            )
        )
    set_setting(session, LAST_BRIEFING_KEY, payload, actor="scheduler")
    _log.info(
        "briefing.built",
        as_of=payload["as_of"],
        qualified=len(facts["qualified_candidates"]),
        no_trade=facts["no_trade_total"],
        has_narrative=result is not None,
    )
    return payload


def build_and_store_briefing(
    session: Session | None = None, *, account_name: str | None = None, as_of: date | None = None
) -> dict[str, Any]:
    """Read facts, call the model, then write the briefing from a fresh transaction.

    An explicit session keeps transaction ownership with the caller.
    """
    if session is None:
        with session_scope() as reader:
            facts = build_briefing_facts(reader, account_name=account_name, as_of=as_of)
    else:
        facts = build_briefing_facts(session, account_name=account_name, as_of=as_of)
    return publish_briefing(facts, session=session)


def publish_briefing(
    facts: dict[str, Any],
    *,
    session: Session | None = None,
    before_store: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Narrate frozen facts once and run the guard inside each write attempt.

    A guard may raise to cancel publication. An explicit session retains ownership
    of its transaction and retries.
    """
    text = render_briefing_text(facts)
    result = explain_briefing(facts, text)
    narrative = result.text if result is not None else None
    payload = {
        "generated_at": facts["generated_at"],
        "as_of": facts["market"]["as_of"],
        "facts": facts,
        "text": text,
        "narrative": narrative,
        "narrative_footer": bool(narrative),
    }
    if session is not None:
        return _store_briefing(session, payload, result, before_store)

    def persist() -> dict[str, Any]:
        with session_scope(write=True) as writer:
            return _store_briefing(writer, payload, result, before_store)

    return retry_on_lock(persist, label="briefing_store")


def latest_briefing(session: Session) -> dict[str, Any] | None:
    return get_setting(session, LAST_BRIEFING_KEY, None)
