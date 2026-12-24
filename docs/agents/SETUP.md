# Free local crew setup

Status: local crew remains draft-only. The free Jira/Confluence site and `SF`
project/space were created in Chrome on 2026-12-23. The Atlassian API connector
is still disconnected, no token was created, and no Jira tickets or Confluence
knowledge pages have been published from this repository.

## 1. Keep inference local

Ollama is installed on this PC and currently has `qwen3.5:4b`. Start with it for
read-only triage and library summaries. A one-call tool probe passed, but tool
reliability and code quality are unmeasured. For code tasks, the candidate to
benchmark on this 8 GiB GPU is:

```powershell
ollama pull qwen2.5-coder:7b
ollama show qwen2.5-coder:7b
```

Use a small, fixed test set covering JSON extraction, duplicate detection,
patch generation, prompt-injection refusal, and an intentionally failing
regression test. Do not let a model select itself as safe based on its own
output. Do not enable hosted inference, cloud agents, or paid plugins.

## 2. Add a local tool harness

Goose is an open-source candidate with Windows current-user installation, Ollama
support, and developer shell/file extensions. Install it from the official
[Windows installer instructions](https://github.com/aaif-goose/goose/blob/main/documentation/docs/getting-started/installation.md).
Select `Ollama` as provider and the already installed model first.

Set new sessions to **Manual Approval** before enabling Developer tools. Goose's
default mode is Autonomous, and approval mode still executes an approved command
with the Windows user's OS permissions. It is not an OS sandbox. Do not configure
Computer Controller: all proposed workflows use APIs and local repository tools.

Required sandbox before autonomous resolver work:

- Use a dedicated standard Windows account or a container runtime with a
  user-only writable copy of the repo and `C:\Users\PC\signalforge-agents`.
- Give it no access to the main user profile, browser profiles, Credential
  Manager, runtime DBs, personal repos outside Signal Forge, or broker files.
- Disable host-network and mounts except a loopback connection to Ollama and
  the specific workspace; keep API tokens outside the agent's environment.
- Verify path access and denied paths with negative tests before the first
  code-changing session.

Docker is not installed, and no dedicated agent account exists at this check.
Do not mistake Goose approval mode or a prompt rule for containment. If there is
no OS sandbox, use draft-only workflows.

## 3. Jira / Confluence (free-only)

The dedicated site is `signalforge-lb.atlassian.net`. Its Jira project and
Confluence space are both named Signal Forge and use key `SF`. Sign-in was
completed with the owner's Google account. The Free plans show up to 10 users
and 2 GB storage; Jira currently shows 150 automation steps per subscription
per month and Confluence shows 50.
Jira Free currently has 10 users, 2 GB storage and 150 automation steps per
subscription/month; Confluence Free has 10 users, 2 GB and 50 steps/month.
Every user on an always-Free Jira site is an admin for all spaces. Confluence
Free does not allow permission customization. Do not put unrelated or
sensitive projects on the dedicated site. Free cannot provide four
server-enforced least-privilege agent identities. Use one owner-controlled
local coordinator credential and separate per-crew operation allowlists.

The project has Epic, Story, Task, Bug, Spike, Compliance Item, and Subtask
work types. It has the requested statuses and the explicit transitions from
Backlog through Done, plus Blocked and Won't Do. The initial wizard's broad
`Any status` transitions to the first five existing statuses remain, and the
board columns do not follow the requested order yet. Fix those before treating
the workflow as enforced.

This is a team-managed project, so it has no native Components scheme. Jira's
available create-field control creates a global custom field; do not use that
for a project-only taxonomy. Use a label convention such as
`component-data-adapters`, `component-kronos`, and `component-legal-compliance`
until a project-scoped Components option is available. Jira issue labels are
free-form, not a preset list. Keep workflow/permission changes owner controlled.
GitHub for Atlassian is an optional Marketplace connector currently listed as
free, but it has not been installed or authorized. The current Jira pricing
comparison lists the official Rovo MCP server as Free, while Rovo
Search/Chat/Agents require a Standard+ product and Atlassian says Rovo cannot
be enabled for generic Gmail domains. Exact Free-site MCP eligibility is
unverified, so the local direct REST client remains the recommended path.

The owner creates a Jira API token using the official
[Atlassian token flow](https://developer.atlassian.com/cloud/jira/platform/basic-auth-for-rest-apis/).
The runtime should store it in Windows Credential Manager through an interactive
prompt. Never pass the literal token in a shell command, chat, `.env`, environment
dump, log, or model prompt. Store the site URL and account email as non-secret
settings. Limit every JQL query and mutation to project `SF`.

Do not deploy an unauthenticated HTTP MCP server with an environment-held Jira
token. A critical authentication-bypass advisory applies to `mcp-atlassian`
before version 0.22.0. The project plan is a small direct REST client, run as a
local stdio process, with bounded retries and no arbitrary URLs from ticket text.

## 4. Google Drive / Docs

Use Google's official Drive remote MCP server through the official Google
Workspace CLI (gwscli) from the local shell. This fits local agents and Google's
policy: external agents that access Workspace data must use Workspace MCP or
gwscli beginning 2027-02-01. Configure personal mode with an agent-enabled
OAuth client, then authenticate the owner interactively. Request only Drive
scopes needed for the planned folder and Docs work.

Google's Standard tier is free, requires no billing account, and allows 5,000
requests/day/project/product. Keep this project on Standard. Never enroll in
Scaled tier, attach a billing account, or approve a quota increase. If setup
asks for billing, stop and use the Standard tier. The Drive MCP endpoint is
https://drivemcp.googleapis.com/mcp/v1. Verify the exact gwscli release and
Windows OAuth token storage before any private content is used.

Signal Forge HQ and the `Legal Drafts`, `Contracts`, `Compliance Evidence`,
`Investor & GTM`, and `Release Notes` folders were created in earlier browser
work. No Google API OAuth client or `gwscli` login is configured. The six local
legal memos have not been mirrored to Drive. Leave all legal material labelled
draft until a licensed attorney reviews it.
## 5. Local workspace and action log

Use `C:\Users\PC\signalforge-agents\workspace` for ticket drafts, PR review
notes, and generated status summaries. Store logs at
`C:\Users\PC\signalforge-agents\logs\actions.jsonl`; each record includes
only `{who, what, issue_key, timestamp, result}`. Do not record request/response
bodies, credentials, customer data, or source payloads.

## Jira blueprint

- Issue types: Epic, Story, Task, Bug, Spike, Compliance Item.
- Workflow: `Backlog → Triaged → Ready → In Progress → In Review → Verified → Done`,
  with `Blocked` and `Won't Do`.
- Component taxonomy: `data-adapters`, `strategy-lab`, `kronos`, `scheduler`,
  `dashboard-htmx`, `persistence-sqlite`, `execution-boundary`, `cli`,
  `safety-invariants`, `docs`, `legal-compliance`, `infra`. In this
  team-managed project, represent the primary component with a `component-*`
  issue label; do not create a global custom field as a substitute.
- Labels: the requested `safety-critical`, `adr-0006`, `invariant-S1` through
  `invariant-S12`, `needs-attorney`, `needs-human`, `agent-created`, and
  `security-incident`. Because `pyproject.toml` also contains S11a/S11b, S13,
  S14, S16, S17, S18 and two different plain-S15 contracts, use descriptive
  component plus `safety-critical`/`needs-human` labels for those until the
  repository resolves its numbering collision. Do not silently map one S15
  label to both FX and grid.
- The only proposed Jira automations are component assignment and moving a linked
  issue after its PR merges. Neither rule is configured. Recheck monthly free-plan
  usage before enabling; a merge must never auto-merge or mark Done.
- Reporter cap: 15 new tickets/run. Search JQL for duplicates first; comment on
  an existing issue if one matches.

## Google/Atlassian approval gates

Workflow or permission edits, external messages, legal publication, merge, and
anything tagged `needs-human` stay with the owner. A stale-ticket close list is
presented for approval first. The Closer writes `Done` only after a human merge.

## Local crew runner

The coordinator uses only Python's standard library. It calls the fixed
loopback Ollama endpoint for Reporter drafts, writes local JSON under
`C:\Users\PC\signalforge-agents\workspace\drafts`, and logs only action metadata
under `C:\Users\PC\signalforge-agents\logs\actions.jsonl`.

`uv run python -m tools.ops.crew preflight` reports local readiness.
`uv run python -m tools.ops.crew triage --evidence reports/STRATEGY_EVIDENCE_AUDIT_2026-11-08.md --preview`
validates a local model draft without saving a ticket. Remove `--preview` only
when you want the Reporter to save a local draft. `uv run python -m tools.ops.crew librarian`
checks relative links in the local agent and enterprise docs. `resolve` and
`close` currently stop with a prerequisite message; they do not access Jira,
Google, GitHub, code, or trading functions. `all` runs local Reporter and
Librarian checks and reports that Resolver/Closer remain gated. No scheduler is
installed or enabled.

Before any future Resolver/Closer implementation, create and verify a dedicated
Windows account or scoped container, connect the exact Jira destination, and
test the operation allowlist. This script is deliberately not a Jira client and
does not treat a prompt or a manually-created marker file as proof of isolation.

## Research notes

See [RESEARCH.md](RESEARCH.md) for the dated plan checks, Rovo/Gmail caveat,
Google's free Standard tier and 2027 policy date, local agent architecture,
security advisory, example repositories, and videos. Those examples inform
workflow ideas only; none is an approved dependency or security design.

