![Signal Forge — transparent research and measured decisions](docs/assets/signal-forge-banner.svg)

# Signal Forge

Human-confirmed production broker commands are documented in
[Operator broker access](docs/BROKER_ACCESS.md); supported capabilities and
provider-granted permissions are reported separately.

A **local-first, paper-trading-only** market-research and trade-recommendation
platform for a single user. It ingests licensed market data, searches a
conservative U.S. instrument universe for statistically tested trade candidates,
and produces **transparent, ranked, evidence-based long / short / avoid**
recommendations across four independent holding-period horizons (≈1 hour to
6 months). Every recommendation is paper-traded and explained; every decision is
logged; the system continuously measures whether it has any **out-of-sample**
predictive value.

> **This is research, simulation, alerting, and education software. It is not
> financial advice, and execution is disabled by default. Sandbox strategy orders require arming; production operations require separate explicit per-action confirmation (ADR 0006).** See [DISCLAIMER.md](DISCLAIMER.md).

## Explore the project

[Architecture](ARCHITECTURE.md) · [Operating guide](docs/PAPER_OPERATIONS.md) · [Methodology](docs/METHODOLOGY.md) · [Next steps](docs/NEXT_STEPS_2026-11-02.md)

```mermaid
flowchart LR
    A[Licensed market data] --> B[Timestamped observations]
    B --> C[Deterministic strategies]
    C --> D[Quality and risk gates]
    D --> E[Paper simulation]
    E --> F[Journal and evaluation]
    B --> G[Isolated Kronos research]
```

The diagram describes the research loop. Broker access, where configured, has its own explicit authorization and execution controls. Research results do not establish future profitability.

## What it will not do

- Broker access is confined to the execution boundary. Production operations
  require separate account binding and explicit confirmation of exact saved terms;
  the automated strategy cycle remains paper/sandbox-only. Credentials are supplied
  by the operator out of band and are never stored by the execution layer.
- No browser automation of any brokerage or trading venue; no scraping of sites
  that prohibit it; no unofficial/reverse-engineered brokerage APIs.
- No LLM deciding entries, exits, or position size — those are deterministic,
  version-controlled code. An LLM may only rephrase deterministic facts, and only
  when its output is grounded in those facts.
- Account data import is **manual CSV only**, offline, for analytics.
- An **emergency kill switch** halts polling, scheduled jobs, alerts, and
  paper-trade creation immediately.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the design and the safety invariants
(S1–S12), [docs/METHODOLOGY.md](docs/METHODOLOGY.md) for the verified data
entitlement, pipeline, evaluation method, coverage, and honest limitations,
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for local vs always-on operation,
[reports/EXTENDED_HISTORY_RESULTS.md](reports/EXTENDED_HISTORY_RESULTS.md) for the
10-year frozen-strategy results, and
[docs/architecture-diagram.md](docs/architecture-diagram.md) for diagrams.

## Status — Phase 1 MVP complete

Local end-to-end research loop on daily data: ingest → scan → ranked candidates
with full evidence → paper trade → journal → daily briefing, with a kill switch,
data-freshness labelling, and an alert policy engine. Deployed on SQLite with an
in-process scheduler and a server-rendered HTMX dashboard. **On the shipped
fixture data every candidate is `NO TRADE`** — the intended result: no baseline
strategy has positive out-of-sample expectancy net of costs, so none is promoted
and none alerts.

## Paper operations and Kronos research

The [November 8 evidence audit](reports/STRATEGY_EVIDENCE_AUDIT_2026-11-08.md)
distinguishes current strategies from superseded versions and missing tests.
Strategy Lab shows saved source, window, cost assumptions and confidence limits;
unknown legacy provenance stays unknown. To inspect an existing SQLite database
without modifying it, use
`PYTHONPATH=src uv run python scripts/strategy_evidence_audit.py /path/to/signalforge.sqlite`.

See [Paper Operations](docs/PAPER_OPERATIONS.md) for current startup and monitoring,
and the [October 2 verification report](reports/PAPER_RELEASE_2026-10-02.md) for
observed trades, Kronos comparisons, checks and remaining limitations.
The [Windows paper study runbook](docs/WINDOWS_PAPER_STUDY.md) describes desktop
startup, Keep Alive and recovery checks. The [November 28 study checkpoint](docs/PAPER_STUDY_CHECKPOINT_2026-11-28.md)
records the first three shared collection sessions and the changes they support.
The authenticated `/paper-console` shows actual simulated decisions and account
state with automatic refresh. `/kronos` offers offline historical replay from
stored Massive bars, baseline comparisons, saved experiments, and JSON export.
Kronos never changes trade decisions. Legacy paper-accounting limitations are
explicitly disclosed in the operations guide and dashboard.

## Requirements

- macOS / Linux
- [`uv`](https://docs.astral.sh/uv/) — manages Python 3.12 and the virtualenv
- No Node, Docker, Postgres, or Redis for Phase 1

## Quick start

```bash
cp .env.example .env            # optional for local dev; set APP_ENCRYPTION_KEY for stable sessions
uv sync                         # venv + runtime + dev deps (add --extra llm for the narrative)
uv run alembic upgrade head     # create the SQLite schema
uv run signalforge seed         # load clearly-labelled SIMULATED demo data
uv run signalforge backtest-report   # backtests + reports/ + backtest_metric rows
uv run signalforge scan --horizon SHORT_SWING
uv run signalforge scan --horizon MEDIUM_SWING
make dev                        # dashboard on http://127.0.0.1:8787
```

Open the dashboard, create the single local account on first run, then explore
Overview / Scanner / Briefing / Portfolio / Strategy Lab / Journal / Settings.

## Commands

| Command | What |
|---|---|
| `make dev` | Dashboard (+ scheduler if `APP_RUN_SCHEDULER=true`) |
| `make test` / `make safety` | Full suite / just the S1–S10 invariant tests |
| `make lint` | Ruff + Black + mypy + import-linter |
| `make migrate` / `make downgrade` | Alembic up / down |
| `signalforge seed` | SIMULATED demo data (idempotent) |
| `signalforge providers verify` | Probe provider entitlements (read-only; never prints secrets) |
| `signalforge data discover-history` | Binary-search the provider's real history depth |
| `signalforge data ingest-history [--since …] [--resume N]` | Incremental, idempotent, audited deep-history ingest |
| `signalforge data validate` / `data coverage` | Data-quality pass / per-symbol coverage |
| `signalforge ingest [--provider stooq]` | Fetch recent daily bars (kill-switch guarded) |
| `signalforge backtest-report` | Backtests → `reports/` + DB metrics |
| `signalforge backtest-extended` | Frozen-strategy 10y backtest: train / walk-forward / sealed test / regimes / benchmark → `reports/EXTENDED_HISTORY_RESULTS.md` |
| `signalforge options ingest\|simulate` | Read-only options data / education payoff simulators (no execution) |
| `signalforge news ingest\|summarize` | Licensed read-only news / AI summary (never drives a recommendation) |
| `signalforge notify test-discord --yes` | Send one Discord test message (no policy, no paper trade) |
| `signalforge universe` | Preview the conservative liquid-universe screen |
| `signalforge strategy-health` / `sensitivity <k>` / `calibrate <k>` | Health monitor / parameter grid / probability calibration |
| `signalforge scan --horizon …` | Run + persist one horizon's scan |
| `signalforge briefing` | Build today's briefing (LLM narrative if configured) |
| `signalforge alerts` | Evaluate + dispatch alerts (nothing until enabled in Settings) |
| `signalforge paper accept\|mtm\|snapshot` | Paper ledger (SIMULATED — no order placed) |
| `signalforge portfolio import <csv>` / `analytics` | Offline CSV import + exposure |
| `signalforge run-scheduler` / `run-job <name>` | Background jobs |
| `signalforge killswitch on\|off\|status` | Emergency stop |
| `./backup.sh [--encrypt]` / `signalforge restore <path>` | Local DB backup / restore |

## Data providers

- **`fixture`** (default): deterministic, offline, `HISTORICAL` / `SIMULATED`.
  Every value is labelled simulated; nothing is ever shown as "live".
- **`stooq`**: free end-of-day CSV, `END_OF_DAY`, no API key. Split-adjusted
  close only; survivorship bias in free history — both surfaced in the UI.
- A paid real-time provider slots in behind the same adapter interface in
  Phase 3; `latency_category=REALTIME` and "live" labels unlock only with a
  confirmed entitlement.

## Layout

```
src/signalforge/     application package (see ARCHITECTURE.md §4.1)
tests/               unit / integration / safety (S1–S10) / app
reports/             committed backtest / walk-forward reports per strategy version
docs/decisions/      lightweight ADRs
data/                local runtime state — gitignored
```

## Security

Secrets come only from `.env` / the environment, are wrapped in `SecretStr`,
redacted from logs, and never persisted or shown in the UI (Settings shows
set / not-set only). See [SECURITY.md](SECURITY.md).

## Subscription context

See [Subscription workflow](docs/SUBSCRIPTION_WORKFLOW.md) for verified endpoint access,
currency/gold/index/futures context, conservative latency labels and research limits.
Run `uv run signalforge providers refresh-context` to update the bounded context panel
and briefing inputs. It does not create trades or change strategy decisions.

### Isolated Kronos comparison books

The explicit, offline-data experiment CLI is documented in
[the frozen comparison plan](docs/KRONOS-COMPARISON-PLAN.md). It creates three
private accounts per approved daily strategy/horizon (baseline, Kronos filter,
and matched-selection control), uses the existing paper ledger, and reads the
operating database without writing to it. It is not registered with the worker
or dashboard. Results remain sealed until the predefined final analysis; this
is research infrastructure, not evidence of improved profitability.
