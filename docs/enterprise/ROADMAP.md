# Signal Forge enterprise roadmap

**DRAFT — ATTORNEY REVIEW REQUIRED.** Prepared 2026-12-23 from the local repo
and primary-source materials linked in the six memos. This is a planning draft,
not legal, tax, investment, or regulatory advice. Do not publish or send to a
prospect, provider, investor, or government office before the relevant review.

## Executive order of work

Do not build a customer-facing strategy product on today's rights assumptions.
The repo's current [LICENSE](../../LICENSE) permits only personal,
non-commercial research and education and reserves all other rights. The local
Signal Forge copy has no verified commercial license, assignment chain, market
data redistribution permission, company entity, trademark clearance, or outside
security review. Resolve those first.

## Phase 0 — ownership, scope, and no-go gates

1. Inventory all code, docs, model weights, data, marks, domains, and account
   assets proposed for the business. Keep the seven public repo clones separate
   until a rights and secrecy review is complete.
2. Review employment invention-assignment/confidentiality agreements from Lam
   Research and Apptronik, all school/lab terms, and any third-party code or data.
   The agreements and ownership chain have not been inspected. **Attorney gate:**
   obtain a written chain-of-title and license recommendation before assigning
   the repo to an entity or changing its license.
3. Decide the exact v1 product boundary: self-hosted software that executes
   customer-selected rules against customer-selected data, or a hosted service
   that supplies ranked securities/commodity-interest candidates. The latter
   creates different adviser/CTA/broker and market-data facts. Obtain advice
   before positioning, pricing or pilots.
4. Freeze safety baseline. No agent may arm sandbox or production execution,
   bind a broker, or confirm a production action. Paper-only data collection,
   deterministic risk, kill switch, immutable records and every current safety
   contract stay in force. The project currently has S1–S18, S15a/S15b and a
   duplicate plain-S15 name; see docs/agents/INDEX.md for the verified list.

**Exit:** counsel has reviewed ownership, license, publisher/adviser/CTA and
broker boundaries; product requirements explicitly exclude broker access and
personalized recommendations for v1.

## Phase 1 — market-data and product-rights proof

1. Build a provider-by-provider rights matrix for the existing fixture, stooq,
   massive, massive_options, and massive_news adapters in
   src/signalforge/data/adapters/. Include source agreements, venue/SIP rules,
   professional status, display/non-display use, derived output, storage,
   archive, user/device counts, tenant use, reporting, termination, audit, and
   cost. Stooq commercial rights are **UNVERIFIED** from an authoritative source.
2. Ask each provider for a written commercial internal-use and customer-display
   position before choosing the v1 data topology. A personal or self-service
   subscription is not a SaaS license. Do not include market prices or
   reconstructable derivatives in a demo or pilot until licensed.
3. Specify tenant-scoped entitlements and usage reporting alongside the
   existing adapter contract tests. Record exact license evidence and product
   version on each ingestion/derived artifact.

**Exit:** written terms and total vendor costs for one defined pilot use case;
no vendor or exchange license is inferred from a free developer subscription.

## Phase 2 — product and performance controls

1. Keep Strategy Lab, Kronos, grid, funded study, and execution research as
   separate workbooks/strategies with preserved history. docs/research/ contains
   study plans/results; reports/EXTENDED_HISTORY_RESULTS.md records survivorship
   limitations. A product metric requires an immutable evidence receipt, version,
   window, sample size, fees/slippage, open/closed split, missing-data accounting,
   and clear in-sample/out-of-sample labels.
2. Add a render-time disclosure contract for every hypothetical performance
   metric, covering provider/data latency, survivorship and look-ahead risks,
   selection/multiple testing, fees/slippage, simulated fills, sample size, and
   uncertainty. No reliable-profit or return guarantee.
3. Keep src/signalforge/llm/ out of deterministic signal, risk, paper and
   execution paths; keep S12 news from driving recommendations. LLM text can
   summarize frozen evidence and source content only. Review any external-facing
   copy under an adviser/FTC/FINRA analysis before release.

**Exit:** a fixed, pre-registered out-of-sample protocol and code-level metric
gates; no performance marketing based on a selected winning window.

## Phase 3 — enterprise architecture and security

1. Move from the single-user SQLite deployment to tenant-aware PostgreSQL only
   after the data/contract scope is proven. Existing SQLAlchemy/Alembic support
   is in src/signalforge/db/; DATABASE_URL already supports PostgreSQL. Add tenant
   IDs, transaction-scoped tenant context, PostgreSQL RLS, negative cross-tenant
   tests, tenant isolation for files/cache/jobs, and tenant-specific provider
   entitlement reports.
2. Replace single-user local auth in src/signalforge/app/ with OIDC/SAML, SCIM
   lifecycle, RBAC and MFA. Add per-tenant service boundaries, rate limits,
   secure session controls, incident response, backups/restores, key rotation,
   least-privilege service identities, and tested offboarding. Use a KMS/Vault
   only after selecting cost, region, and operational owner.
3. Replace/augment the in-process APScheduler in src/signalforge/scheduler.py
   with a durable queue and idempotent tenant-scoped jobs. Keep grid/live.py and
   data collectors paper/research only. Preserve KillSwitch, evidence
   immutability, exact-session accounting, deterministic configs and source
   hashes across migrations.
4. Make audit evidence append-only and tamper-evident: synchronized timestamps,
   actor/service identity, tenant, event type, code/config/data digests, old/new
   value reference, correction linkage, retention class, and export evidence.
   Hash chaining alone is not immutable storage. Use a WORM/audit-trail design
   only after legal and client requirements are scoped. SEC Rules 17a-4 and
   204-2 obligations apply to the regulated firms and records within their
   scope; they do not automatically make Signal Forge a regulated recordkeeper.
5. Map controls and evidence to the AICPA SOC 2 Trust Services Criteria, then
   scope a CPA readiness assessment. Collect policy approvals, access reviews,
   code review/CI artifacts, incident exercises, backup/restore tests,
   vulnerability remediation, vendor inventory, and uptime/incident metrics.
   A SOC 2 report is an independent CPA examination, not a product certificate.

**Exit:** tenant-boundary tests, threat model and remediation plan, reproducible
security evidence, privacy map, deletion/retention controls, and a scoped SOC 2
readiness opinion from a qualified assessor. No customer data before this gate.

## Phase 4 — legal product and contracts

1. Counsel reviews the state/federal adviser, CTA, broker-dealer, privacy,
   consumer-protection, data-license and marketing analyses. If the product
   boundary changes, re-run the review before implementation.
2. Draft the contract stack listed in [Memo 5](MEMO_05_CONTRACTS.md): MSA and
   enterprise terms, DPA, security addendum, SLA, acceptable-use terms,
   software-only risk disclosure, IP/confidentiality, data-provider pass-through,
   termination/deletion, incident notice, warranties, limitations, indemnities
   and renewal/pricing.
3. Separate data-controller/processor/service-provider roles and regulated
   customer responsibilities. Establish a breach notification schedule based on
   actual applicable law and contract, not a generic template.

**Exit:** signed-off contract set and a product-specific compliance matrix before
any paid pilot or handling of client data.

## Phase 5 — company and go-to-market

1. After the IP and regulatory gates, compare a Delaware C corporation and an
   LLC with a startup attorney and tax CPA. Assess fundraising expectations,
   California activity, QSBS eligibility under the current IRC §1202, pass-through
   losses, ongoing state fees, ownership and governance. No tax outcome is
   assumed.
2. If forming, complete state formation/qualification analysis, EIN directly
   from IRS, founder stock/IP assignments, cap table, bank/accounting, insurance
   quotes, and any time-sensitive tax elections. Have California counsel assess
   foreign qualification if the entity is formed elsewhere and operates from
   California.
3. Search Signal Forge and confusingly similar marks in the USPTO database and
   relevant state/common-law sources; do not assume a clear mark from an open
   repository. Search before spending on branding.
4. Select one tightly scoped design partner only after data rights, customer
   contract, security, privacy, access boundaries and regulatory opinions are
   complete. Start with synthetic or partner-supplied licensed data. No
   securities recommendation or brokerage operations in the pilot.
5. Measure adoption, reliability, time-to-diagnosis, data completeness and
   support burden. Price only after vendor-cost and support-cost quotes. No
   paid cloud, data, legal, audit, incorporation or insurance spend is approved
   by this draft.

## Program sequencing

Ownership and repo license → product and regulatory boundary → written market
data rights and performance/disclosure gates → tenant security architecture →
attorney-reviewed contracts and privacy → entity/insurance decisions → one
controlled design-partner pilot → SOC 2 Type I readiness and a later operating
evidence period for Type II.

## Draft memo index

- [Memo 1 — Regulatory boundary](MEMO_01_REGULATORY_BOUNDARY.md)
- [Memo 2 — Market data and redistribution](MEMO_02_MARKET_DATA.md)
- [Memo 3 — Multi-tenancy, security, and SOC 2](MEMO_03_TENANCY_SECURITY_SOC2.md)
- [Memo 4 — Marketing and hypothetical performance](MEMO_04_MARKETING_PERFORMANCE.md)
- [Memo 5 — Enterprise contract stack](MEMO_05_CONTRACTS.md)
- [Memo 6 — Incorporation and go-to-market](MEMO_06_INCORPORATION_GTM.md)

## Immediate owner decisions

- Pick a dedicated Jira/Confluence site, and provide site URL/account through
  the local credential setup. The Free plan's lack of granular permission
  settings means the site should contain no unrelated project data.
- Create the Google Cloud Desktop OAuth client; no OAuth JSON is in this repo.
- Review the legal, data-license and source-IP question lists with qualified
  counsel. No legal draft leaves docs/enterprise/ until then.
- Decide whether C:/Users/PC/Documents/SignalForge-Primary is only the new
  local primary or whether a new private GitHub remote should be created. The
  existing public repositories were copied locally, and the new clones still
  point to their source remotes; no GitHub repository was renamed, scrubbed, or
  created as part of this local work.
