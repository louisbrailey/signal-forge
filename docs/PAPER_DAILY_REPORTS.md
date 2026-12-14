# Evening paper reports on the desktop

A worker restart resets its 24-hour interval jobs. The evening source collector
briefly stops the worker to acquire the writer lock. On successive trading days
the next stop can come before either interval expires. A fresh worker
heartbeat can therefore coexist with an old briefing and old market context.
On a long-running weekend worker, the legacy interval can also replace the latest
audited briefing and hold the SQLite write lock during local narration.

The optional [systemd timer](../deploy/systemd/signalforge-paper-reports.timer)
checks at **19:15 and 20:15 Pacific** on weekdays. The first check follows the
normal collection window. The second catches a delay or restart. The helper
uses the current Pacific date and the exchange calendar. It returns without
work on holidays or outside 19:00–23:00 Pacific, including a persistent timer
firing the next morning. There is no historical date override.

## What counts as a current report

1. The latest approved scan job since 13:00 Pacific must have finished
   successfully. Exactly one completed audit must fall inside its timestamps.
2. The audit must cover the current approved strategy groups with readiness
   enforced. The helper checks scope, configuration, counts and timestamps
   against the saved scans, including both snapshots when a horizon has two.
   Each symbol and SPY must have a real adjusted Massive bar for the session
   ingested by the start of the job.
3. A missing group, an entirely excluded group or a mismatch blocks publication.
   Partial symbol exclusions remain visible. Only passing candidates from those
   specific runs enter the report. Counts across groups can overlap.
4. The context refresh uses the existing six-endpoint daily cache. A provider
   refusal stays visible as unavailable. Reporting uses the generation timestamp
   for context, since the evening check can fall on the next UTC date.
5. The local model can explain the facts. Failed grounding leaves the deterministic
   text available. The database writer opens after narration. The kill switch and
   paper-only settings are checked again before saving. A newer report wins.
6. A matching saved date and job, audit and scan identifiers make the next check
   a no-op. The receipt is in `last_briefing.facts.approved_scan_evidence`.
   Inspect the original collector receipts separately to verify the grid,
   funded portfolios and Kronos books.

The helper does not schedule or execute scans, create candidates, accept paper
trades, change strategy versions, set execution permissions or send alerts.
It uses the existing context cache, job log, briefing and briefing history.
The [worker release boundary](WORKER_RELIABILITY_RELEASE.md) still applies.

## Install and validate

The unit is an example for an existing WSL Ubuntu paper host. Match its paths
to the host before installing. Use a separate, root-owned reporting snapshot
under `/opt/signalforge-paper-reports`. Leave the running worker checkout,
its environment and all study directories in place. Use a compatible Python
environment with the same lockfile. Keep the existing runtime configuration
and any credentials outside Git. The helper refuses remote narrative providers,
a different data directory or an enabled execution configuration.

From the reviewed repository on Linux, create the reporting snapshot in a
new directory. Preserve Git line endings for byte-frozen files.

```sh
set -eu
dest=/opt/signalforge-paper-reports
test ! -e "$dest"
sudo install -d -m 0755 "$dest"
git -c core.autocrlf=false archive HEAD -- src/signalforge scripts/paper_daily_reports.py \
  scripts/paper_report_worker.py deploy/systemd/50-paper-reports.conf \
  deploy/systemd/signalforge-paper-reports.service deploy/systemd/signalforge-paper-reports.timer \
  | sudo tar --no-same-owner -xf - -C "$dest"
sudo chmod -R go-w "$dest"
sudo systemd-analyze verify "$dest"/deploy/systemd/signalforge-paper-reports.*
```

Run the initial check as the paper service user in the evening window.
Omitting `--apply` checks the inputs without refreshing context or saving a report.

```sh
cd /home/signalforge/runtime
PYTHONNOUSERSITE=1 PYTHONPATH=/opt/signalforge-paper-reports/src \
  /home/signalforge/release/.venv/bin/python -BP \
  /opt/signalforge-paper-reports/scripts/paper_daily_reports.py
```

After the printed identifiers match the approved scan evidence, install the
two units, run one check and inspect the saved report before enabling the timer.

```sh
sudo install -m 0644 /opt/signalforge-paper-reports/deploy/systemd/signalforge-paper-reports.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start signalforge-paper-reports.service
sudo journalctl -u signalforge-paper-reports.service -n 25 --no-pager
sudo systemctl enable --now signalforge-paper-reports.timer
systemctl list-timers --all signalforge-paper-reports.timer
```

### Give the evening timer sole responsibility for reporting

For the pinned desktop worker at `21e87a3`, install the optional
`50-paper-reports.conf` drop-in after verifying the reporting timer. The
launcher uses that release's existing source, schema and paper-mode checks.
It removes the two reporting jobs from the in-process schedule and calls the
release's existing worker command. The separate reporting service runs those
jobs under the audited evening schedule.

```sh
sudo -u signalforge /home/signalforge/release/.venv/bin/python -I -S -u \
  /opt/signalforge-paper-reports/scripts/paper_report_worker.py \
  --release-root /home/signalforge/release --canonical-root /home/signalforge/runtime \
  --expected-sha "$(git -C /home/signalforge/release rev-parse HEAD)" --check-only
sudo install -D -m 0644 /opt/signalforge-paper-reports/deploy/systemd/50-paper-reports.conf \
  /etc/systemd/system/signalforge-worker.service.d/50-paper-reports.conf
sudo systemctl daemon-reload
```

For an active frozen study, let the exact-session source collector's normal
worker restore activate the drop-in. A manual restart when the last scan is
stale can invoke the worker's startup catch-up. Verify the worker heartbeat and
its scheduled jobs after the handoff, then verify the current briefing at 19:15.
To restore the original launch, remove only this drop-in and reload systemd.
The following worker start uses the original command again.

Check the local briefing date, scan identifiers, qualified candidates and any
unavailable context feeds. A successful job can still have unavailable feeds.
If evidence is missing, recover the source first. Never fill in a past scan.
To stop future checks, run `sudo systemctl disable --now signalforge-paper-reports.timer`.
Leave the saved reports and research records intact.
