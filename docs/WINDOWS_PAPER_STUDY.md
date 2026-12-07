# Signal Forge paper study on Windows

The desktop runs the paper study in the Windows user's WSL 2 Ubuntu distribution. Ubuntu systemd manages the API, worker, Kronos shadow, Kronos comparisons, and local model bridge. It also manages the grouped grid input refresh and the funded collector timers. Chrome is the display. The Windows WSL anchor holds the distribution open, and Keep Alive checks the services periodically.

## Open and verify the desktop

- Use the **Signal Forge and Keep Alive** desktop shortcut for both Chrome tabs. The [Paper Console](http://127.0.0.1:8787/paper-console) shows simulated operations. Keep Alive shows the Windows anchor, Linux service states, and the last check. It flags checks older than three minutes.
- The same launcher opens Chrome after Windows sign-in. The browser may take up to 90 seconds to open while WSL starts.
- To verify headless collection, check the worker's heartbeat and inspect the exact-session grouped archive, grid result, Kronos comparison batches, and funded collection in the runtime. An open tab alone cannot verify a collected session.
- Check uptime while the PC is plugged in. Windows sleep, power loss, networking, and provider outages can interrupt data collection. Use the task history and the study ledgers to identify any gaps.

## Install on an existing desktop host

Run from the repository in PowerShell 7 under the Windows account that owns the Ubuntu distribution. The installer expects the existing **Signal Forge WSL Anchor** and **Signal Forge Keep Alive** tasks and the installed Python used by Keep Alive. It preserves task definitions in a timestamped backup under the current user's local Signal Forge data folder. Existing power and browser settings are preserved.

```powershell
.\deploy\windows\install-paper-desktop.ps1
```

The watchdog starts the configured WSL anchor if it is ready to run and requests startup for any known study service that is inactive or failed. It leaves Linux service restart policy, the kill switch, and the pinned release in place. The service list and readiness response are the only data written to the local status page.

### Start collection before Windows sign-in

Microsoft requires an administrator to register Windows boot triggers. Open an elevated PowerShell 7 under the same Windows account that owns Ubuntu and run the boot option. [Microsoft Task Scheduler boot trigger documentation](https://learn.microsoft.com/en-us/windows/win32/taskschd/boottrigger)

```powershell
.\deploy\windows\install-paper-desktop.ps1 -EnableBootRecovery
```

The installer first checks whether a limited, non-interactive task can access WSL and the local API. If that probe succeeds, the tasks start at Windows boot under the same account using Task Scheduler's S4U logon type. The existing logon and periodic triggers are retained. Chrome still opens at interactive sign-in. To verify end to end, plan a reboot outside the collection window, wait at the sign-in screen, then compare the system boot time, Task Scheduler history, the Keep Alive status timestamp, and the WSL worker heartbeat. A successful on-demand probe is insufficient to verify a cold boot.

## Protect study continuity

- Keep credentials, active databases, and private logs local. Produce backups through SQLite's consistent backup interface. Validate a restore before designating a different host.
- Run one writer per study. The grid book is separate from approval-scoped equity paper, the two Kronos comparisons, and the funded simulation.
- Use the trading session date and collection time together when diagnosing late inputs. Keep original ledger entries and record timing exceptions with the evidence.
- A source worker upgrade changes strategy-version provenance. Follow the [worker reliability release boundary](WORKER_RELIABILITY_RELEASE.md) before deploying any code changes during a frozen comparison.
- Review the [November 28 checkpoint](PAPER_STUDY_CHECKPOINT_2026-11-28.md) for collection results and the first round of fixes.

### Exact-session grid collection

The Ubuntu desktop grid collector uses the archive for the current NYSE
session and the immediately preceding session. The preceding archive has to
exist before the current session opens. The collector verifies both archive
checksums and the session dates stamped in the vendor rows. It adds only
missing normalized inputs for those two sessions and evaluates only ranked
symbols whose stored open and prior close agree with the archived prices.
This is an after-close paper evaluation of the session open, with the actual
collection time recorded separately.

Deploy `deploy/systemd/signalforge-grid-collector.{service,timer}` on the
existing Ubuntu desktop installation. Check out its reviewed source at
`/home/signalforge/grid-collection` and set `GRID_FIRST_SESSION` to the
first eligible session in `/etc/signalforge/grid-collector.env`. Keep the
universe at `grid_universe_top1000.held.json` to fence off the old worker's
grid job. Use the timer or service to run the collector under its file lock.
The grouped input refresh must continue archiving data through the evening
to cover late publication. The grid input refresh timer drop-in adds two
retries after its existing evening fetch.

Verify the service journal and the `grid.session_collected` audit row for
the expected exchange date. The receipt reports exact input pairs, check
times, source revision, evaluations, and any simulated fills. The receipt
and paper results commit in one transaction, so a repeated timer run leaves
the completed session alone. Missing exact-session inputs produce a
waiting status. Previous sessions remain in their original evidence.
