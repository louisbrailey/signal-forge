# Local agent crew research

**Checked 2026-12-23.** This is a technical planning note, not an endorsement of
a third-party project or a legal conclusion. Recheck plan and quota pages before
connecting an account.

## Recommended shape

Keep inference and repository work on the PC. Use Ollama for model calls and a
local harness such as Goose for shell/file sessions. Let Jira remain the
owner-controlled work record and GitHub remain the source of code, branches,
pull requests, and CI evidence. Keep Drive/Docs optional for reviewed business
documents. Do not route broker access, trading credentials, or study databases
through any business crew.

Start with read-only Reporter and Librarian runs. Require a dedicated standard
Windows account or a narrowly mounted container before any Resolver can edit
files. Each ticket gets a separate worktree; the Resolver opens a PR and stops.
A second model/session reviews the diff and checks; the owner alone merges.
Issue and document text is untrusted input. Keep Jira writes behind fixed
project-scoped methods and explicit human review.

This separation matters more than running four models at once. One owner-held
Jira token on a Free site is not four server-enforced identities: Jira Free
users are admins, and Confluence Free users can edit all content. Do not claim
least-privilege crews unless permissions are enforced by the external service
or separate owner-managed identities.

## Current free-plan and API facts

- Atlassian's current Jira plan page lists Free at up to 10 users, 2 GB and 150
  automation steps per subscription/month. Jira Free does not offer
  customizable user permissions, and all users of an always-Free site are
  admins. Confluence Free has up to 10 users and 2 GB; everyone with access can
  view, add and edit content. These limits rule out meaningful server-side
  separation between four agent roles.
- Atlassian's current Rovo pages distinguish Rovo product features from API
  access: Rovo Search/Chat/Agents require an eligible Standard, Premium or
  Enterprise product subscription, and generic email domains such as gmail.com
  cannot enable Rovo. The Jira pricing comparison currently labels the Rovo MCP
  Server row as Free, so the older blanket statement that the MCP server itself
  is never available on Free may be stale. Site eligibility and actual Rovo MCP
  access are **UNVERIFIED** here. Do not depend on Rovo; a local Jira REST
  client is enough and avoids the Gmail-domain gate and enriched-credit
  features. The official connector, if later considered, must be tested for the
  exact site, required scopes, and any usage billing.
- Google Workspace Standard is the no-cost default: no billing account is
  required, with up to 5,000 MCP requests/day/project/product. External AI
  agents accessing Workspace data must use official Workspace MCP or
  `gwscli` beginning 2027-02-01. Google says Standard usage never produces a
  Cloud bill; Scaled has a linked billing account and is outside this
  no-extra-cost requirement. Use only Drive/Docs scopes and keep approval
  prompts enabled. Verify the current Windows credential-store behavior before
  saving OAuth state.
- The Marketplace GitHub for Atlassian app is listed as free. It can associate
  issue keys with branches, commits, and pull requests. It does not replace CI
  checks, review, or owner approval, and it must not trigger an automatic merge
  or `Done` transition.

## Local models and control

The checked machine has an RTX 3070 with 8 GiB VRAM and Ollama
`qwen3.5:4b`. One JSON function-call probe succeeded; this is not a reliability
or security evaluation. Keep the 4B model to read-only triage and summaries
until a fixed benchmark demonstrates better behavior. `qwen2.5-coder:7b` is a
candidate for a local coding benchmark, not a pre-approved Resolver.

The first Reporter smoke call using Ollama's default thinking mode returned
empty final content; a separate small JSON probe capped at 1,200 tokens used
108.8 seconds and returned only a thinking field. After setting the API
`think` field to false, a 300-token JSON probe returned 142 characters of final
content in 6.3 seconds. This is a one-prompt latency/response-shape observation,
not evidence of ticket quality or safe code generation. The local coordinator
therefore disables thinking and validates the JSON before saving a draft.

Goose is a plausible free Windows shell/file harness with Ollama support. Its
Manual Approval setting asks before tools run but does not restrict what an
approved Windows command can reach. A dedicated account/container is still
required. Full mouse/keyboard control is not needed for Jira or Google APIs and
would add access to unrelated user state. The local machine check found no
Goose, Docker, Aider, OpenHands, `uv`, or `gwscli` installation.

## Research examples, for design ideas only

- [Atlas Tasker](https://github.com/myrrazor/atlas-tasker) is a local-first,
  terminal-oriented issue tracker that emphasizes agent handoffs, claims,
  dependencies, and evidence. Useful ideas: explicit ticket ownership,
  dependency states, and keeping task state in versioned local records. It is
  not Jira/Confluence integration or a vetted dependency for this project.
- [Agent Hub](https://github.com/dspear425/agent-hub) describes a local browser
  workbench that pairs agent sessions with deterministic QA/ops views. Useful
  idea: expose bounded evidence to agents and keep operational tools separate
  from model sessions. The repository is small and tied to hosted Claude; do
  not import it or grant desktop control.
- [jiraResolver](https://github.com/Deepak-Menan-R/jiraResolver) demonstrates
  ticket-to-PR stages and a reviewer handoff. Its README says ticket text is
  used to infer repositories/files and the resolver opens a PR with minimal
  human intervention. That trust model is too broad here; use fixed repo
  allowlists, untrusted-ticket handling, and an owner merge checkpoint instead.
- [Official Goose Windows installation](https://github.com/aaif-goose/goose/blob/main/documentation/docs/getting-started/installation.md)
  and [Goose tool permissions](https://github.com/aaif-goose/goose/blob/main/documentation/docs/guides/managing-tools/goose-permissions.md)
  are the relevant setup references. Manual approval is not OS isolation.
- [Atlassian multi-agent Jira workflow video](https://www.youtube.com/watch?v=3OBCigF5rGY)
  shows column-to-agent assignment, parallel sessions, and PR review. It is a
  product demonstration; it does not establish Free-plan access, local
  inference, or suitable security for this repo.
- [Codex Jira MCP tutorial video](https://www.youtube.com/watch?v=eg06n1WgNcE)
  demonstrates a ticket-to-PR flow. Its sample uses MCP and hosted tooling;
  borrow only the separation between ticket context, implementation, and
  review.
- [mcp-atlassian security advisory GHSA-wrhw-j3f9-8vc6](https://github.com/sooperset/mcp-atlassian/security/advisories/GHSA-wrhw-j3f9-8vc6)
  documents a critical HTTP-transport auth bypass affecting versions before
  0.22.0. The current plan uses a narrow direct REST client instead of an
  unauthenticated HTTP MCP server.

These projects are mutable, independently maintained, and not audited here.
Do not copy their code, secrets handling, permissions, or autonomous behavior
without reviewing the license, current commit, dependency tree, and threat
model.

## Sources

- [Jira plans and pricing](https://www.atlassian.com/software/jira/pricing)
- [What is the Jira Free plan?](https://support.atlassian.com/jira-cloud-administration/docs/what-is-the-free-jira-cloud-plan/)
- [Confluence Free plan permissions](https://support.atlassian.com/confluence-cloud/docs/learn-about-confluence-cloud-plans)
- [Atlassian Rovo plans](https://www.atlassian.com/licensing/rovo)
- [Atlassian Rovo availability and generic-email restriction](https://support.atlassian.com/rovo/docs/what-is-rovo/)
- [Google Workspace API and MCP quotas](https://developers.google.com/workspace/guides/quota-usage-tiers)
- [Google Workspace CLI](https://developers.google.com/workspace/guides/workspace-cli)
- [Google Drive MCP setup](https://developers.google.com/workspace/drive/api/guides/configure-mcp-server)
- [Ollama thinking controls for local API calls](https://docs.ollama.com/capabilities/thinking)

