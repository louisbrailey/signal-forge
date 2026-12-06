"""Compare opening-fill policies on a fixed, previously examined equity sample."""

from __future__ import annotations

import argparse
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date
from hashlib import sha256
from math import isfinite
from pathlib import Path
from statistics import mean

from signalforge.backtest.costs import CostModel
from signalforge.backtest.engine import SimTrade, run_backtest
from signalforge.data.calendar import sessions
from signalforge.data.series import PriceSeries
from signalforge.domain import Horizon
from signalforge.research.opening_bracket import run_opening_bracket_replay
from signalforge.research.regime import regime_lookup
from signalforge.research.strategies.base import signal_fn_for
from signalforge.research.strategies.trend_continuation import TrendContinuation

START = date(2024, 9, 9)
END = date(2025, 9, 5)
CORE_SCOPE = "universe_24_ex_meta"
WIDE_SCOPE = "research_150_massive_10y_presealed_sel"


def load_sample(
    path: Path, snapshot: str, expected_symbols: int
) -> tuple[dict[str, PriceSeries], list[str], str]:
    days = sessions(START, END)
    eligible = {day.isoformat(): day for day in days}
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        snapshots = db.execute(
            "SELECT symbols_json FROM data_snapshot WHERE key=?", (snapshot,)
        ).fetchall()
        if len(snapshots) != 1:
            raise ValueError(f"Expected one {snapshot} universe")
        symbols: list[str] = sorted(set(json.loads(snapshots[0][0])))
        if len(symbols) != expected_symbols or "SPY" not in symbols:
            raise ValueError(f"Expected {expected_symbols} symbols including SPY for {snapshot}")
        rows_by_symbol: dict[str, list[tuple[date, float, float, float, float, float]]] = (
            defaultdict(list)
        )
        for symbol in symbols:
            records = db.execute(
                """SELECT b.session_date, b.open, b.high, b.low, b.close, b.volume, b.adj_close
                   FROM ohlcv_daily b JOIN instrument i ON i.id=b.instrument_id
                   WHERE i.symbol=? AND b.source='massive' AND b.is_simulated=0
                     AND b.session_date BETWEEN ? AND ?
                   ORDER BY b.session_date""",
                (symbol, START.isoformat(), END.isoformat()),
            )
            for day, opening, high, low, raw_close, volume, adjusted in records:
                close = raw_close if adjusted is None else adjusted
                prices = (opening, high, low, raw_close, close)
                if day in eligible and all(isfinite(price) and price > 0 for price in prices):
                    scale = close / raw_close
                    rows_by_symbol[symbol].append(
                        (eligible[day], opening * scale, high * scale, low * scale, close, volume)
                    )

    matched = {
        symbol: rows for symbol, rows in rows_by_symbol.items() if tuple(r[0] for r in rows) == days
    }
    if "SPY" not in matched or len(matched) < 2:
        raise ValueError("Exact session coverage required for SPY and at least one other symbol")
    digest = sha256(json.dumps(matched, sort_keys=True, default=str).encode()).hexdigest()
    return (
        {symbol: PriceSeries.from_bars(symbol, rows) for symbol, rows in matched.items()},
        sorted(set(symbols) - matched.keys()),
        digest,
    )


def summarize(trades: list[SimTrade], skipped: int) -> dict[str, int | float | None]:
    stop_winners = [
        trade.pnl_r
        for trade in trades
        if trade.entry_date == trade.exit_date and trade.exit_reason == "stop" and trade.pnl_r > 0
    ]
    return {
        "trades": len(trades),
        "skipped_open_brackets": skipped,
        "profitable_entry_bar_stops": len(stop_winners),
        "profitable_entry_bar_stops_total_r": round(sum(stop_winners), 6),
        "mean_r": round(mean(trade.pnl_r for trade in trades), 6) if trades else None,
        "total_r": round(sum(trade.pnl_r for trade in trades), 6),
    }


def replay(
    price_series: dict[str, PriceSeries], horizons: tuple[Horizon, ...]
) -> dict[str, dict[str, int | float | None]]:
    regimes = regime_lookup(price_series["SPY"])
    results = {}
    for horizon in horizons:
        signal = signal_fn_for(
            TrendContinuation(horizon), regime_by_date=regimes, allow_short=False
        )
        for cost, slip, spread in (("base", 3.0, 5.0), ("stress", 10.0, 10.0)):
            model = CostModel(slippage_bps=slip)
            legacy_trades: list[SimTrade] = []
            checked_trades: list[SimTrade] = []
            skipped = 0
            for series in price_series.values():
                legacy = run_backtest(
                    series, signal, cost_model=model, spread_bps=spread, warmup=30
                )
                checked, count = run_opening_bracket_replay(
                    series, signal, cost_model=model, spread_bps=spread, warmup=30
                )
                legacy_trades.extend(legacy.trades)
                checked_trades.extend(checked.trades)
                skipped += count
            results[f"{horizon.value}/{cost}/legacy"] = summarize(legacy_trades, 0)
            results[f"{horizon.value}/{cost}/opening_bracket"] = summarize(checked_trades, skipped)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    args = parser.parse_args()
    scopes = {}
    for scope, count, horizons in (
        (CORE_SCOPE, 24, (Horizon.SHORT_SWING, Horizon.MEDIUM_SWING)),
        (WIDE_SCOPE, 150, (Horizon.MEDIUM_SWING,)),
    ):
        price_series, missing, digest = load_sample(args.database, scope, count)
        scopes[scope] = {
            "symbols_with_complete_data": len(price_series),
            "excluded_incomplete_symbols": missing,
            "input_sha256": digest,
            "results": replay(price_series, horizons),
        }
    print(
        json.dumps(
            {
                "window": [START.isoformat(), END.isoformat()],
                "scopes": scopes,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
