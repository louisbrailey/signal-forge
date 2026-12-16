# Recurring Massive collection for a pinned paper study

Use this sidecar on an Ubuntu host with the `signalforge` service account,
an existing `signalforge-worker.service`, and two enrolled New York evening
Kronos comparison books. The worker checkout and its virtual environment
remain the source of the approved-scope scan. The sidecar loads the reviewed
Massive daily decoder separately by its file hash. Follow the
[worker release boundary](WORKER_RELIABILITY_RELEASE.md) and the
[Kronos comparison plan](KRONOS-COMPARISON-PLAN.md). The books use the
`kronos-comparison-ny-evening-v1` protocol. [New York evening cohort change](https://github.com/louisbrailey/signal-forge/pull/79)

## Configure the host

Copy the [configuration example](../deploy/systemd/massive-paper-recovery.conf.example)
to `/etc/signalforge/massive-paper-recovery.conf` as a root-owned file with mode
0600. Point it at the clean worker checkout, its full Git commit SHA, the two
frozen books and the reviewed Massive decoder. Record the SHA-256 of the
reviewed decoder file after checking its Git source. Keep credentials in the
existing runtime `.env`. The sidecar checks that its resolved SQLite database
matches `data/signalforge.sqlite` under the configured runtime directory.

Set `SIGNALFORGE_PACKET_DIR` to a private path owned by `signalforge` for the
licensed staging packets. Packets carry provider payloads and scope details.
Store them only on the host. The coordinator creates session directories as
the service account and runs the Python helper under that same account.

Install the root-owned launcher and service files from this checkout:

```sh
sudo install -d -m 0755 /usr/local/libexec/signalforge
sudo install -m 0644 scripts/massive_paper_recovery.py /usr/local/libexec/signalforge/massive-paper-recovery.py
sudo install -m 0755 deploy/systemd/massive-paper-recovery.sh /usr/local/libexec/signalforge/
sudo install -m 0644 deploy/systemd/signalforge-massive-paper-recovery.service /etc/systemd/system/
sudo install -m 0644 deploy/systemd/signalforge-massive-paper-recovery.timer /etc/systemd/system/
sudo systemctl daemon-reload
```

A `plan` prints group and symbol counts after checking frozen scope. Run it
on an enrolled date before enabling the timer. The root-owned configuration
example also uses shell assignment syntax:

```sh
sudo /bin/sh -c 'set -a; . /etc/signalforge/massive-paper-recovery.conf; set +a; exec /usr/local/libexec/signalforge/massive-paper-recovery.sh plan'
sudo systemctl enable --now signalforge-massive-paper-recovery.timer
```

## Verify a collection

The timer starts on weekdays at 5:16 p.m. Pacific, or 8:16 p.m. Eastern. The
sidecar admits only the current New York exchange session and checks that both
books have enrolled it. It requires the predecessor session's adjusted Massive
bars. Stage fetches the exact session under the licensed provider and uses the
SPY bar as its publication probe. The absolute network deadline is 9:22 p.m.
Eastern. The source scan must finish before 10:00 p.m. Eastern.

The SPY probe polls a valid empty response every 90 seconds until 8:50 p.m.
Eastern. For any symbol, the sidecar can retry an exhausted transport, rate
limit or temporary server failure twice within the network window. It reuses the
same paced adapter and retains successful responses in memory. Authorization
errors and invalid bars stop staging immediately. The sidecar publishes a
packet only after verifying all symbols for the exact session. A failed or
timed-out stage leaves the normal worker running.

Preparation checks the scope and decoder again, then validates the staged
payloads offline. Apply takes the exclusive worker lock, writes only the
target session's bars, and verifies complete coverage before the audited
approved-scope scan. Existing conflicting values fail admission. An already
verified session is treated as complete. The sidecar path leaves automatic
paper acceptance to the normal worker. The emergency switch applies during
both staging and apply.

The coordinator holds a root-owned marker while the ordinary worker is stopped.
The exit trap and the unit's `ExecStopPost` both restore the worker when this
marker is present. Check the service journal for the exact-session scan receipt
and confirm that the ordinary worker is active afterward:

```sh
sudo journalctl -u signalforge-massive-paper-recovery.service -n 40
systemctl is-active signalforge-worker.service
```

Use the receipt's market date and scope to verify the downstream evening books.
An audited scan can have no qualifying candidates. A missed or out-of-window
session stays missed and keeps its original history.

## Recover inputs after a missed session

Keep late vendor responses in a separate private archive with their actual
acquisition times. Use a packet with mode `late_predecessor_data_only`,
the exact missed date, decoder digest, frozen plan and one licensed adjusted
response per symbol. Keep this packet outside the on-time staging directory.

`scripts/massive_predecessor_repair.py` validates a late packet against the same
decoder, canonical database and enrolled scan groups. Pass the installed
helper, runtime environment, release and database paths, study root, packet,
and decoder path and SHA-256. The default invocation checks coverage without
writing. During the next exchange session from 17:35 until 20:15 Eastern,
`--apply` appends only missing source bars and records actual ingestion time
and the packet digest. A conflicting stored bar or existing recorded approval
for the missed session stops the repair.

The repair records an ingestion and audit entry. Verify original cohorts and
the missing-session record against their respective collectors before the
normal on-time source timer runs. Use the next session's real scan evidence to
verify the next briefing and comparisons.
