"""Refresh evening paper reports independently of the pinned worker's uptime."""

from __future__ import annotations

import argparse
import os
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.orm import Session

import signalforge
from signalforge.briefing import latest_briefing, publish_briefing
from signalforge.config import get_settings, paths
from signalforge.config.settings import LOCAL_LLM_PROVIDERS
from signalforge.data.calendar import is_session
from signalforge.db.models import AuditLog, Instrument, JobRun, OHLCVDaily, ScanRun
from signalforge.db.session import get_engine, session_scope
from signalforge.killswitch import ensure_not_engaged
from signalforge.research.approved_scope_scan import (
    AUDIT_COMPLETED,
    _verify_run_scope,
    approved_scan_groups,
)
from signalforge.research.briefing import build_briefing_facts
from signalforge.scheduler import guarded, job_market_context
from signalforge.settings_store import effective_research_config

PACIFIC = ZoneInfo("America/Los_Angeles")


def report_day(now: datetime) -> date | None:
    local = now.astimezone(PACIFIC)
    if time(19) <= local.time() < time(23) and is_session(local.date()):
        return local.date()
    return None


def require_paper(db: Session) -> None:
    ensure_not_engaged()
    if effective_research_config(db).execution.enabled:
        raise RuntimeError("Reports require paper-only settings")


def validate_runtime(runtime: Path) -> None:
    package = Path(signalforge.__file__).resolve().parent
    if package != Path(__file__).resolve().parents[1] / "src" / "signalforge":
        raise RuntimeError("The reporting checkout must supply its own package")
    expected = runtime.resolve() / "data" / "signalforge.sqlite"
    url = get_engine().url
    if (
        not expected.is_file()
        or url.get_backend_name() != "sqlite"
        or not url.database
        or Path(url.database).resolve() != expected
        or paths.data_dir().resolve() != expected.parent
    ):
        raise RuntimeError("Refusing a different database or kill switch directory")
    cfg = get_settings()
    if cfg.market_data_provider != "massive":
        raise RuntimeError("This report requires the licensed Massive source")
    if cfg.llm_provider and (
        cfg.llm_provider.strip().lower() not in LOCAL_LLM_PROVIDERS
        or urlsplit(cfg.llm_base_url).hostname not in {"localhost", "127.0.0.1", "::1"}
    ):
        raise RuntimeError("Only a local narrative provider may be used")


def evidence(db: Session, day: date) -> tuple[dict, list[ScanRun]]:
    """Require a complete, same-evening audit, its job, its runs and actual daily bars."""
    start = datetime.combine(day, time(13), PACIFIC)
    end = datetime.combine(day + timedelta(days=1), time.min, PACIFIC)
    job = db.scalar(
        select(JobRun)
        .where(
            JobRun.name == "approved_scope_scan",
            JobRun.started_at >= start,
            JobRun.started_at < end,
        )
        .order_by(JobRun.started_at.desc(), JobRun.id.desc())
        .limit(1)
    )
    if not job or job.status != "ok" or not job.finished_at or job.finished_at >= end:
        raise RuntimeError("No completed approved scan for this session")
    audit = db.scalars(
        select(AuditLog).where(
            AuditLog.action == AUDIT_COMPLETED,
            AuditLog.entity == "approved_scope_scan",
            AuditLog.ts.between(job.started_at, job.finished_at),
        )
    ).one_or_none()
    data = audit.after_json if audit else {}
    groups, skipped = approved_scan_groups(db)
    expected = {(g.horizon.value, g.dataset_snapshot_id): g for g in groups}
    config_hash = effective_research_config(db).config_hash
    if (
        not audit
        or not groups
        or skipped
        or data.get("readiness_enforced") is not True
        or data.get("blocked_universes") != []
        or data.get("skipped_versions") != []
        or data.get("live_config_hash") != config_hash
        or len(data.get("runs", [])) != len(groups)
    ):
        raise RuntimeError("Approved scan audit is absent, partial or inconsistent")
    runs = []
    symbols = {"SPY"}
    for record in data["runs"]:
        group = expected.pop((record["horizon"], record["dataset_snapshot_id"]), None)
        run = db.get(ScanRun, record["scan_run_id"])
        if (
            not group
            or not run
            or not run.finished_at
            or not (job.started_at <= run.started_at <= run.finished_at <= audit.ts)
            or run.horizon != group.horizon
            or run.source != "massive"
            or record["source"] != run.source
            or _verify_run_scope(group, run)
            or run.config_hash != config_hash
            or set(record["strategy_version_ids"]) != set(group.strategy_version_ids)
            or not (run.universe_size == record["n_symbols"] == len(group.symbols))
            or run.scanned_count != record["scanned"]
            or run.candidate_count != record["candidates"]
            or run.no_trade_count != record["no_trade"]
            or run.scanned_count <= 0
        ):
            raise RuntimeError("Approved scan evidence does not match the saved run")
        symbols.update(group.symbols)
        runs.append(run)
    available = set(
        db.scalars(
            select(Instrument.symbol)
            .join(OHLCVDaily)
            .where(
                OHLCVDaily.source == "massive",
                OHLCVDaily.session_date == day,
                OHLCVDaily.is_adjusted.is_(True),
                OHLCVDaily.is_simulated.is_(False),
                OHLCVDaily.ingested_at <= job.started_at,
            )
        )
    )
    if expected or not symbols.issubset(available):
        raise RuntimeError("Missing exact-session inputs for approved scans")
    return {
        "day": day.isoformat(),
        "job_id": job.id,
        "audit_id": audit.id,
        "scan_ids": [run.id for run in runs],
    }, runs


def plan(day: date) -> tuple[dict, bool]:
    with session_scope() as db:
        require_paper(db)
        receipt, _ = evidence(db, day)
        current = latest_briefing(db) or {}
        if (current.get("as_of") or "") > day.isoformat():
            raise RuntimeError("A later report already exists")
        ready = (
            current.get("as_of") == day.isoformat()
            and current.get("facts", {}).get("approved_scan_evidence") == receipt
        )
        if not ready and db.scalar(
            select(JobRun.id).where(
                JobRun.name.in_(["daily_briefing", "market_context"]),
                JobRun.status == "running",
            )
        ):
            raise RuntimeError("A native report job is already running")
        return receipt, ready


def run(day: date, *, apply: bool) -> None:
    receipt, ready = plan(day)
    print("Approved report evidence", receipt, "already saved", ready)
    if not apply or ready:
        return

    def check() -> None:
        if report_day(datetime.now(UTC)) != day:
            raise RuntimeError("Report window has closed")
        with session_scope() as db:
            require_paper(db)

    def build() -> None:
        check()
        with session_scope() as db:
            current, runs = evidence(db, day)
            if current != receipt:
                raise RuntimeError("Approved evidence changed during refresh")
            facts = build_briefing_facts(db, as_of=day, approved_runs=runs)
            if len(facts["qualified_candidates"]) != sum(r.candidate_count for r in runs):
                raise RuntimeError("Saved candidate rows disagree with scan totals")
            facts["approved_scan_evidence"] = receipt
        check()
        publish_briefing(facts, before_store=check)

    # The provider cache deduplicates each of the six endpoints by UTC date.
    # Finish network I/O before building the report or acquiring its write lock.
    check()
    guarded("market_context", job_market_context)()
    check()
    guarded("daily_briefing", build)()
    if not plan(day)[1]:
        raise RuntimeError("No matching briefing was saved")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="Refresh and save current reports")
    args = parser.parse_args()
    os.umask(0o077)
    day = report_day(datetime.now(UTC))
    if day is None:
        print("Outside the current exchange session's evening report window")
        return
    runtime = Path.cwd()
    load_dotenv(runtime / ".env", override=False)
    validate_runtime(runtime)
    run(day, apply=args.apply)


if __name__ == "__main__":
    main()
