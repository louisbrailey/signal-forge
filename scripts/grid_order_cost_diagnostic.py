"""Read-only, fixed-window comparison of grid assumptions on previously seen data."""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import replace
from datetime import date
from hashlib import sha256
from math import isfinite
from pathlib import Path

from signalforge.data.calendar import sessions
from signalforge.grid.config import GridParams
from signalforge.grid.engine import (
    NONE,
    GridSeries,
    GridState,
    decide,
    execute_fill,
    run_grid_backtest,
)
from signalforge.grid.universe import load_universe

# Stop before the linked ordinary equity seal. Every symbol uses the same sessions.
START = date(2025, 1, 3)
END = date(2025, 9, 5)


def load_inputs(
    database: Path, requested: tuple[str, ...], days: tuple[date, ...]
) -> tuple[dict[str, GridSeries], str]:
    symbols = tuple(dict.fromkeys((*requested, "SPY")))
    placeholders = ",".join("?" for _ in symbols)
    source_rows: dict[str, list[tuple[str, float, float]]] = defaultdict(list)
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        query = f"""SELECT i.symbol, b.session_date, b.open, b.close, b.quality_flags
            FROM ohlcv_daily b JOIN instrument i ON i.id=b.instrument_id
            WHERE b.source='massive_grouped' AND b.is_simulated=0 AND b.is_adjusted=1
              AND b.session_date BETWEEN ? AND ? AND i.symbol IN ({placeholders})
            ORDER BY i.symbol, b.session_date"""  # noqa: S608 - placeholder count only
        bounds = (START.isoformat(), END.isoformat())
        for symbol, day, opening, close, flags in db.execute(query, (*bounds, *symbols)):
            if (
                opening is not None
                and isfinite(opening)
                and opening > 0
                and close is not None
                and isfinite(close)
                and close > 0
                and flags is not None
                and json.loads(flags) == ["asof_adjusted_not_pit"]
            ):
                source_rows[symbol].append((day, opening, close))

    expected = [day.isoformat() for day in days]
    digest = sha256()
    series = {}
    for symbol in symbols:
        rows = source_rows[symbol]
        if [row[0] for row in rows] == expected:
            digest.update(json.dumps([symbol, rows], separators=(",", ":")).encode())
            series[symbol] = GridSeries(
                symbol, days, tuple(row[1] for row in rows), tuple(row[2] for row in rows)
            )
    if "SPY" not in series or not any(symbol in series for symbol in requested):
        raise ValueError("Complete data required for SPY and the ranked universe")
    return series, digest.hexdigest()


def ranked_replay(
    series: dict[str, GridSeries],
    order: tuple[str, ...],
    days: tuple[date, ...],
    params: GridParams,
) -> tuple[float, float, float, int, int]:
    """Approximate the worker's rank-order cash, first tracking day and DB rounding."""
    cash = equity = peak = params.starting_cash
    market_value = drawdown = 0.0
    fills = 0
    states: dict[str, GridState] = {}
    for idx, day in enumerate(days[1:], start=1):
        for symbol in order:
            bars = series[symbol]
            previous = bars.close[idx - 1]
            state = states.get(symbol)
            if state is None:
                states[symbol] = GridState(symbol=symbol, anchor=round(previous, 6), tracking=True)
                continue
            state.last_close = previous
            decision = decide(
                close=previous,
                anchor=state.anchor,
                qty=state.qty,
                cost_basis=state.cost_basis,
                cash=cash,
                params=params,
            )
            if decision.action == NONE:
                if decision.reanchor:
                    state.anchor = round(previous, 6)
                continue
            trade, cash = execute_fill(
                state, decision, days[idx - 1], day, bars.open[idx], cash, params
            )
            if trade is not None:
                fills += 1
                state.qty = round(state.qty, 6)
                state.cost_basis = round(state.cost_basis, 6)
                state.anchor = round(state.anchor, 6)
        cash = round(cash, 6)
        market_value = sum(states[symbol].qty * series[symbol].close[idx] for symbol in order)
        equity = cash + market_value
        peak = max(peak, equity)
        drawdown = max(drawdown, (peak - equity) / peak)
    return equity, market_value, drawdown, fills, sum(state.qty > 0 for state in states.values())


def liquidation_pct(
    equity: float, market_value: float, positions: int, params: GridParams
) -> float:
    # The fixed scenarios use zero per-share commission. Apply the order
    # minimum once per remaining position to estimate the terminal reserve.
    reserve = market_value * params.slippage_frac + positions * params.commission_min_per_order
    return round(100 * ((equity - reserve) / params.starting_cash - 1), 4)


def spy_reference(bench: GridSeries, fraction: float, params: GridParams) -> dict[str, float]:
    cash = params.starting_cash * (1 - fraction)
    fee = params.commission_min_per_order
    slip = params.slippage_frac
    qty = (params.starting_cash * fraction - fee) / (bench.open[0] * (1 + slip))
    marks = [cash + qty * close for close in bench.close]
    peak, drawdown = params.starting_cash, 0.0
    for equity in marks:
        peak = max(peak, equity)
        drawdown = max(drawdown, (peak - equity) / peak)
    return {
        "liquidation_pct": liquidation_pct(marks[-1], marks[-1] - cash, 1, params),
        "drawdown_pct": round(100 * drawdown, 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--universe", type=Path, required=True)
    args = parser.parse_args()

    requested = tuple(load_universe(path=args.universe).symbols)
    days = sessions(START, END)
    series, digest = load_inputs(args.database, requested, days)
    order = tuple(symbol for symbol in requested if symbol in series)
    base = GridParams()
    stress = replace(base, slippage_bps=10, spread_bps=10)
    cases = {}
    for label, params in (
        ("base", base),
        ("stress", stress),
        ("stress_plus_dollar_minimum", replace(stress, commission_min_per_order=1)),
    ):
        legacy = run_grid_backtest(series, params, symbols=order)
        equity, market_value, drawdown, fills, positions = ranked_replay(
            series, order, days, params
        )
        cases[label] = {
            "legacy_liquidation_pct": liquidation_pct(
                legacy.metrics.end_equity,
                sum(p.market_value for p in legacy.positions),
                len(legacy.positions),
                params,
            ),
            "legacy_drawdown_pct": legacy.metrics.max_drawdown_pct,
            "ranked_liquidation_pct": liquidation_pct(equity, market_value, positions, params),
            "ranked_drawdown_pct": round(100 * drawdown, 4),
            "legacy_fills": legacy.metrics.n_trades,
            "ranked_fills": fills,
            "spy_full": spy_reference(series["SPY"], 1, params),
            "spy_half": spy_reference(series["SPY"], 0.5, params),
        }
    print(
        json.dumps(
            {
                "window": [START.isoformat(), END.isoformat()],
                "sessions": len(days),
                "requested": len(requested),
                "covered": len(order),
                "input_sha256": digest,
                "rank_sha256": sha256(args.universe.read_bytes()).hexdigest(),
                "cost_cases": cases,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
