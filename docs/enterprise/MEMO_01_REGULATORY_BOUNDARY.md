# Memo 1 — Product boundary and U.S. regulatory issues

**DRAFT — ATTORNEY REVIEW REQUIRED.** Research snapshot: 2026-12-23. Prepared
from the local repository and linked primary materials. This is an issue-spotting
draft, not legal advice or a conclusion that any exclusion, exemption, or
registration status applies.

## Question and proposed decision

The current product produces ranked long / short / avoid candidates, strategy
results, alerts, paper records, and historical replays. A future hosted service
or per-customer configuration could change how those outputs are received and
used. Counsel should decide the product boundary before a commercial pilot,
compensation design, or customer-specific strategy feature is built.

The lowest-risk engineering hypothesis for counsel to assess is a software
service that applies transparent, client-selected rules and parameters to
client-selected, properly licensed data, returns reproducible analytical
results, and does not select, rank, tailor, or recommend securities or
commodity-interest transactions for that client. This is a design hypothesis;
it does not itself establish a publisher exclusion or registration exemption.

## Repository facts that matter

- Signal Forge’s present description is not merely a data viewer: [README.md](../../README.md)
  describes transparent ranked long / short / avoid recommendations, while
  [src/signalforge/research/scan.py](../../src/signalforge/research/scan.py),
  [src/signalforge/research/candidates.py](../../src/signalforge/research/candidates.py),
  [src/signalforge/research/strategies/](../../src/signalforge/research/strategies/),
  [src/signalforge/risk/](../../src/signalforge/risk/), and
  [src/signalforge/alerts/](../../src/signalforge/alerts/) implement or surface
  research decisions and risk gates. Review the actual current branch and UI
  before relying on any summary.
- [src/signalforge/portfolio/import_csv.py](../../src/signalforge/portfolio/import_csv.py)
  describes manual, offline account CSV import. It must not silently become
  personalized account advice or an online broker feed.
- [src/signalforge/llm/explain.py](../../src/signalforge/llm/explain.py) is
  intended to narrate deterministic facts. Architecture invariant S3 keeps LLM
  calls out of direction, entry, exit, rank, and sizing. [src/signalforge/kronos/](../../src/signalforge/kronos/)
  is an isolated research surface; ADR 0004 closed the proposal to integrate it
  into deterministic decisions. ADR 0005 keeps the prospective shadow watch
  research-only. [src/signalforge/grid/](../../src/signalforge/grid/) is a
  mechanical study, not a promotion-gated candidate source under its import
  contract.
- The repo has a real execution package and sandbox adapters. [ADR 0003](../decisions/0003-execution-layer.md)
  and [ADR 0006](../decisions/0006-broker-access-expansion.md) describe a
  separately gated human-confirmed production surface. This business-agent
  project is narrower: **no agent may import or reach execution, arm sandbox
  execution, bind a broker, confirm an action, or submit a trade or transfer**.
  Keep the new crew outside the Signal Forge application import graph and
  preserve the full current invariant inventory. In particular, the crew may
  not access S14 reporters, the two different contracts named plain S15, the
  options/FX/crypto boundaries (S11–S13, S16–S18), or execution isolation
  (S15a/S15b). See `docs/agents/INDEX.md` for the verified numbering collision.
- The existing [LICENSE](../../LICENSE) permits only personal, non-commercial
  research and education. No commercial or redistribution rights follow from
  the public GitHub location.

## Adviser and publisher questions

The Investment Advisers Act definition includes a person who, for compensation,
is in the business of advising others about securities or issuing analyses or
reports concerning securities. Section 202(a)(11)(D) excludes a bona fide
publisher of a bona fide newspaper, news magazine, or business or financial
publication of general and regular circulation. See [15 U.S.C. § 80b-2(a)(11)](https://uscode.house.gov/us/usc/119-121/t15/s80b-2/).
In [Lowe v. SEC, 472 U.S. 181 (1985)](https://www.govinfo.gov/content/pkg/USREPORTS-472/pdf/USREPORTS-472-181.pdf),
the Supreme Court’s analysis included whether publication was impersonal,
disinterested, and of general and regular circulation. Counsel must apply the
statute and case to the actual product, compensation, communications, update
cadence, audience, and customer-specific behavior; the case is not a blanket
software safe harbor.

For a proposed customer-configurable product, preserve evidence that a customer
chooses its own rules, data, parameters, and execution decisions. Any house
defaults, curated rankings, “best trade” labels, customer-specific portfolio
recommendation, individualized alerts, advisory onboarding, or performance
fee deserves review before release. Counsel should identify the federal and
each relevant state adviser law, including the California definition and
registration/exemption provisions in [California Corporations Code § 25009](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CORP&sectionNum=25009)
and [§ 25230](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CORP&sectionNum=25230).
The user’s customer locations and the company’s activity determine which state
questions matter; they are not verified here.

## Commodity trading adviser and broker-dealer questions

The Commodity Exchange Act defines a commodity trading advisor by reference to
advice, for compensation or profit, about the value or advisability of futures,
options on futures, swaps, and other commodity interests. It also contains
specific exclusions. Review [7 U.S.C. § 1a(12)](https://uscode.house.gov/us/usc/119-136/t7/s1a/)
and the exact facts against [17 C.F.R. § 4.14](https://www.ecfr.gov/current/title-17/chapter-I/part-4/section-4.14),
including paragraph (a)(9). Do not treat a research newsletter or standardized
output as automatically exempt; analyze how recommendations are tailored,
whether they are used in a commodity-interest account, the recipient and
compensation, and the full rule conditions. Futures and crypto derivatives
are outside the current conservative equity/ETF study scope unless counsel
and data-license review explicitly add them.

The Exchange Act defines a broker as a person engaged in the business of
effecting securities transactions for the account of others. Review
[15 U.S.C. § 78c(a)(4)](https://uscode.house.gov/us/usc/119-120/t15/s78c/)
with counsel. Transaction-linked compensation, order routing, solicitation,
negotiation, discretionary control, custody, or handling customer funds or
securities are escalation facts; this memo does not decide how any one fact
changes the legal result. Keep any product referral or broker integration
out of the initial business-agent system.

## Proposed code and product controls for counsel’s review

1. Add a product-mode boundary where every result records client-selected rule
   IDs, parameter digest, input/data-license receipt, code version, time
   window, and output digest.
2. Require output reproducibility from the same data, code, and client-chosen
   parameters. Add a metamorphic test proving tenant identity alone cannot
   change a result. Do not claim this test establishes a legal exclusion.
3. Keep vendor or Signal Forge house rankings, security-specific defaults,
   client-specific recommendation logic, and account-derived advice out of the
   proposed neutral software mode until counsel reviews them.
4. Prevent LLM, news, Kronos, and external ticket text from entering decision
   or risk inputs. Keep research/explanation paths separated from execution
   with the full current invariant set, including S3, S12–S18, both plain-S15
   contracts and S15a/S15b.
5. Keep broker access out of all agent crews. No agent may arm sandbox or
   production execution, bind a broker, perform per-action confirmation,
   submit trades or transfers, or edit risk/arming limits. Maintain ADR 0006’s
   human-operated architecture and the stricter current paper-only scope.
6. Re-review the boundary before customer-specific recommendations, automated
   execution, custody, order routing, transaction-based fees, or derivatives
   coverage.

## Open counsel decisions

Determine whether the present ranked-candidate service and its actual marketing
fit any federal/state adviser or publisher framework; whether future commodity
interest coverage changes CTA status; whether broker connection, order routing,
referrals, fees, or possession of account assets create broker-dealer/custody
issues; and what restricted product statement, contract, and release gates are
appropriate. All answers remain **UNVERIFIED** pending counsel review.

## Primary sources

- [Investment Advisers Act definitions, 15 U.S.C. § 80b-2](https://uscode.house.gov/us/usc/119-121/t15/s80b-2/)
- [Lowe v. SEC, 472 U.S. 181 (1985), official U.S. Reports PDF](https://www.govinfo.gov/content/pkg/USREPORTS-472/pdf/USREPORTS-472-181.pdf)
- [Commodity Exchange Act definitions, 7 U.S.C. § 1a](https://uscode.house.gov/us/usc/119-136/t7/s1a/)
- [CFTC CTA exemptions, 17 C.F.R. § 4.14](https://www.ecfr.gov/current/title-17/chapter-I/part-4/section-4.14)
- [Exchange Act definitions, 15 U.S.C. § 78c](https://uscode.house.gov/us/usc/119-120/t15/s78c/)
- [California Corporations Code § 25009](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CORP&sectionNum=25009)
- [California Corporations Code § 25230](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CORP&sectionNum=25230)
