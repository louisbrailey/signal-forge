# Grid order and cost diagnostic for November 28, 2026

At higher spread and slippage, the historical sell-first grid replay beat full SPY by 0.40 percentage points. A replay approximating the paper worker's ranked order trailed SPY by 0.05 points and had a 3.80-point larger drawdown. A hypothetical dollar minimum per order reduced both grid returns by more than 90 percentage points relative to the higher spread and slippage case. These results identify simulator and execution assumptions to test before evaluating the grid as a source of returns.

## Comparison

January 3 to September 5, 2025, covers 168 NYSE sessions and ends before the linked equity sealed-test boundary. Of the 1,000 currently ranked grid symbols, 995 had an adjusted grouped open and close for every included session. The universe is selected with current membership and prices are adjusted as of retrieval. No claims about historical membership or exact historical price availability follow from this sample.

| Cost assumption | Sell-first grid return | Ranked grid return | Ranked grid drawdown | Full SPY return | 50% SPY return |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3 bps slippage, 5 bps quoted spread | +11.40% | +11.00% | 22.76% | +10.04% | +5.02% |
| 10 bps slippage, 10 bps quoted spread | +10.23% | +9.79% | 22.80% | +9.83% | +4.92% |
| Higher spread and slippage plus a $1 order minimum | −80.95% | −80.62% | 76.73% | +9.79% | +4.87% |
| Cash at zero interest | — | 0.00% | 0.00% | — | — |

The starting grid policy used $5,000 cash, $5 buys, $10 sells, a $50 per-symbol cap and 5% triggers. Equity marks reserve modeled exit costs at the terminal close. Drawdown uses daily marks before that terminal reserve. Full SPY had about 19.00% drawdown and half-SPY about 9.70%. The fixed $1 commission is sensitivity analysis. Actual fees, fractional execution, depth and spread at the open need separate measurement.

The historical engine fills sells first. The research approximation walks a single ranked list, updates cash after each fill and uses the worker's initial tracking rule and six-decimal state rounding. It produced 9,849 base-case fills against 10,121 from the historical engine. The differences combine those implementation details. Both models derive the trigger from the preceding close and simulate the next open. Later bars can establish mark valuation. Actual release times and fills require prospective timestamp evidence.

## Reproduce

```sh
uv run python scripts/grid_order_cost_diagnostic.py \
  --database /path/to/local/snapshot.sqlite \
  --universe /path/to/local/grid_universe_top1000.json
```

The script ran with the desktop's pinned grid library at `21e87a3`. It selects only the fixed window in read-only SQLite mode, requires exact-session coverage, and prints aggregate results with input fingerprints. No provider requests, live orders, ledger writes or changes to frozen studies are part of the run.

## Follow-up criteria

Before evaluating a challenger prospectively, freeze the input rules, ranked-order state transitions, cost cases and sample window. Record the input availability time, decision time, fill session and recording time separately. Require positive net stress returns, paired excess returns over a fixed benchmark with a lower confidence bound above zero, and drawdown no worse than the chosen risk-matched reference. Report cash and full-market references alongside the risk-matched benchmark. Include missed sessions and late observations in the coverage record. Set the minimum sample size and CI method before starting the new window.

The standard equity, funded and Kronos studies each keep their current baseline. For equity, compare identical strategy rules with action-aware costs and quantify whether the apparent edge survives broader realistic spreads and fees. For Kronos, wait for resolved predictions and paired candidate outcomes. For crypto, separate open marks from realized results and use the same after-cost benchmarks for both arms. These tracks supply different evidence and their returns should be evaluated independently.

## External engineering references

- Compare full and sliced evaluations, including whether a feature is available for a given observation. [Freqtrade lookahead analysis](https://www.freqtrade.io/en/latest/lookahead-analysis/) · [Freqtrade repository](https://github.com/freqtrade/freqtrade)
- Model execution time, fees and slippage explicitly and inspect the resulting drawdown and benchmark comparison. [LEAN repository](https://github.com/QuantConnect/Lean) · [QuantConnect local backtesting video](https://www.youtube.com/watch?v=22sGZtU2KCE) · [Backtest-report video](https://www.youtube.com/watch?v=jMCH2l2OB_U)
- Make the ordering of market events and simulated fills reproducible. Verify cash, fills and positions from the same input snapshot. [NautilusTrader repository](https://github.com/nautechsystems/nautilus_trader) · [NautilusTrader backtest quickstart](https://nautilustrader.io/docs/latest/getting_started/quickstart/)
