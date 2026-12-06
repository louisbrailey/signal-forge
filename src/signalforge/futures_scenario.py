"""Offline round-trip scenarios for outright CME equity index futures."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Product = Literal["MES", "MNQ", "M2K", "MYM", "ES", "NQ", "RTY", "YM"]


@dataclass(frozen=True, slots=True)
class ContractSpec:
    tick_size: Decimal
    dollars_per_point: Decimal

    @property
    def tick_value(self) -> Decimal:
        return self.tick_size * self.dollars_per_point


# CME equity index futures specs. Calendar spreads have different tick rules.
CONTRACTS: dict[Product, ContractSpec] = {
    "MES": ContractSpec(Decimal("0.25"), Decimal("5")),
    "MNQ": ContractSpec(Decimal("0.25"), Decimal("2")),
    "M2K": ContractSpec(Decimal("0.10"), Decimal("5")),
    "MYM": ContractSpec(Decimal("1"), Decimal("0.50")),
    "ES": ContractSpec(Decimal("0.25"), Decimal("50")),
    "NQ": ContractSpec(Decimal("0.25"), Decimal("20")),
    "RTY": ContractSpec(Decimal("0.10"), Decimal("50")),
    "YM": ContractSpec(Decimal("1"), Decimal("5")),
}


class FuturesInputs(BaseModel):
    product: Product = "MES"
    side: Literal["long", "short"] = "long"
    entry: Decimal = Field(default=Decimal("6000"), gt=0, le=1_000_000, decimal_places=4)
    exit: Decimal = Field(default=Decimal("6005"), gt=0, le=1_000_000, decimal_places=4)
    contracts: int = Field(default=1, ge=1, le=100)
    round_trip_fees: Decimal = Field(default=Decimal("0"), ge=0, le=1_000, decimal_places=4)
    slippage_ticks_per_side: int = Field(default=0, ge=0, le=1_000)
    adverse_ticks: int = Field(default=20, ge=1, le=100_000)
    loss_budget: Decimal | None = Field(default=None, ge=0, le=10_000_000, decimal_places=2)

    @field_validator("loss_budget", mode="before")
    @classmethod
    def empty_loss_budget(cls, value: object) -> object:
        return None if value == "" else value


@dataclass(frozen=True, slots=True)
class FuturesScenario:
    favorable_ticks: int
    notional: Decimal
    gross_pnl: Decimal
    fees: Decimal
    slippage: Decimal
    net_pnl: Decimal
    break_even_ticks: int
    stressed_loss: Decimal
    stressed_budget_remaining: Decimal | None
    contracts_within_stress_budget: int | None


def calculate_scenario(inputs: FuturesInputs) -> FuturesScenario:
    spec = CONTRACTS[inputs.product]
    if inputs.entry % spec.tick_size or inputs.exit % spec.tick_size:
        raise ValueError(f"Entry and exit must be multiples of {spec.tick_size} points.")

    move = (inputs.exit - inputs.entry) if inputs.side == "long" else (inputs.entry - inputs.exit)
    favorable_ticks = int(move / spec.tick_size)
    gross = favorable_ticks * spec.tick_value * inputs.contracts
    fees = inputs.round_trip_fees * inputs.contracts
    slippage = 2 * inputs.slippage_ticks_per_side * spec.tick_value * inputs.contracts
    tick_value_all = spec.tick_value * inputs.contracts
    stress_per_contract = (
        inputs.round_trip_fees
        + (inputs.adverse_ticks + 2 * inputs.slippage_ticks_per_side) * spec.tick_value
    )
    stressed_loss = stress_per_contract * inputs.contracts
    remaining = None
    budget_contracts = None
    if inputs.loss_budget is not None:
        remaining = inputs.loss_budget - stressed_loss
        budget_contracts = int(
            (inputs.loss_budget / stress_per_contract).to_integral_value(ROUND_FLOOR)
        )
    return FuturesScenario(
        favorable_ticks=favorable_ticks,
        notional=inputs.entry * spec.dollars_per_point * inputs.contracts,
        gross_pnl=gross,
        fees=fees,
        slippage=slippage,
        net_pnl=gross - fees - slippage,
        break_even_ticks=int(((fees + slippage) / tick_value_all).to_integral_value(ROUND_CEILING)),
        stressed_loss=stressed_loss,
        stressed_budget_remaining=remaining,
        contracts_within_stress_budget=budget_contracts,
    )
