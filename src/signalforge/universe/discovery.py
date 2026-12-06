"""Ticker discovery from the provider's reference data.

Upserts EVERY active ``market=stocks`` U.S. ticker into ``universe_ticker``
(so "discovered" is the honest all-types count) and marks which are in scope
(``security_type`` in the configured set). Active-only by construction —
this is NOT a survivorship-free membership history."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import partial
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from signalforge.db.models import UniverseTicker
from signalforge.db.retry import retry_on_lock
from signalforge.observability import get_logger
from signalforge.universe.bulk import GroupedDailyClient

_log = get_logger("universe.discovery")

_LIST_PATH = "/v3/reference/tickers?market=stocks&active=true&locale=us&limit=1000"
_MAX_PAGES = 40


@dataclass(slots=True)
class DiscoveryReport:
    discovered_all_types: int = 0
    in_scope: int = 0
    upserted: int = 0
    pages: int = 0


def _parse_date(s: object) -> date | None:
    try:
        return date.fromisoformat(str(s)) if s else None
    except ValueError:
        return None


def refresh_reference(
    session: Session,
    client: GroupedDailyClient,
    *,
    security_types: tuple[str, ...] = ("CS", "ETF"),
    today: date | None = None,
) -> DiscoveryReport:
    today = today or datetime.now(UTC).date()
    rep = DiscoveryReport()
    # Network FIRST: page through the reference list with no transaction open,
    # then apply everything in one short write transaction. "No transaction
    # open" includes the CALLER's: a write-intent session that has read
    # anything (e.g. its config) is inside BEGIN IMMEDIATE, and the paced walk
    # (~12 s a page) would hold the write lock for minutes (incident 2026-11-08).
    session.commit()
    pages: list[dict[str, Any]] = []
    path: str | None = _LIST_PATH
    while path and rep.pages < _MAX_PAGES:
        body = client.get_json(path)
        rep.pages += 1
        pages.append(body)
        nxt = body.get("next_url") or ""
        path = re.sub(r"^https?://[^/]+", "", nxt) if nxt else None

    existing = {t.ticker: t for t in session.scalars(select(UniverseTicker))}
    seen: set[str] = set()
    for body in pages:
        for r in body.get("results") or []:
            if not isinstance(r, dict):
                continue
            tk = str(r.get("ticker") or "").strip().upper()
            if not tk or tk in seen:
                continue
            seen.add(tk)
            sec_type = str(r.get("type") or "").upper()
            row = existing.get(tk)
            if row is None:
                row = UniverseTicker(
                    ticker=tk, first_seen=today, last_seen=today, refreshed_at=datetime.now(UTC)
                )
                session.add(row)
                existing[tk] = row
            row.name = str(r.get("name") or "")[:200]
            row.security_type = sec_type[:8]
            row.primary_exchange = str(r.get("primary_exchange") or "")[:12]
            row.locale = str(r.get("locale") or "us")[:4]
            row.active = bool(r.get("active", True))
            row.list_date = _parse_date(r.get("list_date")) or row.list_date
            row.last_seen = today
            row.refreshed_at = datetime.now(UTC)
            rep.upserted += 1
            if sec_type in security_types:
                rep.in_scope += 1
    # anything previously discovered but absent now is no longer active
    for tk, row in existing.items():
        if tk not in seen and row.active:
            row.active = False
    session.flush()
    rep.discovered_all_types = int(
        session.scalar(select(func.count()).select_from(UniverseTicker)) or 0
    )
    _log.info(
        "universe.discovery",
        discovered=rep.discovered_all_types,
        in_scope=rep.in_scope,
        pages=rep.pages,
    )
    return rep


def _save_market_cap(session: Session, ticker: str, result: dict[str, Any]) -> bool:
    # A failed flush rolls back the transaction before the retry. Re-read the
    # ticker so a concurrent refresh can safely finish while the HTTP call runs.
    with session.begin():
        row = session.scalar(select(UniverseTicker).where(UniverseTicker.ticker == ticker))
        if row is None or row.market_cap is not None or row.security_type != "CS":
            return False
        cap = result.get("market_cap")
        row.market_cap = float(cap) if isinstance(cap, (int, float)) else None
        row.sic_code = str(result.get("sic_code") or "")[:8]
        row.sic_description = str(result.get("sic_description") or "")[:160]
        row.list_date = _parse_date(result.get("list_date")) or row.list_date
        row.refreshed_at = datetime.now(UTC)
    return True


def enrich_market_caps(
    session: Session,
    client: GroupedDailyClient,
    tickers: list[str],
    *,
    max_requests: int,
    deadline: float | None = None,
) -> int:
    """Fill ``market_cap`` (current value only) for up to ``max_requests``
    common stocks that don't have one yet — resumable across runs, stopping at
    ``deadline`` (a ``time.monotonic()`` value). Returns the number of tickers
    updated.

    Common stocks only: the provider publishes no market cap for an ETF, so an
    ETF stays ``None`` forever and was re-requested every run. Incident
    2026-10-27..11-08: 250 ETF requests at the shared key's ~12 s pacing spent
    ~50 min of every universe update, so normalize wrote nothing and the scan
    never ran ("runtime budget reached before scan")."""
    done = 0
    for tk in tickers:
        if done >= max_requests:
            break
        if deadline is not None and time.monotonic() > deadline:
            _log.warning("universe.market_cap_runtime_budget", enriched=done)
            break
        row = session.scalar(select(UniverseTicker).where(UniverseTicker.ticker == tk))
        if row is None or row.market_cap is not None or row.security_type != "CS":
            continue
        session.commit()  # close the read snapshot before the network call
        try:
            body = client.get_json(f"/v3/reference/tickers/{tk}")
        except Exception as exc:  # one bad ticker must not stop the run
            _log.warning("universe.market_cap_failed", ticker=tk, error=str(exc)[:120])
            continue
        done += retry_on_lock(
            partial(_save_market_cap, session, tk, body.get("results") or {}),
            label=f"universe_market_cap:{tk}",
        )
    return done
