"""Run the pinned paper worker with reporting assigned to its systemd timer."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import runpy
import sys
from pathlib import Path

REPORT_JOBS = {"market_context", "daily_briefing"}


def without_report_jobs(specs):
    """Keep the original scheduler options and order for every other job."""
    names = [spec.name for spec in specs]
    if any(names.count(name) != 1 for name in REPORT_JOBS):
        raise ValueError("Pinned report job definitions do not match")
    return [spec for spec in specs if spec.name not in REPORT_JOBS]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-root", type=Path, required=True)
    parser.add_argument("--canonical-root", type=Path, required=True)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    category = "preflight"
    try:
        launcher = args.release_root / "deploy/run_release.py"
        # Reuse the pinned launcher's path, source, schema and effective paper-mode checks.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            prepare = runpy.run_path(str(launcher))["_prepare"]
            status, _ = prepare(args)
        category = "schedule"
        from signalforge import scheduler

        original = scheduler.default_job_specs

        def scheduled_jobs():
            return without_report_jobs(original())

        initial = scheduled_jobs()
        if args.check_only:
            print(
                json.dumps(
                    {
                        "code_sha": status["code_sha"],
                        "execution_disabled": status["execution_disabled"],
                        "scheduled_jobs": [spec.name for spec in initial],
                        "external_report_jobs": sorted(REPORT_JOBS),
                    }
                )
            )
            return 0
        scheduler.default_job_specs = scheduled_jobs
        category = "worker_start"
        sys.argv = ["signalforge", "run-scheduler"]
        # The original CLI retains the worker lock, catch-up and heartbeat behavior.
        runpy.run_module("signalforge.cli", run_name="__main__")
        return 0
    except Exception:  # Details may include runtime configuration.
        print(f"paper_report_worker: {category} failed", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
