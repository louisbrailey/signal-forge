"""Hypothetical same-expiry equity option verticals with two standard legs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

from signalforge.options.blackscholes import greeks


class SpreadInputs(BaseModel):
    right: Literal["call", "put"] = "call"
    spot: float = Field(default=100, ge=0.01, le=1_000_000)
    long_strike: float = Field(default=100, ge=0.01, le=1_000_000)
    short_strike: float = Field(default=105, ge=0.01, le=1_000_000)
    net_debit: float = Field(default=2, ge=-1_000_000, le=1_000_000)
    contracts: int = Field(default=1, ge=1, le=100)
    round_trip_fee: float = Field(default=0, ge=0, le=1_000)
    days_remaining: int = Field(default=30, ge=0, le=3650)
    iv_pct: float = Field(default=25, ge=0.01, le=500)
    risk_free_rate_pct: float = Field(default=4, ge=-5, le=25)
    dividend_yield_pct: float = Field(default=0, ge=0, le=25)


@dataclass(frozen=True, slots=True)
class SpreadAnalysis:
    best_expiry_pnl: float
    max_expiry_loss: float
    break_even: float | None
    modeled_pnl_at_spot: float
    delta: float
    gamma: float
    theta_per_day: float
    vega_per_vol_point: float
    expiry_curve: list[tuple[float, float]]
    modeled_curve: list[tuple[float, float]]


def analyze_spread(inputs: SpreadInputs) -> SpreadAnalysis:
    call = inputs.right == "call"
    direction = 1 if call else -1
    width = round(direction * (inputs.short_strike - inputs.long_strike), 8)
    debit = inputs.net_debit
    if width == 0 or not min(0, width) < debit < max(0, width):
        raise ValueError(
            "Enter distinct strikes and a net debit or credit consistent with the legs. "
            "Its absolute value must be smaller than the spread width."
        )

    shares = inputs.contracts * 100
    effective_debit = debit + inputs.round_trip_fee / 100
    best = round((max(0, width) - effective_debit) * shares, 2)
    worst = round((min(0, width) - effective_debit) * shares, 2)
    near_strike = (
        min(inputs.long_strike, inputs.short_strike)
        if call
        else max(inputs.long_strike, inputs.short_strike)
    )
    break_even = None
    if best > 0:
        break_even = near_strike + direction * effective_debit * (1 if width > 0 else -1)

    # Include both kinks even when the user enters a spot far from the strikes.
    low = min(inputs.spot, inputs.long_strike, inputs.short_strike) * 0.9
    high = max(inputs.spot, inputs.long_strike, inputs.short_strike) * 1.1
    prices = sorted(
        {inputs.spot, inputs.long_strike, inputs.short_strike}
        | {low + (high - low) * index / 80 for index in range(81)}
    )
    expiry_curve: list[tuple[float, float]] = []
    modeled_curve: list[tuple[float, float]] = []
    years = inputs.days_remaining / 365
    volatility = inputs.iv_pct / 100
    rate = inputs.risk_free_rate_pct / 100
    dividend_yield = inputs.dividend_yield_pct / 100

    def leg_values(spot: float) -> tuple[float, float, float, float, float]:
        long = greeks(
            spot, inputs.long_strike, years, rate, volatility, call=call, q=dividend_yield
        )
        short = greeks(
            spot, inputs.short_strike, years, rate, volatility, call=call, q=dividend_yield
        )
        return (
            long.price - short.price,
            (long.delta - short.delta) * shares,
            (long.gamma - short.gamma) * shares,
            (long.theta_per_day - short.theta_per_day) * shares,
            (long.vega_per_vol_point - short.vega_per_vol_point) * shares,
        )

    for price in prices:
        long_payoff = max(0.0, direction * (price - inputs.long_strike))
        short_payoff = max(0.0, direction * (price - inputs.short_strike))
        expiry_curve.append((price, (long_payoff - short_payoff - effective_debit) * shares))
        modeled_curve.append((price, (leg_values(price)[0] - effective_debit) * shares))

    mark, delta, gamma, theta, vega = leg_values(inputs.spot)
    return SpreadAnalysis(
        best_expiry_pnl=best,
        max_expiry_loss=-worst,
        break_even=break_even,
        modeled_pnl_at_spot=round((mark - effective_debit) * shares, 2),
        delta=delta,
        gamma=gamma,
        theta_per_day=theta,
        vega_per_vol_point=vega,
        expiry_curve=expiry_curve,
        modeled_curve=modeled_curve,
    )
