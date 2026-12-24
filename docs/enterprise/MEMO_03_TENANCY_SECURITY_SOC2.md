# Memo 3 — Multi-tenancy, security, and assurance evidence

**DRAFT — ATTORNEY REVIEW REQUIRED.** Engineering planning snapshot:
2026-12-23. Legal retention and privacy conclusions are conditional on the
company, customers, records, and facts; this memo does not say Signal Forge is
subject to a financial-firm rule.

## Starting point and gap

The architecture describes a single-user local system with SQLAlchemy,
Alembic, SQLite, local session authentication, and an in-process APScheduler.
The application can accept PostgreSQL through configuration, but that does not
provide tenant isolation. The customer-facing system would need identity,
database, file, job, cache, entitlement, audit, support, and backup boundaries
designed together. See [ARCHITECTURE.md](../../ARCHITECTURE.md),
[src/signalforge/db/](../../src/signalforge/db/),
[src/signalforge/app/](../../src/signalforge/app/),
[src/signalforge/scheduler.py](../../src/signalforge/scheduler.py), and
[ADR 0002](../decisions/0002-phase1-stack-simplifications.md).

## Migration sequence

1. **Map data and trust boundaries.** Inventory user, tenant, provider key
   names, raw market data, paper records, audit events, support access, exports,
   backup files, and every job. Classify which information is customer
   confidential, personal, licensed, or regulated by the customer’s own rules.
2. **PostgreSQL tenant keys.** Add immutable tenant ownership to every
   business row, file/object reference, cache key, idempotency key, job,
   generated report, and export. Build tenant-aware unique constraints and
   indexes. Migrate using a reviewed mapping and reconcile row counts and
   digests before switching reads.
3. **RLS as defense in depth.** Bind tenant context to each database
   transaction from the authenticated service identity. Add PostgreSQL Row
   Level Security policies with forced row-security enforcement where
   appropriate, narrow runtime database roles, and negative tests for missing
   tenant, cross-tenant reads/writes, background jobs, admin bypass, and pooled
   connections. Use the official [PostgreSQL Row Security documentation](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
   for the deployed version. Application filters alone are insufficient.
4. **Identity and authorization.** Replace single-user registration with
   reviewed OIDC/SAML, MFA policy, tenant-scoped RBAC, service identities,
   lifecycle/offboarding, access reviews, rate limits, session controls, and
   audit. Add SCIM only when the target customer needs it and an identity
   provider and maintenance owner are chosen. Keep support access time-bound
   and auditable.
5. **Secrets.** Keep local developer credentials in Windows Credential
   Manager/macOS Keychain. For hosted service secrets, select a supported KMS
   or vault with key rotation, role separation, region, recovery, audit, and
   budget. Never store secret values in tickets, prompts, logs, SQLite, source,
   or test fixtures. The current [SECURITY.md](../../SECURITY.md) documents
   env-based local secret use; it is not a cloud key-management design.
6. **Durable jobs.** Replace the in-process scheduler only after job semantics,
   idempotency, retries, cancellation, exact-session data receipts, per-tenant
   isolation, and the kill switch have clear contracts. A queue is not a fix
   for missing data or unclear session accounting.
7. **Storage and backups.** Tenant-scope object paths, encryption, restore
   selection, retention and deletion. Prove that backup restoration cannot
   merge one tenant into another. Keep active databases and private history
   out of Git.

## Audit trail and retention

Design an append-only application audit stream recording UTC event time,
actor/service, tenant, event type, code and config versions, data/evidence
digest, permitted action, result, and a correction link. Store no secrets or
raw provider payloads in an audit event. Add export verification and clock
synchronization. A hash chain can reveal some edits but does not make storage
immutable by itself; use access-controlled WORM or a provider-supported
time-stamped audit-trail system only after requirements and cost are approved.

SEC adviser and broker-dealer retention rules attach to entities and records
within their defined scope. [17 C.F.R. § 275.204-2](https://www.ecfr.gov/current/title-17/chapter-II/part-275/section-275.204-2)
contains investment-adviser books and records requirements; [17 C.F.R. § 240.17a-4](https://www.ecfr.gov/current/title-17/chapter-II/part-240/section-240.17a-4)
addresses broker-dealer records, preservation media, and audit-trail
requirements. The SEC’s [2022 adopting release](https://www.sec.gov/files/rules/final/2022/34-96034.pdf)
describes amendments allowing an audit-trail alternative to WORM for specified
broker-dealer records. Counsel must decide whether a Signal Forge customer
requires supplier evidence or contract flow-down; these citations do not make
Signal Forge itself a regulated recordkeeper.

The FTC Safeguards Rule, [16 C.F.R. Part 314](https://www.ecfr.gov/current/title-16/chapter-I/subchapter-C/part-314),
imposes safeguards duties on covered financial institutions and addresses
service-provider oversight. Whether Signal Forge is a covered entity or
contracted service provider for a given financial customer is **UNVERIFIED**.
For California personal information, [Civil Code § 1798.100](https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=CIV&sectionNum=1798.100)
contains notice, purpose, retention, and consumer-rights requirements subject to
statutory scope and exceptions. Counsel should map actual fields and roles
before promising controller, processor, or service-provider status.

## SOC 2 readiness approach

SOC 2 is an AICPA CPA examination and report, not a generic product
certification. Scope the Trust Services Criteria with a qualified CPA after
product, system boundary, hosting, customer commitments, and control owners are
known. Use the [AICPA SOC suite overview](https://www.aicpa-cima.com/resources/landing/system-and-organization-controls-soc-suite-of-services)
and [AICPA description criteria resource](https://www.aicpa-cima.com/resources/download/get-description-criteria-for-your-organizations-soc-2-r-report).

| Control theme | Evidence to retain |
|---|---|
| Security governance | Approved policies, roles, risk register, architecture/threat model, vendor inventory, training, and annual review receipts |
| Access and change | Identity configuration, access approvals/reviews, offboarding, branch protections, signed/reviewed PRs, CI results, release records |
| Availability and recovery | Incident records, status measurements, backup schedules, restore exercises, RTO/RPO assumptions, job retry/cancel records |
| Confidentiality and privacy | Data map, classification, encryption/key rotation evidence, retention/deletion log, privacy requests and subprocessor records |
| Processing integrity | Versioned study inputs, exact-session receipts, code/config/data digests, reproducible reports, missing-data accounting |
| Monitoring and response | Alerts, incident simulations, vulnerability triage, remediation SLAs, provider outage and entitlement events |

Do not state that a control is effective merely because a document exists.
Evidence must show an owner, operation, date range, exception, and remediation.

## Non-negotiable engineering boundary for this program

No agent may reach signalforge.execution, arm sandbox or production execution,
bind accounts, confirm operations, submit trades/transfers, or change limits.
Preserve every current safety/import contract. This includes S1–S18, S15a/S15b
and both different contracts named plain S15; the external local crew is
a repository and project-management tool, not part of the application runtime;
it must not reuse the app’s broker surface.
