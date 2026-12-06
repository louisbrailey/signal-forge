"""Windows desktop watchdog and Chrome launcher for an existing paper study."""

import argparse
import ctypes
import html
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import winreg
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
STATUS = ROOT / "keep-alive.html"
SYSTEM32 = Path(os.environ["SYSTEMROOT"]) / "System32"
PAPER_CONSOLE = "http://127.0.0.1:8787/paper-console"
SERVICES = (
    "signalforge-api.service",
    "signalforge-worker.service",
    "signalforge-kronos-shadow.service",
    "signalforge-kronos-comparison.service",
    "signalforge-llm-bridge.service",
)
ANCHOR_QUERY = (
    "$ErrorActionPreference='Stop'; "
    "$task=Get-ScheduledTask -TaskName 'Signal Forge WSL Anchor'; "
    "$task.State.ToString()"
)
ANCHOR_START = "Start-ScheduledTask -TaskName 'Signal Forge WSL Anchor' -ErrorAction Stop"


def run(executable: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - Windows and WSL operations use fixed executable paths
        [str(executable), *args],
        creationflags=subprocess.CREATE_NO_WINDOW,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=12,
        text=True,
        check=False,
    )


def anchor_state(*, start: bool) -> str:
    powershell = SYSTEM32 / "WindowsPowerShell/v1.0/powershell.exe"
    state = run(powershell, "-NoProfile", "-NonInteractive", "-Command", ANCHOR_QUERY)
    if state.returncode:
        return "Unavailable"
    label = state.stdout.strip()
    if label == "Ready" and start:
        result = run(powershell, "-NoProfile", "-NonInteractive", "-Command", ANCHOR_START)
        return "Unavailable" if result.returncode else "Starting"
    return label


def systemctl(*args: str) -> subprocess.CompletedProcess[str]:
    return run(
        SYSTEM32 / "wsl.exe",
        "--distribution",
        "Ubuntu",
        "--user",
        "root",
        "--exec",
        "/usr/bin/systemctl",
        *args,
    )


def dashboard_state() -> str:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8787/readyz", timeout=4) as response:
            ready = json.load(response)
        if isinstance(ready, dict) and ready.get("status") == "ok":
            return "Ready, kill switch engaged" if ready.get("kill_switch_active") else "Ready"
    except (urllib.error.URLError, OSError, ValueError):
        pass
    return "Unavailable"


def write_atomic(path: Path, content: str) -> None:
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=path.name + ".", delete=False
    ) as stream:
        temporary = Path(stream.name)
        stream.write(content)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def render_status(healthy: bool, anchor: str, dashboard: str, states: list[str]) -> str:
    now = datetime.now().astimezone()
    heading = "Study services healthy" if healthy else "Check study services"
    entries = [
        ("Windows WSL anchor", anchor),
        ("Paper Console", dashboard),
        *zip(SERVICES, states, strict=True),
    ]
    rows = "\n".join(
        f"<tr><th>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>" for k, v in entries
    )
    checked = int(now.timestamp() * 1000)
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="refresh" content="30"><title>Signal Forge Keep Alive</title>
<style>
body{{font:16px system-ui;color:#1c2734;background:#f3f6f9;
  max-width:44rem;margin:3rem auto;padding:0 1rem}}
main{{background:white;border:1px solid #c8d3df;border-radius:.75rem;padding:1.5rem}}
th,td{{text-align:left;padding:.55rem 1rem;border-top:1px solid #d9e2ec}}
table{{border-collapse:collapse;width:100%}}
a{{color:#1652a1}} #status{{font-weight:650}}
</style>
<main><h1>Signal Forge Keep Alive</h1><p id="status">{heading}</p>
<p>Last check at <time datetime="{now.isoformat()}">{now:%Y-%m-%d %H:%M:%S %Z}</time>.</p>
<table><tbody>{rows}</tbody></table>
<p><a href="{PAPER_CONSOLE}">Open the Signal Forge Paper Console</a></p></main>
<script>
if (Date.now() - {checked} > 180000) {{
  document.getElementById('status').textContent = 'Keep Alive check is overdue';
}}
</script>
</html>"""


def watchdog(proof: Path | None) -> int:
    anchor = "Unavailable"
    try:
        anchor = anchor_state(start=proof is None)
        states = systemctl("is-active", *SERVICES).stdout.split()
        to_start = [
            unit
            for unit, state in zip(SERVICES, states, strict=False)
            if state in {"inactive", "failed"}
        ]
        if len(states) == len(SERVICES) and to_start and proof is None:
            systemctl("start", "--no-block", *to_start)
            states = systemctl("is-active", *SERVICES).stdout.split()
    except (OSError, subprocess.TimeoutExpired):
        states = []
    if len(states) != len(SERVICES):
        states = ["Unknown"] * len(SERVICES)
    dashboard = dashboard_state()
    healthy = all(state == "active" for state in states) and dashboard.startswith("Ready")
    if proof is not None:
        session_id = ctypes.c_uint()
        ok = ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(session_id))
        write_atomic(
            proof, json.dumps({"Healthy": healthy and bool(ok), "SessionId": session_id.value})
        )
    else:
        healthy = healthy and anchor in {"Running", "Starting"}
        write_atomic(STATUS, render_status(healthy, anchor, dashboard, states))
    return 0 if healthy else 1


def chrome_path() -> Path:
    key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            path = Path(winreg.QueryValue(hive, key))
            if path.is_file():
                return path
        except OSError:
            continue
    raise FileNotFoundError("Google Chrome was not found in Windows App Paths")


def open_chrome() -> int:
    chrome = chrome_path()
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        if STATUS.is_file() and dashboard_state().startswith("Ready"):
            break
        time.sleep(3)
    subprocess.Popen(  # noqa: S603 - uses installed Chrome and fixed local URLs
        [str(chrome), "--new-window", STATUS.as_uri(), PAPER_CONSOLE],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("watch", "open", "check-chrome"))
    parser.add_argument("--probe", type=Path)
    args = parser.parse_args()
    if args.command == "check-chrome":
        print(chrome_path())
        return 0
    if args.command == "open":
        return open_chrome()
    return watchdog(args.probe)


if __name__ == "__main__":
    sys.exit(main())
