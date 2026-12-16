"""Recurring Massive daily bar collection using the pinned paper research runtime.

Stage is a read-only canonical DB operation plus the licensed data fetch.
Apply uses an exclusive worker lock and never invokes a paper acceptance path.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time as wall_time
from contextlib import contextmanager
from datetime import UTC, date, datetime, time, timedelta
from hashlib import sha256
from math import isclose
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.orm import Session

from signalforge.config import get_settings
from signalforge.data.adapters.base import AdapterError
from signalforge.data.calendar import sessions
from signalforge.data.ingest import ingest_universe
from signalforge.db.models import (
    AuditLog,
    IngestionRun,
    Instrument,
    JobRun,
    OHLCVDaily,
    ScanRun,
    StrategyVersion,
)
from signalforge.db.session import get_engine, session_scope
from signalforge.domain import FeedType, StrategyStatus
from signalforge.experiments.comparison import _scopes_hash, digest, source_engine
from signalforge.killswitch import ensure_not_engaged
from signalforge.paper.auto_simulate import max_per_day
from signalforge.research.approved_scope_scan import (
    approved_scan_groups,
    data_readiness,
    ingest_scope,
    run_approved_scope_scan,
)
from signalforge.scheduler import guarded
from signalforge.settings_store import effective_research_config
from signalforge.worker_lock import WorkerAlreadyRunning, acquire_worker_lock

EASTERN = ZoneInfo("America/New_York")
SOURCE = "massive"
HORIZONS = ("SHORT_SWING", "MEDIUM_SWING")
EXPECTED_PUBLICATION = time(20, 15)
LAST_PUBLICATION_RETRY = time(20, 50)
STAGING_DEADLINE = time(21, 22)
COLLECTION_DEADLINE = time(22)
PUBLICATION_PAUSE_SECONDS = 90
TRANSIENT_PAUSE_SECONDS = 15
MAX_TRANSIENT_RETRIES = 2


class NotDue(RuntimeError):
    pass


class AlreadyComplete(NotDue):
    pass


class PublicationPending(AdapterError):
    """The SPY publication probe received a valid, empty response."""


def checked_clock(target, now=None):
    local = (now or datetime.now(UTC)).astimezone(EASTERN)
    if local.date() != target or not EXPECTED_PUBLICATION <= local.time() < COLLECTION_DEADLINE:
        raise NotDue("Current New York date is outside the completed-bar collection window")
    trade_days = sessions(target - timedelta(days=7), target)
    if len(trade_days) < 2 or trade_days[-1] != target:
        raise NotDue("Current New York date is not an exchange trading session")
    return trade_days[-2]


def exact_git_sha(value):
    if re.fullmatch(r"[0-9a-f]{40}", value) is None:
        raise argparse.ArgumentTypeError("Expected a full lowercase Git commit SHA")
    return value


def code_identity(root, expected_source_sha):
    def git(*args):
        return subprocess.run(  # noqa: S603 - fixed Git commands and explicit checkout path
            ["/usr/bin/git", "-C", str(root), *args],
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()

    if git("rev-parse", "HEAD") != expected_source_sha or git(
        "status", "--porcelain", "--untracked-files=no"
    ):
        raise RuntimeError("Operating release does not match the exact clean pinned source")
    if not Path(sys.modules["signalforge"].__file__).resolve().is_relative_to(root / "src"):
        raise RuntimeError("Python is not importing the pinned operating package")


def load_decoder(path, expected):
    actual = sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        raise RuntimeError("Data-only adapter source does not match reviewed digest")
    spec = importlib.util.spec_from_file_location("reviewed_massive_daily_decoder", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load reviewed data-only adapter")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.MassiveAdapter


@contextmanager
def read_source(path):
    engine = source_engine(path)
    try:
        with Session(engine) as session:
            yield session
    finally:
        engine.dispose()


def verify_plan(session, study_root, target, expected_source_sha):
    cfg = effective_research_config(session)
    settings = get_settings()
    if cfg.execution.enabled or settings.market_data_provider != SOURCE:
        raise RuntimeError("Required paper-only Massive source settings differ")
    manifests = {}
    group_versions = {}
    for horizon in HORIZONS:
        book = study_root / f"kronos-{horizon.lower()}"
        m = json.loads((book / "manifest.json").read_text())
        if (
            m["protocol"] != "kronos-comparison-ny-evening-v1"
            or m["horizon"] != horizon
            or cfg.model_dump(mode="json") != m["config"]
            or max_per_day(session) != m["max_accepts_per_book_per_day"]
        ):
            raise RuntimeError("Frozen study enrollment or paper config differs")
        versions = {
            str(v.id): digest(v.spec_json)
            for v in session.scalars(
                select(StrategyVersion).where(
                    StrategyVersion.status == StrategyStatus.PAPER_APPROVED
                )
            )
            if v.strategy.horizon.value == horizon
            and v.strategy.status == StrategyStatus.PAPER_APPROVED
        }
        if (
            versions != m["versions"]
            or {version: _scopes_hash(session, int(version)) for version in versions}
            != m["approval_scopes"]
        ):
            raise RuntimeError("Frozen strategy versions or approvals differ")
        if target.isoformat() not in m["study_days"]:
            raise NotDue("Current session is outside the frozen cohort enrollment")
        manifests[horizon] = m["hash"]
        group_versions[horizon] = sorted(int(version) for version in versions)
    groups, _ = approved_scan_groups(session)
    scan_groups = [
        {
            "source": g.source,
            "horizon": g.horizon.value,
            "snapshot": g.dataset_snapshot_id,
            "versions": sorted(g.strategy_version_ids),
        }
        for g in groups
    ]
    if any(g["source"] != SOURCE or g["horizon"] not in HORIZONS for g in scan_groups):
        raise RuntimeError("Unexpected additional operating approved scan scope")
    for horizon, expected in group_versions.items():
        found = sorted({v for g in scan_groups if g["horizon"] == horizon for v in g["versions"]})
        if found != expected:
            raise RuntimeError("Audited scan groups differ from the frozen approved scope")
    scope = ingest_scope(session, list(settings.research.universe), source=SOURCE)
    if not scope.symbols or "SPY" not in scope.symbols:
        raise RuntimeError("Required Massive source publication symbol is not in scope")
    plan = {
        "source_revision": expected_source_sha,
        "study_hashes": manifests,
        "scan_groups": scan_groups,
        "symbols": list(scope.symbols),
    }
    return plan, groups, dict(scope.provenance())


def expected_bar(adapter, symbol, target):
    bars = tuple(adapter.fetch_daily_bars(symbol, target, target))
    if len(bars) != 1 or bars[0].session_date != target:
        raise RuntimeError("Adapter did not return the one complete requested trade date")
    return bars[0]


def missing_source_count(session, symbols, day, *, after=None):
    rows = (
        select(Instrument.symbol)
        .join(OHLCVDaily)
        .where(
            Instrument.symbol.in_(symbols),
            OHLCVDaily.session_date == day,
            OHLCVDaily.source == SOURCE,
            OHLCVDaily.is_adjusted.is_(True),
            OHLCVDaily.is_simulated.is_(False),
        )
    )
    if after is not None:
        rows = rows.where(OHLCVDaily.ingested_at >= after)
    return len(set(symbols) - set(session.scalars(rows)))


def verify_admission(session, args, plan, previous):
    ensure_not_engaged()
    target = args.target
    publication = datetime.combine(target, EXPECTED_PUBLICATION, EASTERN).astimezone(UTC)
    receipt = scan_evidence(session, target, plan)
    if receipt and not missing_source_count(session, plan["symbols"], target, after=publication):
        raise AlreadyComplete(
            f"Exact-session source scan is already complete: job={receipt[0]} audit={receipt[1]}"
        )
    missing = missing_source_count(session, plan["symbols"], previous)
    if missing:
        raise RuntimeError(
            f"Predecessor session {previous} has {missing} missing adjusted Massive bars"
        )


def staging_adapter(builder):
    class PublicationProbe(builder):
        def _request(self, path):
            raw = super()._request(path)
            if path.startswith("/v2/aggs/ticker/SPY/range/1/day/"):
                try:
                    payload = json.loads(raw)
                except (TypeError, ValueError):
                    return raw  # the reviewed decoder handles invalid payloads
                if not isinstance(payload, dict):
                    return raw
                count = payload.get("resultsCount")
                zero_count = type(count) is int and count == 0
                empty_array_only = "results" in payload and "resultsCount" not in payload
                if (
                    payload.get("ticker", "SPY") == "SPY"
                    and payload.get("status") in ("OK", "DELAYED")
                    and payload.get("adjusted") is True
                    and not payload.get("next_url")
                    and (zero_count or empty_array_only)
                    and payload.get("results", []) == []
                ):
                    raise PublicationPending("Exact SPY session bar is not yet published")
            return raw

    return PublicationProbe()


def check_staging_clock(target):
    now = datetime.now(UTC)
    previous = checked_clock(target, now)
    if now >= datetime.combine(target, STAGING_DEADLINE, EASTERN):
        raise RuntimeError("Current exact-session fetch window ended before funded collection")
    return now, previous


def stage_payload(adapter, symbol, target):
    transient_retries = 0
    while True:
        check_staging_clock(target)
        ensure_not_engaged()
        try:
            expected_bar(adapter, symbol, target)
            break
        except AdapterError as exc:
            if symbol == "SPY" and isinstance(exc, PublicationPending):
                delay = PUBLICATION_PAUSE_SECONDS
                deadline = LAST_PUBLICATION_RETRY
                reason = "publication pending"
            elif (
                str(exc) == "Massive network request failed"
                or re.fullmatch(
                    r"Massive HTTP (429|500|502|503|504) after [1-9]\d* attempts", str(exc)
                )
            ) and transient_retries < MAX_TRANSIENT_RETRIES:
                transient_retries += 1
                delay = TRANSIENT_PAUSE_SECONDS
                deadline = STAGING_DEADLINE
                reason = (
                    f"transient request failure, retry {transient_retries}/{MAX_TRANSIENT_RETRIES}"
                )
            else:
                raise RuntimeError(f"Massive staging failed for {symbol} on {target}") from exc
            now, _ = check_staging_clock(target)
            if now + timedelta(seconds=delay) >= datetime.combine(target, deadline, EASTERN):
                raise RuntimeError(f"Massive staging retry window ended for {symbol}") from exc
            print(f"Massive staging {symbol}: {reason}", file=sys.stderr, flush=True)
            wall_time.sleep(delay)
    raw = adapter.raw_payload(symbol, target, target)
    if not raw:
        raise RuntimeError("Adapter raw adjusted day-bar evidence was unavailable")
    return raw


def staged_packet(args, builder):
    started, previous = check_staging_clock(args.target)
    with read_source(args.source_db) as session:
        plan, _, _ = verify_plan(session, args.study_root, args.target, args.expected_source_sha)
        verify_admission(session, args, plan, previous)
    adapter = staging_adapter(builder)
    payloads = {
        symbol: stage_payload(adapter, symbol, args.target)
        for symbol in ["SPY", *(s for s in plan["symbols"] if s != "SPY")]
    }
    finished, _ = check_staging_clock(args.target)
    return {
        "predecessor": previous.isoformat(),
        "target": args.target.isoformat(),
        "adapter_sha256": args.adapter_sha256,
        "started_at": started.isoformat(),
        "finished_at": finished.isoformat(),
        "plan": plan,
        "payloads": payloads,
    }


def write_packet(path, packet):
    with NamedTemporaryFile(
        dir=path.parent,
        prefix=".massive-stage-",
        mode="w",
        encoding="utf-8",
        delete=False,
    ) as temp:
        temporary = Path(temp.name)
        try:
            json.dump(packet, temp, sort_keys=True)
            temp.flush()
            os.fsync(temp.fileno())
            os.link(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def inline_adapter(builder, payloads, target):
    class ReplayMassive(builder):
        def _request(self, path):
            parts = path.split("/")
            if parts[:3] != ["", "v2", "aggs"] or len(parts) != 10:
                raise RuntimeError("Unexpected vendor request during offline apply")
            symbol = parts[4]
            expected = (
                f"/v2/aggs/ticker/{symbol}/range/1/day/{target}/{target}"
                "?adjusted=true&sort=asc&limit=50000"
            )
            if path != expected:
                raise RuntimeError("Unexpected daily path during offline apply")
            return payloads[symbol]

    return ReplayMassive(api_key="")


def compare_existing(session, bars, target, *, require_complete=False):
    seen = set()
    rows = session.execute(
        select(Instrument.symbol, OHLCVDaily)
        .join(OHLCVDaily, OHLCVDaily.instrument_id == Instrument.id)
        .where(
            Instrument.symbol.in_(bars),
            OHLCVDaily.source == SOURCE,
            OHLCVDaily.session_date == target,
        )
    )
    for symbol, actual in rows:
        expected = bars[symbol]
        values = (
            "open",
            "high",
            "low",
            "close",
            "volume",
            "adj_close",
            "split_factor",
            "div_cash",
        )
        if (
            not actual.is_adjusted
            or actual.is_simulated
            or any(
                getattr(actual, key) is None
                or not isclose(
                    getattr(actual, key),
                    getattr(expected, key),
                    rel_tol=0,
                    abs_tol=1e-9,
                )
                for key in values
            )
        ):
            raise RuntimeError("Existing canonical Massive bar disagrees with staged vendor data")
        seen.add((symbol, actual.session_date))
    if require_complete and len(seen) != len(bars):
        raise RuntimeError("Exact Massive coverage is incomplete")


@contextmanager
def exclusive_worker():
    worker = acquire_worker_lock()
    try:
        yield
    finally:
        worker.release()


def scan_evidence(session, target, plan, *, since=None):
    since = since or datetime.combine(target, EXPECTED_PUBLICATION, EASTERN).astimezone(UTC)
    jobs = session.scalars(
        select(JobRun)
        .where(
            JobRun.name.in_(("approved_scope_scan", "catchup_approved_scope_scan")),
            JobRun.status == "ok",
            JobRun.started_at >= since,
        )
        .order_by(JobRun.started_at.desc(), JobRun.id.desc())
        .limit(10)
    )
    expected = {
        (g["source"], g["horizon"], g["snapshot"], tuple(g["versions"]))
        for g in plan["scan_groups"]
    }
    for job in jobs:
        if job.finished_at is None or job.finished_at >= datetime.combine(
            target, COLLECTION_DEADLINE, EASTERN
        ):
            continue
        audits = session.scalars(
            select(AuditLog)
            .where(
                AuditLog.action == "approved_scope_scan.completed",
                AuditLog.actor == "scheduler",
                AuditLog.ts >= job.started_at,
                AuditLog.ts <= job.finished_at,
            )
            .order_by(AuditLog.ts.desc())
            .limit(10)
        )
        for audit in audits:
            body = audit.after_json
            if not isinstance(body, dict) or body.get("readiness_enforced") is not True:
                continue
            found = set()
            for row in body.get("runs", []):
                scan = session.get(ScanRun, row["scan_run_id"])
                if (
                    scan is None
                    or scan.finished_at is None
                    or not job.started_at <= scan.started_at <= scan.finished_at <= audit.ts
                ):
                    continue
                found.add(
                    (
                        scan.source,
                        scan.horizon.value,
                        scan.dataset_snapshot_id,
                        tuple(sorted(row["strategy_version_ids"])),
                    )
                )
            if found == expected:
                return job.id, audit.id
    return None


def prepare_apply(args, builder):
    previous = checked_clock(args.target)
    packet = json.loads(args.packet.read_text())
    if (
        packet["predecessor"] != previous.isoformat()
        or packet["target"] != args.target.isoformat()
        or packet["adapter_sha256"] != args.adapter_sha256
    ):
        raise RuntimeError("Staged evidence does not match exact session or decoder")
    began, finished = (datetime.fromisoformat(packet[key]) for key in ("started_at", "finished_at"))
    checked_clock(args.target, began)
    checked_clock(args.target, finished)
    if not began <= finished <= datetime.now(UTC):
        raise RuntimeError("Staged evidence has inconsistent acquisition timestamps")
    payloads = packet["payloads"]
    adapter = inline_adapter(builder, payloads, args.target)
    with read_source(args.source_db) as session:
        plan, _, _ = verify_plan(session, args.study_root, args.target, args.expected_source_sha)
        if packet["plan"] != plan or set(payloads) != set(plan["symbols"]):
            raise RuntimeError("Staged evidence does not match current canonical scope")
        verify_admission(session, args, plan, previous)
        bars = {symbol: expected_bar(adapter, symbol, args.target) for symbol in plan["symbols"]}
        compare_existing(session, bars, args.target)
    return previous, plan, bars, adapter, packet


def apply_packet(args, builder):
    previous, plan, bars, adapter, packet = prepare_apply(args, builder)
    with exclusive_worker():
        ensure_not_engaged()
        with read_source(args.source_db) as session:
            new_plan, groups, scope = verify_plan(
                session, args.study_root, args.target, args.expected_source_sha
            )
            if new_plan != plan:
                raise RuntimeError("Operating scope changed before write admission")
            verify_admission(session, args, plan, previous)
            compare_existing(session, bars, args.target)
        checked_clock(args.target)
        with session_scope(write=True) as session:
            current = datetime.now(UTC)
            report = ingest_universe(
                session,
                adapter,
                plan["symbols"],
                args.target,
                args.target,
                should_stop=lambda: (
                    datetime.now(UTC) >= datetime.combine(args.target, COLLECTION_DEADLINE, EASTERN)
                ),
            )
            actual = [r.symbol for r in report.results if not r.error]
            if set(actual) != set(plan["symbols"]):
                raise RuntimeError("Unable to persist all validated staged bars")
            compare_existing(session, bars, args.target, require_complete=True)
            entry = IngestionRun(
                provider=SOURCE,
                feed_type=FeedType.BAR_DAILY,
                kind="incremental",
                adjusted=True,
                requested_start=args.target,
                requested_end=args.target,
                coverage_first=args.target,
                coverage_last=args.target,
                started_at=current,
                finished_at=datetime.now(UTC),
                symbols_requested=plan["symbols"],
                symbols_ok=actual,
                symbols_failed={},
                bars_written=report.bars_written,
                bars_skipped=sum(row.bars_skipped for row in report.results),
                gaps_json={
                    **scope,
                    "trade_date_recovery": {
                        "adapter_sha256": args.adapter_sha256,
                        "source_revision": args.expected_source_sha,
                        "staged_at": packet["finished_at"],
                        "mode": "vendor_custom_daily_overnight",
                        "predecessor": previous.isoformat(),
                    },
                },
                status="ok",
                notes="Validated licensed custom daily bars using post-Dec-7 trade dates",
            )
            session.add(entry)

        def scan_only():
            ensure_not_engaged()
            checked_clock(args.target)
            with session_scope(write=True) as session:
                current_plan, current_groups, _ = verify_plan(
                    session, args.study_root, args.target, args.expected_source_sha
                )
                if current_plan != plan:
                    raise RuntimeError("Operating scope changed before approved scan")
                compare_existing(session, bars, args.target, require_complete=True)
                for group in current_groups:
                    reason = data_readiness(session, list(group.symbols), source=SOURCE)
                    if reason:
                        raise RuntimeError(f"Pinned readiness gate blocked approved scan: {reason}")
                result = run_approved_scope_scan(session, enforce_readiness=True)
                found = sorted(
                    (
                        r["source"],
                        r["horizon"],
                        r["dataset_snapshot_id"],
                        sorted(r["strategy_version_ids"]),
                    )
                    for r in result.runs
                )
                expected = sorted(
                    (g["source"], g["horizon"], g["snapshot"], g["versions"])
                    for g in plan["scan_groups"]
                )
                if not result.ran or found != expected:
                    raise RuntimeError(
                        "Pinned audited scan did not cover every frozen approved group"
                    )
                checked_clock(args.target)
            return len(found)

        scan_started = datetime.now(UTC)
        guarded("approved_scope_scan", scan_only)()
        with read_source(args.source_db) as session:
            completed_scan = scan_evidence(session, args.target, plan, since=scan_started)
            if completed_scan is None:
                raise RuntimeError("No verified exact-session approved-scope job and audit")
        print(
            f"Verified exact-session approved scan job={completed_scan[0]} "
            f"audit={completed_scan[1]}"
        )
    return len(plan["symbols"]), len(groups)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("operation", choices=("admit", "stage", "check", "apply", "plan"))
    cli.add_argument("--env-file", type=Path, required=True)
    cli.add_argument("--release", type=Path, required=True)
    cli.add_argument("--expected-source-sha", type=exact_git_sha, required=True)
    cli.add_argument("--source-db", type=Path, required=True)
    cli.add_argument("--study-root", type=Path, required=True)
    cli.add_argument("--target", type=date.fromisoformat, required=True)
    cli.add_argument("--adapter", type=Path, required=True)
    cli.add_argument("--adapter-sha256", required=True)
    cli.add_argument("--packet", type=Path, required=True)
    args = cli.parse_args()
    os.umask(0o077)
    load_dotenv(args.env_file, override=False)
    args.release = args.release.resolve()
    code_identity(args.release, args.expected_source_sha)
    url = get_engine().url
    if (
        url.get_backend_name() != "sqlite"
        or Path(url.database).resolve() != args.source_db.resolve()
    ):
        raise RuntimeError("Configured database does not match explicit source DB")
    builder = load_decoder(args.adapter, args.adapter_sha256)
    if args.operation in ("plan", "admit"):
        previous = checked_clock(args.target) if args.operation == "admit" else None
        with read_source(args.source_db) as session:
            plan, groups, _ = verify_plan(
                session, args.study_root, args.target, args.expected_source_sha
            )
            if previous is not None:
                verify_admission(session, args, plan, previous)
        print(f"{len(plan['symbols'])} Massive symbols and {len(groups)} approved scan groups")
    elif args.operation == "stage":
        if args.packet.exists():
            raise RuntimeError("Refusing to replace staged vendor evidence")
        packet = staged_packet(args, builder)
        write_packet(args.packet, packet)
        print(f"Staged {len(packet['payloads'])} licensed exact-date payloads")
    elif args.operation == "check":
        _, plan, _, _, _ = prepare_apply(args, builder)
        print(f"Validated staged exact-date evidence for {len(plan['symbols'])} Massive symbols")
    else:
        try:
            symbols, groups = apply_packet(args, builder)
        except AlreadyComplete as exc:
            print(exc)
            return 0
        except NotDue as exc:
            print(exc, file=sys.stderr)
            return 1
        except WorkerAlreadyRunning:
            print(
                "Canonical worker lock is still held; no sidecar ingest or scan attempted",
                file=sys.stderr,
            )
            return 75
        print(f"Verified {symbols} Massive symbols and {groups} pinned approved scan groups")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except NotDue as exc:
        print(exc)
        sys.exit(78)
