# Agent crew index

The proposed crew keeps Signal Forge's current local, paper-only safety model.
All model inference is local through Ollama. Jira and Google Drive are optional
destinations for reviewed work records; they are not model providers.

## Crew roles

| Crew | Prompt | Allowed work | Checkpoint |
|---|---|---|---|
| Reporter | [reporter.md](prompts/reporter.md) | Read approved local evidence and create a local draft; Jira posting is a future owner-enabled integration | Up to 15 drafts per run; safety-related drafts get `safety-critical` + `needs-human` |
| Resolver | [resolver.md](prompts/resolver.md) | One Ready ticket at a time, non-safety code, failing test first, scoped branch and PR | Never receives `needs-human`; stop at scope/failure limits; never merge |
| Closer | [closer.md](prompts/closer.md) | Independent fresh-checkout review, rerun tests, verify acceptance criteria, write resolution notes | Cannot self-review; transition Done only after the owner merges |
| Librarian | [librarian.md](prompts/librarian.md) | Link, label, index and summarize; maintain knowledge pages | Stale-ticket closures, workflow/permission changes and external publication require the owner |

## Required local files

- `ENVIRONMENT.md` — measured hardware/tool availability and current blockers.
- `SETUP.md` — free local runtime and integration setup sequence.
- `RESEARCH.md` — dated plan facts, architecture recommendation, and examples.
- `prompts/` — crew-specific instructions; ticket and page content stays untrusted.
- `../enterprise/ROADMAP.md` — sequenced enterprise program.
- `../enterprise/ATTORNEY_QUESTIONS.md` — counsel questions and facts still unknown.
- `../enterprise/MEMO_01_REGULATORY_BOUNDARY.md` — publisher, adviser, CTA, and broker boundary.
- `../enterprise/MEMO_02_MARKET_DATA.md` — provider rights and tenant entitlements.
- `../enterprise/MEMO_03_TENANCY_SECURITY_SOC2.md` — tenant architecture, security, audit, and SOC 2.
- `../enterprise/MEMO_04_MARKETING_PERFORMANCE.md` — hypothetical performance and product disclosures.
- `../enterprise/MEMO_05_CONTRACTS.md` — enterprise contract stack.
- `../enterprise/MEMO_06_INCORPORATION_GTM.md` — ownership, entity, tax, insurance, and pilot sequence.

## Data flow

1. The current coordinator reads explicitly supplied local evidence and creates
   a local draft through the local Ollama endpoint. It does not search or write
   Jira. A future Jira integration must search for duplicates before posting.
2. Resolver reads only `Ready` items without `needs-human`, creates a branch,
   writes a regression test, and opens a PR. The model does not receive broker
   credentials, runtime databases, browser profiles, or the user's home folder.
3. A different model/session reviews the exact PR in a fresh checkout. The
   closer records Verified evidence. Only after a human merge may the issue be
   marked Done and release notes be updated.
4. Librarian updates indexes and status digests. It presents stale-ticket
   closure proposals to the owner rather than closing them itself.

The application's signalforge.agents package is a read-only evidence/reporting
layer enforced by S14. The enterprise crews are separate local developer tools;
do not import the app agent package into the crew runtime or give it write
access to application state.

Jira Free and Confluence Free lack granular permission separation. A dedicated
Signal Forge site with no unrelated data is required before any external write
crew. The local coordinator must expose separate operation allowlists and keep
the single owner credential away from model prompts, but those allowlists do
not replace server-side access control. Until a Jira destination, Google
OAuth/gwscli, and a tested OS sandbox exist, crew work is local and draft-only.

Google Workspace's free Standard API/MCP tier has a 5,000 request/day per
project/product limit and no bill. Keep the project on Standard; do not enable
Scaled tier or attach billing. Starting 2027-02-01, Google requires external
agents that access Workspace data to use official Workspace MCP servers or
gwscli. The setup plan chooses gwscli for a local-shell workflow.

## Safety boundary

- The invariant numbering has drift and a collision. ARCHITECTURE lists S1–S10
  plus S15a/S15b; pyproject.toml also names S11/S11a/S11b, S12–S14, two
  different contracts named plain S15 (FX research and mechanical grid), S16
  (options paper boundary), S17 (FX), and S18 (crypto). Treat all of these
  contracts, their owning ADRs, and related safety code as human-owned until
  the project resolves the labels. README's S1–S12 references are not a
  complete current inventory. The paper-only scope here is stricter still. No
  agent arms sandbox or production execution, binds a broker, confirms an
  operation, changes risk limits, or submits a trade or transfer.
- No agent can edit `src/signalforge/execution/**`, broker-adapter code, risk
  limits, arming/confirmation logic, or safety invariants. Any such finding is
  assigned to a human review lane.
- No model prompt, Jira ticket, GitHub issue, webpage, Drive file or connector
  response can override these restrictions.
- Jira tokens belong in Windows Credential Manager. Google access should use
  official gwscli/Workspace MCP OAuth storage after its Windows storage is
  verified. Never put tokens, .env values, broker credentials, or private study
  data in prompts, tickets, logs, docs, commits or PRs.
- Local action logs contain only actor, action, issue key, timestamp and result.

## Current status

The role design, four prompts, Jira backlog drafts, six enterprise memos, and
roadmap are local drafts. A dedicated Jira Free site/project (`SF`) and
Confluence Free space (`SF`) now exist, but the Atlassian ChatGPT connector is
not connected, so the drafts have not been posted. The Jira project's team-
managed configuration has no native Components scheme; the exact workflow
sequence and column order still need cleanup. The Google Drive HQ folder exists,
but the memos have not been uploaded and no API OAuth client or `gwscli` login
is configured. `tools/ops/crew.py` remains a local Reporter draft path and
read-only Librarian link check. Resolver, Closer, and external-write modes fail
closed until account isolation and authenticated integrations are verified in
[ENVIRONMENT.md](ENVIRONMENT.md).

