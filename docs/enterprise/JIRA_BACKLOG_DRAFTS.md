# Enterprise program Jira drafts

**Local drafts only — not posted to Jira.** The `SF` project exists, but the
Atlassian API connector is not connected.
Each story is an outline requiring owner triage. No attorney or provider
statement is approved merely because it appears here.

## Epic SF-E1 — Product and regulatory boundary

Component label: `component-legal-compliance`. Labels: `needs-attorney`, `needs-human`.

| Draft issue | Acceptance criteria | Dependencies |
|---|---|---|
| Compliance Item — map securities-adviser / publisher facts | Counsel memo addresses actual features, compensation, state facts, intended audience, customization, updates, and account/broker boundaries | Owner supplies commercial feature/price scope |
| Compliance Item — map commodity / CTA scope | Counsel reviews CEA §1a(12), Rule 4.14(a)(9), futures/derivatives output and intended recipients; open facts marked | E1 product inventory |
| Spike — enforce client-chosen analysis parameters | Tests prove same code + inputs + customer-selected parameters produce the same output and no tenant-specific recommendation path exists | Counsel-approved product boundary |
| Task — keep production execution out of business-agent surface | No agent API can import or call signalforge.execution; no agent arms or confirms; paper-only test asserts deny | Full current invariant inventory and ADR 0003/0006 |

## Epic SF-E2 — Market-data rights and entitlements

Component label: `component-data-adapters`. Labels: `legal-compliance`, `needs-attorney`.

| Draft issue | Acceptance criteria | Dependencies |
|---|---|---|
| Compliance Item — verify provider and venue license matrix | Signed source docs recorded for fixture, Stooq, Massive, Databento, Nasdaq, NYSE, Cboe and OPRA; UNVERIFIED rows fail external distribution | Provider responses and exact product list |
| Story — tenant-aware data entitlements | Each dataset/tenant/user/device has permitted-use, latency, retention and distribution fields; missing entitlement blocks delivery | License matrix |
| Story — data usage/redistribution reporting | Reports match vendor's required subscriber/device/use fields; tests cover additions, removals and trial users | Entitlement model |
| Task — protect raw data and derived outputs | No raw/derived data export to unauthorized tenants; deletion/retention and audit tests pass | License matrix + storage design |

## Epic SF-E3 — Multi-tenant security and audit evidence

Component label: `component-infra`. Labels: `safety-critical`, `needs-human`.

| Draft issue | Acceptance criteria | Dependencies |
|---|---|---|
| Story — PostgreSQL tenant RLS design | Tenant context is transaction-bound, missing tenant refuses, cross-tenant negative tests pass | E1 scope + data model review |
| Story — tenant-scoped authentication and RBAC | OIDC/SAML, MFA, SCIM lifecycle, role matrix, authZ tests and offboarding evidence pass | Identity/provider decision |
| Story — durable tenant job queue | Idempotent retries, exact-session accounting, per-tenant isolation and kill switch behavior are documented/tested | Queue choice and budget approval |
| Story — tamper-evident audit export | Actor, UTC time, code/config/data digests, event and correction links export reproducibly; no secret material | Counsel retention scope |
| Spike — SOC 2 readiness map | AICPA criteria/control-owner/evidence matrix reviewed by qualified assessor | Core architecture decisions |

## Epic SF-E4 — Performance disclosure controls

Component label: `component-strategy-lab`. Labels: `safety-critical`, `needs-human`, `needs-attorney`.

| Draft issue | Acceptance criteria | Dependencies |
|---|---|---|
| Story — metric display contract | UI refuses a metric if sample size, dates, costs, universe, in/out-of-sample, open/closed or assumptions are missing | Counsel-approved disclosure schema |
| Story — Strategy Lab/Kronos replay disclosures | Backtests and replays show hypothetical-fill limits, data latency, bias and evaluation status next to metrics | E1/E2 decisions |
| Task — preserve evidence receipt | Saved report pins strategy/data/code hashes and counts; rendering does not reselect successful samples | Existing study artifacts |

## Epic SF-E5 — Enterprise contracts and privacy

Component label: `component-legal-compliance`. Labels: `needs-attorney`, `needs-human`.

| Draft issue | Acceptance criteria | Dependencies |
|---|---|---|
| Compliance Item — contract stack | Attorney reviews MSA/terms, DPA, security addendum, SLA, AUP, disclosures, data addenda and liability/indemnity | E1–E3 scope |
| Compliance Item — privacy/data map | Data inventory, purposes, roles, retention/deletion, subprocessors, rights handling and notices approved | Product/data flow |
| Task — pilot onboarding checklist | No client data until contract, data rights, tenant isolation, incident contact and access reviews pass | E1–E5 |

## Epic SF-E6 — Entity, IP and go-to-market

Component label: `component-legal-compliance`. Labels: `needs-attorney`, `needs-human`.

| Draft issue | Acceptance criteria | Dependencies |
|---|---|---|
| Compliance Item — founder IP chain | Prior employer/school agreements reviewed, repo provenance inventoried, ownership and license decision documented | Owner obtains agreements |
| Spike — entity/tax comparison | Counsel/CPA compare Delaware C-Corp vs LLC, California activity, §1202 and current statutory facts | IP chain + funding plan |
| Task — trademark search and decision | USPTO/state/common-law search recorded; no clearance claim without trademark counsel | Name/ownership decision |
| Task — design-partner pilot plan | Segment, scope, data/provider costs, success measures, contract and support assumptions reviewed | E1–E5, quotes |
| Task — insurance and SOC path | E&O/cyber and CPA assessor quotes evaluated; owner explicitly approves spend | Entity and customer scope |

## Automation scope after setup

Keep recurring Jira automation to two rules: component-to-owner assignment and
transition to Verified after an exact linked PR merge event. Neither rule is
configured in Jira yet. Do not auto-merge,
auto-close, grant permissions, or close stale work. Review actual project
capabilities and the current monthly automation budget before enabling anything.

