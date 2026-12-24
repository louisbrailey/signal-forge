# Memo 2 — Market-data licensing, entitlements, and redistribution

**DRAFT — ATTORNEY REVIEW REQUIRED.** Research snapshot: 2026-12-23.
This is a license-audit plan, not a provider quote or permission to use data
commercially. Check the executed subscriber agreement, order form, provider
product, and source exchange rules before any pilot.

## Finding

Signal Forge has fixture, Stooq, Massive stock/options/news and other
provider-backed adapters under [src/signalforge/data/adapters/](../../src/signalforge/data/adapters/).
The current [LICENSE](../../LICENSE) is personal/non-commercial only. A user’s
existing data subscription is not by itself proof of permission for a company,
multi-user service, commercial research, display, non-display analytics, or
redistribution.

The current Massive individual Market Data Terms grant a limited licence for
personal, non-business, non-commercial use and prohibit providing the service
to other users; the terms distinguish professional status from business use.
Review the current [Massive Market Data Terms](https://massive.com/legal/market-data-terms-of-service)
and any applicable source-specific schedules. Massive’s business terms describe
internal use, display to authorized/edge users within customer products, and
distribution of derivative works only within purchased entitlements and
subject to third-party agreements. Review the actual [Massive for Businesses Terms](https://massive.com/legal/businesses-terms-of-service)
and order form. Do not infer that “derived signal” is always free to distribute:
the business agreement conditions the permission on the output not containing
Information, and source agreements may impose more specific tests.

Databento’s [User Agreement](https://databento.com/legal/user-agreement) grants
specified platform/data rights for internal business purposes to the customer
and authorized users, and contains third-party data restrictions. It does not,
without the applicable written agreement, establish a general right to show
raw data to a SaaS customer or pass it downstream.

NYSE’s [Non-Display Use Policy](https://www.nyse.com/publicdocs/nyse/data/Non-Display_Use_Policy.pdf)
defines non-display use broadly to include processing for purposes outside
display/redistribution, and includes investment analysis, risk management, and
calculation examples. It describes declarations and fees; the linked copy is
dated 2015, so obtain the current policy and schedule from NYSE before relying
on it. Cboe’s [North American Data Policies effective July 1, 2026](https://cdn.cboe.com/resources/membership/Market_Data_Policies_july2026.pdf)
separately address subscribers, distributors, display, reporting, derived data,
fees, and audit. Those categories are contract-specific, not interchangeable.

The currently located Stooq source does not provide an authoritative, reviewed
commercial licensing answer for this project. Stooq commercial, retention,
derived-output, and redistribution rights are therefore **UNVERIFIED**. Do not
use Stooq in a paid or customer-facing service until the exact terms and
permission are confirmed in writing.

## Use categories to put in the rights matrix

| Use | Questions requiring written answer |
|---|---|
| Internal use | Which company, affiliates, employees and contractors may access it? Which vendor and source terms govern? |
| Display | Is the user a professional or non-professional subscriber? Is the display derived from a direct exchange feed, SIP, or vendor feed? Are there per-user, device, display, and attribution charges? |
| Non-display | Does internal strategy calculation, scanning, risk, backtesting, or a service sold to a client trigger a separate declaration, category, device, platform, or fee? |
| Redistribution | Can a customer receive raw bars, quotes, options fields, charts, screenshots, or downloadable exports? Are machine-readable or bulk outputs disallowed? |
| Derived data | What transformation, aggregation, delay, or irreversibility is required before results no longer contain or reconstruct the source data? May a signal be shown, stored, resold, or used as a substitute for market data? |
| Storage and replay | What historical retention, caching, archive, backup, and post-termination deletion periods apply? Can an evaluation replay use stored provider data? |
| Reporting and audit | Which subscriber counts, usage by user/device/tenant, non-display declarations, locations, and records must be reported? What audit and inspection rights apply? |
| Entitlement and fees | Which feed, exchanges, latency, asset classes, professional classifications, add-ons, minimums, and pass-through charges are in the written order? |

## Repo-specific audit work

1. Inventory each concrete adapter and endpoint in the repo, including
   [fixture](../../src/signalforge/data/adapters/fixture/),
   [Stooq](../../src/signalforge/data/adapters/stooq/),
   [Massive](../../src/signalforge/data/adapters/massive.py),
   [Massive options](../../src/signalforge/data/adapters/massive_options.py),
   and [Massive news](../../src/signalforge/data/adapters/massive_news.py).
   Record dataset, exchange/source, personal or business account, endpoint,
   latency, coverage, permitted users, storage, permitted output, cost, and
   date of written entitlement proof.
2. Review existing [entitlement contract tests](../../tests/data/) and
   [docs/METHODOLOGY.md](../METHODOLOGY.md). Preserve the current concept that
   entitlement is a separate fact from technical access, and that “live” labels
   come only from adapter capability plus verified entitlement.
3. Add tenant-aware entitlement records before multi-tenancy: license owner,
   source and product, customer/tenant, user/device scope, display/non-display
   classification, latency, expiry, redistribution rights, retention period,
   reporting obligations, source document digest, and last human verification.
4. Require output/export routes to check the applicable entitlement, not just
   the provider key. Preserve source lineage and a rule for what counts as a
   source-derived output. Deny delivery on missing, expired, mismatched, or
   unverified rights.
5. Keep raw API payloads and active runtime databases outside Git. Give
   commercial samples only synthetic or separately licensed data. Do not copy
   this personal database into a customer demo.
6. Ask each provider for a pilot-specific written quote and permission matrix.
   No exact license cost or provider approval has been verified here; no spend
   is approved.

## Suggested provider disposition at this point

- **Fixture:** generated simulated research data; preserve its simulated label
  and do not imply market-data authority.
- **Stooq:** commercial rights **UNVERIFIED**; exclude from commercial output
  until written terms are reviewed.
- **Massive individual plan:** personal use only under the linked current terms;
  exclude from company/customer use.
- **Massive business plan:** potentially relevant, but rights depend on selected
  entitlement, order form, user type, source schedule, and output content;
  obtain exact written approval and a quote.
- **Databento:** internal business use is described; edge/customer display or
  redistribution requires source-specific review and any additional agreement.
- **Nasdaq, NYSE, Cboe, OPRA and other feeds:** source-specific subscriber,
  non-display, display, redistribution, derived-data and reporting requirements
  remain to be matched to each actual endpoint and customer product.

## Primary sources

- [Massive Market Data Terms](https://massive.com/legal/market-data-terms-of-service)
- [Massive for Businesses Terms](https://massive.com/legal/businesses-terms-of-service)
- [Databento User Agreement](https://databento.com/legal/user-agreement)
- [NYSE Non-Display Use Policy](https://www.nyse.com/publicdocs/nyse/data/Non-Display_Use_Policy.pdf)
- [Cboe North American Data Policies, effective July 1, 2026](https://cdn.cboe.com/resources/membership/Market_Data_Policies_july2026.pdf)
