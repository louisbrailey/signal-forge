# Paper study checkpoint — November 28, 2026

This checkpoint covers the first three shared U.S. equity sessions in the November 24–27 comparison window. It uses counts from the paper ledgers, completed collection records and worker logs. All fills and marks discussed here are simulated.

| Track | Observation | Interpretation |
| --- | --- | --- |
| Grid | 500 fills for November 24, 145 for November 25 and 67 for November 27 | The November 25 batch was booked one day late. Its changed positions carried into November 27, so the November 27 result belongs to the same operating ledger. |
| Standard equity paper | No new decisions during the window. The longer-running books have 28 closed positions and two open positions across two strategy versions. | The closed sample has a negative aggregate result. Successful scans with zero qualifying candidates provide coverage evidence. |
| Kronos comparison | The short- and medium-swing books each completed all three sessions with zero qualifying candidates. | There are no paired candidate decisions to compare. The separate five-session shadow run completed 99 forecasts for November 23–27, with one started attempt and no resolved outcomes from those origins at this checkpoint. |
| Funded forward simulation | Three sessions collected with zero missed. Five strategies ran under both base and stress assumptions. One strategy opened five lots in each scenario. | Both scenarios still have those lots open. The collection remains unvalidated, and the two scenarios share the same signals. |

The November 27 grid run used exact-date bars for 994 of 1,000 symbols. Its 67 fills were 22 buys and 45 sells. The simulated fills apply 3 basis points of slippage plus half of a 5-basis-point quoted spread, with zero commission. Position marks and realized fills are tracked separately. The observation window is too short to distinguish strategy performance from market movement, opening inventory and the late batch.

## Changes supported by the evidence

- Require the requested exchange session and its immediate trading-session predecessor before a grid decision. Log missing inputs and market closures explicitly. A November 28 schedule invocation reused November 27 bars with zero new fills, reinforcing the need to distinguish a skipped session from a completed run.
- Reject provider equity bars dated outside the exchange calendar during normalization while retaining the raw response for diagnosis.
- Retry isolated market-cap database writes without repeating provider requests. The separate grouped refresh and grid completed for November 27 while the broader universe job failed on a database lock. Keep these outcomes visible independently.
- Keep the operating ledger, Kronos cohorts and funded scenarios identifiable by code and input version. Report coverage, delayed fills and open positions before comparing returns. Test strategy changes in a new preregistered comparison with matched holding periods, a baseline and explicit execution costs.

The [Kronos comparison plan](KRONOS-COMPARISON-PLAN.md) describes the frozen enrollment window, outcome rules and reporting criteria. See [paper operations](PAPER_OPERATIONS.md) for the ledger and runtime boundaries.
