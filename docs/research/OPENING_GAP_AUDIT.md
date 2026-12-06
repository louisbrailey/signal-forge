# Opening-gap audit

The daily simulator can enter at an opening price that has already passed its
stop, then exit at the more favorable stop price on the same bar. The legacy
replay generated 24 such winning exits in the 150-symbol medium-swing run. An
opening price check removed all 24. After the correction, both 24-symbol trend
replays had negative aggregate R under the higher cost assumption.

## Replay rules

Trend continuation v0.1.0 computes a signal from completed daily bars and uses
the next session's open for a hypothetical fill. The checked policy requires
both the raw opening price and the modeled entry price to be strictly inside
the signal's stop and target, or on the valid side of the stop for a signal
without a target. A rejected entry leaves the simulator flat and able to
consider the next signal. Possible changes to later entries make a fresh
replay necessary.

The check runs through `research.opening_bracket.run_opening_bracket_replay`.
The wrapper uses the frozen daily engine for fills and exits. The audit makes
no strategy promotion or ledger writes. Checking the
opening print and pricing the hypothetical order at that print is a simulation
assumption. A prospective protocol would need to timestamp the observation and
use the first executable price after it, with a separately stated cost model.

## Results

September 9, 2024 through September 5, 2025 is previously examined history and
ends before the linked daily seals. Every symbol included had a Massive daily
bar for every XNYS session. The medium replay uses both its 150-symbol scope and
the 24-symbol short-swing scope as a descriptive comparison. Strategy rules,
scope, SPY regime filter and prices are identical across the two policies
within each comparison. Both policies use long-only signals.

| Replay scope | Base trades, legacy → checked | Base total R, legacy → checked | Stress total R, legacy → checked |
| --- | ---: | ---: | ---: |
| Short swing, 24 symbols | 88 → 85 | +4.47 → +2.56 | −3.83 → −5.67 |
| Medium swing, same 24 symbols | 81 → 78 | +8.87 → +7.36 | +0.68 → −0.79 |
| Medium swing, 150 symbols | 477 → 448 | +112.77 → +96.92 | +77.34 → +64.42 |

Base costs use 3 bps slippage plus half a 5 bps quoted spread per side.
Stress costs use 10 bps plus half a 10 bps spread. Both assume zero commission.
The checked policy rejected 3, 3 and 32 entry attempts, respectively, in each
cost case. The 150-symbol legacy base case credited +23.00R to the invalid
winning stops. R is return per trade relative to its modeled initial risk.
The aggregate adds potentially overlapping single-symbol trades with no
shared cash constraint. It cannot establish portfolio return, drawdown or
out-of-sample profitability.

## Cash-constrained follow-up

The existing funded replay ran over the same dates and stored scopes with
$10,000 simulated cash, a 5% position cap, 20% sector cap, 60% gross exposure
cap and whole shares. It has its own entry and risk rules. Its stress case
adds $0.005 per share with a $1 order minimum to 10 bps slippage and half a
10 bps spread. The benchmark holds SPY at each portfolio's mean exposure,
keeps the rest in cash at zero interest and assumes frictionless rebalancing.

| Replay scope | Base return | Stress return | Stress exposure-matched SPY | Stress max drawdown |
| --- | ---: | ---: | ---: | ---: |
| Short swing, 24 symbols | +0.69% | −0.36% | +1.33% | 1.37% |
| Medium swing, same 24 symbols | +0.95% | −0.03% | +1.71% | 1.58% |
| Medium swing, 150 symbols | +4.18% | +1.47% | +2.34% | 2.41% |

The 150-symbol medium portfolio beat its exposure-matched reference under
base costs (+2.77% benchmark). Under stress it trailed by 0.87 percentage
points and drew down 2.41% versus 2.30% for the reference. Sector metadata
are current and the universe contains surviving symbols. Dividend records
were available for 23 of 150 symbols, and the replay lacks point-in-time
earnings exclusions. The results identify the wide-medium book as a
candidate for further comparison. The data establish no stress-tested edge
over the passive reference.

Run `funded_replay_report.py` for the stored snapshot with the same date
range, strategy and fixed cost cases. For the 150-symbol scope:

```sh
uv run python scripts/funded_replay_report.py /path/to/local/snapshot.sqlite \
  --snapshot-id 11 --strategy trend_continuation.medium_swing \
  --since 2024-09-09 --until 2025-09-05 --cost-scenarios
```

Use snapshot 3 for the 24-symbol scope and the corresponding `short_swing`
or `medium_swing` key. Snapshot IDs refer to the database used for this
audit. Check the stored scope before reusing an ID in another database.

## Reproduce

```sh
uv run python scripts/opening_gap_audit.py --database /path/to/local/snapshot.sqlite
```

Use a local SQLite copy that contains the two stored universes. The script opens
the file in read-only mode, reads only the fixed historical window and prints
the effective input SHA-256 hashes, excluded symbol list, fill counts, skipped
entries, and mean and total R. Regression tests cover gaps beyond both sides
of the bracket for longs and shorts, a target crossed by modeled entry cost,
and a permitted entry without a target.

## Related implementations

- Inspect individual order events as well as the aggregate backtest report.
  Use availability time and execution time consistently when interpreting a
  fill. [QuantConnect report walkthrough](https://www.youtube.com/watch?v=jMCH2l2OB_U&t=89s) · [LEAN time slices](https://github.com/QuantConnect/Lean/blob/master/Engine/DataFeeds/TimeSliceFactory.cs)
- Derive fills from a documented bar-event order. Include edge cases where the
  opening print differs materially from the prior close. [NautilusTrader bar execution](https://github.com/nautechsystems/nautilus_trader/blob/develop/docs/concepts/backtesting/bar-execution.md)
- Compare aligned full and truncated evaluation outputs to detect future data
  dependencies. [Freqtrade lookahead implementation](https://github.com/freqtrade/freqtrade/blob/develop/freqtrade/optimize/analysis/lookahead.py)
