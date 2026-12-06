"""Opening-price admission for diagnostics using the frozen daily engine."""

from __future__ import annotations

from math import isfinite

from signalforge.backtest.costs import CostModel
from signalforge.backtest.engine import BacktestOutcome, EntrySignal, SignalFn, run_backtest
from signalforge.data.series import PriceSeries
from signalforge.domain import Direction


def _valid_open_bracket(sig: EntrySignal, direction: int, opening: float, fill: float) -> bool:
    for price in (opening, fill):
        stop_distance = direction * (price - sig.stop_price)
        if not isfinite(stop_distance) or stop_distance <= 0:
            return False
        if sig.target_price is not None:
            target_distance = direction * (sig.target_price - price)
            if not isfinite(target_distance) or target_distance <= 0:
                return False
    return True


def run_opening_bracket_replay(
    series: PriceSeries,
    signal_fn: SignalFn,
    *,
    cost_model: CostModel,
    spread_bps: float,
    warmup: int,
) -> tuple[BacktestOutcome, int]:
    """Apply opening-price admission and return the replay and rejection count."""
    # Daily engine fills include spread and slippage. Commission is outside its R model.
    half_spread = spread_bps / 2 if cost_model.half_spread_fill_penalty else 0.0
    opening_cost_fraction = (cost_model.slippage_bps + half_spread) / 10_000.0
    skipped = 0

    def admit_at_open(visible: PriceSeries, t: int) -> EntrySignal | None:
        nonlocal skipped
        signal = signal_fn(visible, t)
        if signal is None:
            return None
        # The strategy has already decided using the close. Observe the next
        # opening price only for entry admission, never for signal generation.
        opening = float(series.open[t + 1])
        direction = 1 if signal.direction is Direction.LONG else -1
        fill = opening * (1 + direction * opening_cost_fraction)
        if _valid_open_bracket(signal, direction, opening, fill):
            return signal
        skipped += 1
        return None

    outcome = run_backtest(
        series, admit_at_open, cost_model=cost_model, spread_bps=spread_bps, warmup=warmup
    )
    return outcome, skipped
