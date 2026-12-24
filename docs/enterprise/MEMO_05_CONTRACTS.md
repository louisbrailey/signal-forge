# Memo 5 — Enterprise contract stack and negotiation map

**DRAFT — ATTORNEY REVIEW REQUIRED.** This is a clause checklist for a
licensed U.S. attorney, not a template or proposed binding terms. Do not send
it to a prospect as approved legal language.

## Contract stack to draft only after scope and rights are known

| Document | Drafting issues and operational counterpart |
|---|---|
| Master Services Agreement | Parties, product and permitted use, order of precedence, fees/tax, term/renewal, support, confidentiality, security schedule, IP, data-provider flow-down, warranty disclaimers, limitation/indemnity, suspension, termination, return/deletion, and dispute terms. Tie each promise to a real control and owner. |
| Enterprise subscription terms / order form | Licensed modules, customer entities/affiliates, users, environments, geography, usage caps, data class, term, support tier, service levels, price, expansion and renewal, trial and pilot scope, and change order. Do not infer rights from a pilot or API credential. |
| Data-processing addendum | Data roles and instructions, categories/purposes, security, subprocessor list, data subject requests, incident cooperation, cross-border transfers if applicable, retention/deletion, audit evidence, and conflicts with customer terms. Counsel must determine whether CCPA/CPRA service-provider/contractor terms or another privacy regime applies to the actual parties and data. California Civil Code §1798.100 is a primary reference, subject to scope and exceptions. |
| Security addendum | System boundary, access control, encryption, personnel, vulnerability handling, backups, incident notice and cooperation, subprocessor controls, audit reports, business continuity, data location, and scoped commitments. Do not promise SOC 2 certification before it exists. |
| SLA and support schedule | Availability measurement and exclusions, maintenance, support hours, response targets, incident severity, service credits/remedy, disaster recovery, data-provider outages, and customer dependencies. Do not promise market-data uptime that the provider does not contractually guarantee. |
| Acceptable Use Policy | Prohibit unlawful use, credential sharing, reverse engineering where lawful, unauthorized redistribution, abusive scanning, circumvention, malicious content, and attempts to route orders through a research feature. Include suspension and investigation process. |
| Software-only risk disclosure | Research/simulation status, data freshness, errors, assumptions, simulated fills, costs, uncertainty, lack of individualized advice and independent decision responsibility. Counsel must align this with the product and actual regulatory classification. |
| Data-provider pass-through | Name each dataset and actual entitlement; define allowed internal/display/non-display/derived uses, attribution, professional classification, reporting, audit, storage, termination/deletion, fees and source-provider changes. Massive business terms and Databento’s user agreement demonstrate that upstream and downstream rights must be checked separately. |
| Privacy notice and retention schedule | Explain categories, purposes, sources, disclosures, sale/share position where applicable, retention, deletion, requests, subprocessors, and legal retention holds. Do not copy a generic template without mapping fields and service roles. |
| Optional addenda | IP assignment/license, confidentiality, beta/pilot terms, uptime/support, insurance certificates, penetration-test handling, AI/data-use restrictions, export controls, and regulated-customer responsibilities as supported by actual operation. |

## Negotiation positions for counsel to shape

### Hedge funds and asset managers

- State that the customer controls strategy choice, parameters, portfolio use,
  and trading decisions; do not offer a customized recommendation service
  unless the regulatory analysis expressly supports it.
- Define provider-licensed data, allowed employee/contractor access, internal
  analytics and report sharing. Do not promise external distribution unless
  each exchange/provider permits it.
- Limit audit/pen-test access to reasonable, confidential, non-disruptive
  evidence and independent reports. Protect other tenants and provider data.
- Make security, privacy, retention, and incident clauses specific to the
  actual architecture. Negotiate liability caps around fees, confidentiality,
  data protection and IP only with counsel and an insurance quote.

### Proprietary trading firms

- Distinguish their internal trading and non-display use from data display.
  Obtain exchange/provider category, platform counts, professional status,
  user/device declarations, and written fees before onboarding.
- No order routing, broker credentials, execution permissions, market-data
  redistribution, or guaranteed latency should be implied by a software
  subscription.
- Define research output, logs, derived metrics, customer-owned inputs, and
  post-termination treatment. Confirm whether audit/export and retention
  requirements are customer obligations or contract flow-down.

### Registered investment advisers

- Counsel should review the customer’s use/republication of rankings, reports,
  and hypothetical performance against its own compliance program and the
  applicable SEC Marketing Rule. A customer contract cannot shift the
  customer’s regulatory duties away by label.
- Provide evidence receipts and disclosure metadata; do not provide unreviewed
  testimonial, endorsement, performance, or hypothetical-return copy.
- Define who controls records, export format, customer retention, deletion,
  audit trail, and response to legal hold. No claim that Signal Forge itself
  satisfies Rule 204-2 or Rule 17a-4 without a scoped legal and technical
  assessment.

## Proposed positions, not approved legal language

Keep the initial contract software-only, research-only, single customer-tenant,
and no broker operations. Prohibit data redistribution except where a signed
provider order form specifically authorizes it. Customer owns customer inputs;
Signal Forge owns its code subject to verified third-party rights; ownership of
derived data, reports, and improvements requires negotiation. Offer a narrow
service warranty tied to documented functionality; disclaim investment
outcomes, provider-data completeness, and simulated execution equivalence.
Negotiate liability caps and carve-outs with actual fees, risk, insurance and
provider obligations in view. Avoid broad uncapped indemnities that the company
cannot insure or control.

## Pre-signature gates

1. Verify ownership and license rights for the code and each dependency.
2. Obtain written commercial dataset and output rights for the exact pilot.
3. Complete product/adviser/CTA/broker and customer-use review.
4. Complete tenant isolation, threat model, privacy map, incident response,
   backup/restore and access review.
5. Approve the data map, DPA roles, subprocessors, retention and deletion.
6. Obtain legal/CPA/insurance quotes and get explicit owner approval for spend.
7. Have counsel approve final clauses and any customer-facing disclosure.

## Primary sources to use when counsel drafts

- [California Civil Code § 1798.100](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.100)
- [FTC Safeguards Rule, 16 C.F.R. Part 314](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-314)
- [SEC adviser books and records, 17 C.F.R. § 275.204-2](https://www.ecfr.gov/current/title-17/chapter-II/part-275/section-275.204-2)
- [Broker-dealer books and records, 17 C.F.R. § 240.17a-4](https://www.ecfr.gov/current/title-17/chapter-II/part-240/section-240.17a-4)
- [Massive for Businesses Terms](https://massive.com/legal/businesses-terms-of-service)
- [Databento User Agreement](https://databento.com/legal/user-agreement)
