# Local agent environment

Checked 2026-12-23 on the Windows desktop. This is an environment snapshot, not
proof that an agent crew is isolated or ready to make changes.

## Machine and models

- Windows reports 32 GiB installed RAM and an NVIDIA GeForce RTX 3070 with 8
  GiB VRAM. WSL showed about 15 GiB available RAM at the time of the check.
- Windows Ollama is installed. `ollama list` showed `qwen3.5:4b` (4.2B
  parameters, Q4_K_M, 3.3 GB). `ollama show` reports a 262,144-token context
  limit and the `tools` capability. The configured maximum is model metadata,
  not a measured safe context or proof of long-task quality.
- A second harmless local `/api/chat` function-call probe returned the requested
  function name and JSON arguments. This confirms the installed build can
  format a tool call once. It does not show reliable planning, prompt-injection
  resistance, patch quality, or permission enforcement.
- Use the installed 4B model for read-only triage and draft generation only.
  `qwen2.5-coder:7b` is a candidate for a fixed offline coding benchmark:
  `ollama pull qwen2.5-coder:7b`. Ollama lists the 7B Q4_K_M build at about
  4.7 GB with 32K context and tool support. It is not installed or benchmarked;
  do not grant Resolver access based on the model card alone. The current
  `qwen3-coder:30b` build is listed at about 19 GB and does not fit this GPU's
  VRAM without material CPU offload.

## Tools and containment

- Git, GitHub CLI, Gitleaks, and Windows Ollama are installed. The GitHub CLI
  session was not authenticated. The connected GitHub app can read the account's
  repositories.
- `uv`, Docker, Goose, Aider, OpenHands, and `gwscli` were not found on PATH
  during the environment check. Python 3.14 and 3.11 are installed, while this
  repository declares Python 3.12 or newer and configures `uv`.
- This Codex session has shell, workspace file access, and an interactive
  computer-use capability. Goose does not have a configured desktop-control
  extension or user session. GUI control is unnecessary for Jira REST,
  Google Workspace MCP/gwscli, Git, and repository checks.
- No separate Windows agent account or container sandbox is configured. Goose's
  tool approval mode is a useful interaction control, but approved shell commands
  still run with the user's OS permissions. Do not run autonomous code-changing
  agents until the dedicated account/container boundary is installed and tested.
- The local Ollama endpoint and repository data can remain on this PC. Jira and
  Google Drive are cloud services; only the selected ticket/doc content and
  request metadata should be sent to them. Keep private client data out of agent
  prompts unless a reviewed data-handling plan permits it.

## Free-tool choices

- Use Ollama for all model inference. No hosted model API is required.
- Goose is the best candidate for local shell/file agent sessions: its official
  Windows installer is current-user scoped and its Developer extension provides
  shell and file tools. First use should be Manual Approval mode. Do not enable
  the Computer Controller; Jira and Drive have APIs. An OS sandbox remains a
  separate requirement.
- Use a narrow local Jira/Confluence REST client with a Windows Credential
  Manager token instead of depending on Rovo. Jira Free currently allows up to
  10 users, 2 GB storage and 150 automation steps/subscription/month;
  Confluence Free allows up to 10 users, 2 GB and 50 steps/month. On an
  always-Free Jira site, every user is an admin; Confluence Free does not allow
  permission customization. Consequently, local tool allowlists are not
  server-enforced per-crew roles. Use a dedicated site with no unrelated
  project or private data and keep one owner-controlled token in a local
  coordinator. Atlassian's current pages say Rovo Search/Chat/Agents require a
  Standard+ product and generic Gmail domains cannot enable Rovo. The current
  Jira comparison marks the Rovo MCP Server row Free, so the older blanket
  claim that the server itself is unavailable on Free may be stale. This site's
  eligibility is unverified and the crew does not depend on Rovo.
- The official GitHub for Atlassian Marketplace app is currently listed as
  free. Install it only after the dedicated site exists; it has not been
  installed. It can attach repository branches, commits, and PRs to issues by
  key, but a linked merge must not auto-merge or mark the ticket Done.
- `sooperset/mcp-atlassian` supports API-token authentication, but GitHub advisory
  GHSA-wrhw-j3f9-8vc6 reports a critical HTTP-transport authentication bypass in
  versions before 0.22.0. Prefer the direct REST client here; if that MCP server
  is reconsidered, pin a patched version, use stdio only, and review the exact
  release and transport configuration first.
- Google Drive/Docs have no connected account in this session. Google's current
  official route for AI agents is its remote Drive MCP server or `gwscli`, with
  a personal-mode, agent-enabled OAuth client and narrow Drive scopes. The
  Standard tier is no-cost, needs no billing account, and is capped at 5,000
  MCP calls/day/project. **Do not enroll in the Scaled tier, attach billing, or
  enable an API with a paid quota.** Google says external AI agents using
  Workspace data must use Workspace MCP or `gwscli` beginning 2027-02-01; the
  official CLI is the preferred local-shell option for this crew. Marketplace/
  cloud storage limits remain separate.
- Google's Drive API quickstart's `token.json` is a demo pattern; do not store
  live refresh tokens in the repository. Let `gwscli` or the selected MCP host
  hold OAuth state in its protected local credential store. Verify the actual
  Windows token-store behavior before onboarding.

## Repository and credentials

Seven public GitHub repositories were copied with their full history to
`C:/Users/PC/Documents/SignalForge-Primary`. The Signal Forge copy contains the
preserved Windows preview, grid, and universe working changes. The original
checkout is still at `C:/Users/PC/signal-forge`; a patch and the untracked
launcher are preserved in
`C:/Users/PC/.codex/continuity/artifacts/20261223-signal-forge-preserve/`.
The other six local clones were clean at the last snapshot.

The source history scan found five Gitleaks fingerprints in
`.secrets.baseline`, all `hashed_secret` hashes used by detect-secrets. They are
not credential values. All seven copied Git histories produced no Gitleaks
findings. The original working-tree scan also matched generated toolkit logs,
installed dependencies, and test fixtures; those were false positives. No actual
personal API key, `.env`, OAuth token/credentials file, or private key was found
in the checked history or current repository files. The `.secrets.baseline` and
working changes were retained. No credential values were printed.

The Signal Forge `LICENSE` grants only personal, non-commercial research and
education use and reserves all rights otherwise. It does not grant redistribution
or commercial use. That is a first-order business/IP blocker; a new SaaS license
requires a verified ownership chain and a deliberate license decision.

## External connections

- On 2026-12-23 the owner signed in through Google in Chrome and created the
  free Atlassian site `signalforge-lb.atlassian.net`. The Jira project is
  **Signal Forge**, key `SF`; the project and board open in Chrome. Jira Free
  displays the current limits of 10 users, 2 GB storage, and 150 automation
  steps per subscription per month.
- The Jira project is team-managed. Epic, Story, Task, Bug, Spike, Compliance
  Item, and Subtask work types are present. The statuses Backlog, Triaged,
  Ready, In Progress, In Review, Verified, Done, Blocked, and Won't Do are
  present. The desired explicit sequence transitions were added, but the
  onboarding workflow's broad `Any status` transitions to Backlog, Triaged,
  Ready, In Progress, and Done remain. The board also places the extra columns
  after Done rather than in the requested sequence. Treat workflow cleanup as
  incomplete until those transitions and board order are corrected.
- Team-managed Jira does not expose a native Components scheme. The available
  custom-field flow would create a global field, so no global field was made.
  Use a documented `component-*` label convention as a temporary fallback;
  Jira's issue labels are free-form and were not pre-registered. GitHub for
  Atlassian and Jira automation rules have not been installed or configured.
- Confluence Free was enabled on the same site. The `Signal Forge` space with
  key `SF` was created and verified. The default Confluence content remains in
  the personal space; the requested Architecture, ADR, safety, runbook,
  decision, glossary, and status pages have not yet been populated.
- The ChatGPT Atlassian connector remains disconnected and returned
  `USER_NOT_LOGGED_IN` after the browser setup. No Atlassian API token was
  created or stored. The user must connect the Atlassian app before the local
  coordinator or MCP tools can read or write Jira/Confluence.
- The `Signal Forge HQ` Google Drive folder and requested subfolders were
  created in earlier browser work. No Google API OAuth client or `gwscli`
  login is configured, and the enterprise memos have not been uploaded.
- Until the Atlassian connector or local API credential is configured and
  Google OAuth is completed, crews can prepare local drafts only. A Free Jira
  site does not provide per-user permission separation, so local method
  allowlists alone are not a strong external permission boundary.

## Safety-contract inventory note

The numbering is not a simple S1–S12 sequence and contains a collision:
ARCHITECTURE lists S1–S10 plus S15a/S15b. `pyproject.toml` also names
S11/S11a/S11b, S12–S14, two different contracts named plain S15 (FX research
and the mechanical grid), S16 (options paper boundary), S17 (FX), and S18
(crypto). README's S1–S12 references are incomplete. Treat every contract, its
owning ADR, and related safety code as human-owned until the labels are
resolved. No agent may arm sandbox or production execution, bind a broker,
confirm an operation, change risk limits, or submit a trade or transfer.

## Primary references checked

- [Jira plans and current Free limits](https://www.atlassian.com/software/jira/pricing)
- [Confluence Free plan permissions](https://support.atlassian.com/confluence-cloud/docs/learn-about-confluence-cloud-plans)
- [Atlassian Rovo plans and availability](https://www.atlassian.com/licensing/rovo)
- [Atlassian REST authentication guidance](https://developer.atlassian.com/cloud/jira/platform/basic-auth-for-rest-apis/)
- [Google Drive API Python quickstart](https://developers.google.com/workspace/drive/api/quickstart/python)
- [Official Google Drive MCP setup for personal use](https://developers.google.com/workspace/drive/api/guides/configure-mcp-server)
- [Official Google Workspace CLI (gwscli)](https://developers.google.com/workspace/guides/workspace-cli)
- [Google Workspace API usage tiers and pricing](https://developers.google.com/workspace/guides/quota-usage-tiers)
- [Goose Windows install](https://github.com/aaif-goose/goose/blob/main/documentation/docs/getting-started/installation.md)
- [Goose permissions](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/managing-tools/goose-permissions.md)
- [mcp-atlassian security advisory GHSA-wrhw-j3f9-8vc6](https://github.com/sooperset/mcp-atlassian/security/advisories/GHSA-wrhw-j3f9-8vc6)
- [Local crew design, videos, and repository examples](RESEARCH.md)

