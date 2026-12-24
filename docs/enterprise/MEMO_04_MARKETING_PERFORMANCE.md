# Memo 4 — Marketing, hypothetical performance, and research display

**DRAFT — ATTORNEY REVIEW REQUIRED.** Research snapshot: 2026-12-23.
This memo proposes product controls and identifies possible rules; counsel must
decide whether a specific communication is an advertisement or regulated
securities communication.

## Scope and present evidence

The current repository describes itself as research, simulation, alerting, and
education software. It shows backtests and strategy results in Strategy Lab,
and offline replay in Kronos. [reports/EXTENDED_HISTORY_RESULTS.md](../../reports/EXTENDED_HISTORY_RESULTS.md)
states the tested date window, Massive historical bars, costs, fixed hand-picked
universe, and survivorship bias. The report is not customer validation or
evidence that future results will match it. [docs/METHODOLOGY.md](../METHODOLOGY.md)
documents simulated fills, slippage assumptions, and limitations. The shipped
README records that baseline fixture strategies are not promoted because of
negative out-of-sample expectancy net of costs. Preserve that honest status.

The SEC Marketing Rule, [17 C.F.R. § 275.206(4)-1](https://www.ecfr.gov/current/title-17/chapter-II/part-275/section-275.206(4)-1),
applies to advertisements by investment advisers subject to that rule and sets
conditions for hypothetical performance in that context. It is not a universal
rule for every software screen. Its audience, policies/procedures, and
hypothetical-performance provisions are relevant if a registered adviser uses
or republishes the output. FINRA Rule 2210 governs communications by FINRA
member firms; it is not automatically the rule for Signal Forge itself. See
[official Rule 2210](https://www.finra.org/rules-guidance/rulebooks/finra-rules/2210).
FTC Act § 5 prohibits unfair or deceptive acts or practices; advertising claims
need appropriate support for the context. See [15 U.S.C. § 45](https://uscode.house.gov/us/usc/119-120/t15/s45/)
and the FTC’s [Advertising Substantiation Policy](https://www.ftc.gov/legal-library/browse/ftc-policy-statement-regarding-advertising-substantiation).

## Proposed disclosure contract

Every displayed performance or forecast-derived metric should reference an
immutable evidence receipt containing:

- strategy family, exact version/commit, configuration digest, universe rule
  and point-in-time membership limitations;
- data source, entitlement reference, latency, date range, missing/excluded
  observations, corporate-action handling, and sample count;
- in-sample, walk-forward, sealed out-of-sample, or prospective paper status;
- open versus closed positions, trade count, average/median holding period,
  exposure, and evaluation cutoff;
- commission, spread, slippage, borrow/financing assumptions, fill model, and
  sensitivity to cost changes;
- confidence interval/method, multiple-testing controls, selection history,
  and data limitations such as survivorship and look-ahead risks;
- a visible label stating whether outcomes are simulated, paper, or actual.

The renderer should refuse to show a performance statistic if a required field
is absent or if the study is not admissible for that claim. A missing or invalid
receipt should display “not available” with the reason; it must not silently
fall back to the best known run. Keep claimed return, profitability, and
“reliably profitable” language out unless legally reviewed and supported by
appropriate evidence. A technical disclosure cannot repair an unsupported
headline claim.

## Product-specific controls

1. **Strategy Lab.** In [src/signalforge/app/templates/strategies.html](../../src/signalforge/app/templates/strategies.html),
   show the exact saved source/version, window, costs, sample size, IS/OOS
   designation, confidence limits, and open/closed accounting beside each
   metric. Never let an LLM select a chart or write a performance conclusion.
2. **Extended history.** Preserve the fixed hand-picked universe warning in
   [reports/EXTENDED_HISTORY_RESULTS.md](../../reports/EXTENDED_HISTORY_RESULTS.md);
   do not present this survivor universe as point-in-time or survivorship-free.
   Add a disclosure if a UI embeds the report.
3. **Kronos.** In [src/signalforge/app/templates/kronos.html](../../src/signalforge/app/templates/kronos.html),
   label forecasts and replays as diagnostic research. A successful replay,
   model agreement, or forecast cannot be described as independent confirmation
   or trading skill. ADR 0004 is closed as not proceeding; keep Kronos off the
   strategy decision path.
4. **Grid and funded research.** Record exact-session inputs, archive digests,
   collection receipt, exclusions, strategy/code/config version, and costs.
   Distinguish a valid no-candidate/no-trade session from missing data, a failed
   job, or a delayed feed. Do not combine study records or retrospectively
   relabel missed sessions.
5. **UI copy.** Show source and latency, hypothetical/paper status, simulated
   fill limitations, costs, sample size, and study window close to the result.
   Preserve the project’s research-only footer where accurate, and show the
   actual state where an execution event exists; do not make an unconditional
   “no order was placed” statement on a record that actually has a sandbox or
   production operation.
6. **External communications.** Freeze claims and evidence before publishing
   site copy, pilot decks, social posts, or customer examples. Log reviewer,
   version, evidence bundle, date, and audience. Obtain counsel and customer
   compliance review where applicable.

## Review protocol

Create a metric schema, renderer guard, test fixtures with missing fields, and
an evidence audit for existing Strategy Lab/Kronos screens. Run a fixed
pre-registered out-of-sample and forward-paper evaluation before any claim of
improvement. Show outcomes after costs and include failures and exclusions.
Never infer durable profitability from a short or selected sample.

## Primary sources

- [SEC Investment Adviser Marketing Rule, 17 C.F.R. § 275.206(4)-1](https://www.ecfr.gov/current/title-17/chapter-II/part-275/section-275.206(4)-1)
- [FINRA Rule 2210](https://www.finra.org/rules-guidance/rulebooks/finra-rules/2210)
- [FTC Act § 5, 15 U.S.C. § 45](https://uscode.house.gov/us/usc/119-120/t15/s45/)
- [FTC Policy Statement Regarding Advertising Substantiation](https://www.ftc.gov/legal-library/browse/ftc-policy-statement-regarding-advertising-substantiation)
