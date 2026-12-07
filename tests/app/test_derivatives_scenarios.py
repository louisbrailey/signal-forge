"""Authenticated, offline derivatives calculators and their cost assumptions."""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from signalforge.futures_scenario import FuturesInputs, calculate_scenario
from signalforge.options.spreads import SpreadInputs, analyze_spread


@pytest.mark.parametrize(
    ("right", "long_strike", "short_strike", "net_debit", "expected_break_even"),
    [
        ("call", 100, 105, 2, 102.05),
        ("put", 105, 100, 2, 102.95),
        ("call", 105, 100, -2, 101.95),
        ("put", 100, 105, -2, 103.05),
    ],
)
def test_vertical_costs_and_expiry_match_the_modeled_curve_at_zero_dte(
    right: str, long_strike: int, short_strike: int, net_debit: int, expected_break_even: float
) -> None:
    result = analyze_spread(
        SpreadInputs.model_validate(
            {
                "right": right,
                "long_strike": long_strike,
                "short_strike": short_strike,
                "net_debit": net_debit,
                "round_trip_fee": 5,
                "contracts": 2,
                "days_remaining": 0,
            }
        )
    )
    assert result.break_even == pytest.approx(expected_break_even)
    assert result.max_expiry_loss == (410 if net_debit > 0 else 610)
    assert result.best_expiry_pnl == (590 if net_debit > 0 else 390)
    assert result.expiry_curve == result.modeled_curve
    assert result.vega_per_vol_point == 0
    assert result.gamma == 0


def test_spread_carry_changes_theoretical_value_without_changing_expiry_payoff() -> None:
    base = analyze_spread(SpreadInputs(days_remaining=365))
    yield_shock = analyze_spread(SpreadInputs(days_remaining=365, dividend_yield_pct=5))
    rate_shock = analyze_spread(SpreadInputs(days_remaining=365, risk_free_rate_pct=8))

    assert yield_shock.modeled_pnl_at_spot < base.modeled_pnl_at_spot
    assert rate_shock.modeled_pnl_at_spot > base.modeled_pnl_at_spot
    assert yield_shock.expiry_curve == rate_shock.expiry_curve == base.expiry_curve


def test_futures_short_uses_contract_ticks_and_round_trip_costs() -> None:
    result = calculate_scenario(
        FuturesInputs(
            product="M2K",
            side="short",
            entry=Decimal("2401.1"),
            exit=Decimal("2400.2"),
            round_trip_fees=Decimal("1.60"),
            contracts=2,
            slippage_ticks_per_side=1,
            adverse_ticks=12,
            loss_budget=Decimal("24"),
        )
    )
    assert result.favorable_ticks == 9
    assert result.notional == Decimal("24011")
    assert result.gross_pnl == Decimal("9")
    assert result.fees == Decimal("3.20")
    assert result.slippage == Decimal("2")
    assert result.net_pnl == Decimal("3.80")
    assert result.break_even_ticks == 6
    assert result.stressed_loss == Decimal("17.20")
    assert result.stressed_budget_remaining == Decimal("6.80")
    assert result.contracts_within_stress_budget == 2


def test_derivatives_pages_render_results_and_refuse_invalid_terms(
    registered_client: TestClient,
) -> None:
    spread = registered_client.get("/options/spreads?round_trip_fee=5&days_remaining=10")
    assert spread.status_code == 200
    assert "102.05" in spread.text and "modeled P&amp;L" in spread.text
    assert "Gamma" in spread.text
    impossible = registered_client.get("/options/spreads?net_debit=6")
    assert impossible.status_code == 200 and "smaller than the spread width" in impossible.text
    assert "Maximum expiration loss" not in impossible.text
    futures = registered_client.get(
        "/futures?round_trip_fees=1.50&slippage_ticks_per_side=1&loss_budget="
    )
    assert futures.status_code == 200 and "$+21.00" in futures.text
    assert "Stressed loss after costs" in futures.text
    assert "Budget after stressed loss" not in futures.text
    exhausted = registered_client.get("/futures?loss_budget=0")
    assert exhausted.status_code == 200 and "$-25.00" in exhausted.text
    off_tick = registered_client.get("/futures?entry=6000.01")
    assert off_tick.status_code == 200 and "multiples of 0.25 points" in off_tick.text
    assert "Net P&amp;L" not in off_tick.text


def test_derivatives_pages_require_sign_in(client: TestClient) -> None:
    for route in ("/options/spreads", "/futures"):
        response = client.get(route, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"].startswith("/login")
