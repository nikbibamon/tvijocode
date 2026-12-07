# OC-FAST — autonomous coding inside a dedicated worktree

**Candidate implementation, not a deployed RemDesk feature.** Scope: non-root OpenCode V2 profile, private one-shot/TUI launcher and a job receipt. Designed for TVIJO's biba2 agent workflow.

## Why
The owner wants OpenCode to edit code, run tests and prepare PRs with the inexpensive DS41F/GLM53F routes, with **no repeated permission questions**. That is different from trusting an unrestricted root OpenCode process.

**OC-FAST rules:** automatic edits and project-scoped shell commands **inside a dedicated disposable Git worktree**; no root, no production secrets, no deploy credentials, no server restarts. An offline/CI or trusted release broker reviews the result and handles pushing/merging/deploying.

The current root OpenCode service and old `oc` aliases stay untouched.

## Pre-install prerequisites (owner authorization required)
1. A separate Linux identity `ocdev` with no sudo, root group, SSH deploy keys, Docker socket or production secret access. Own HOME, OpenCode session DB and provider credentials. The existing PR #22 `install-os-identity.sh` is NOT automatically approved: audit and correct it first.
2. A dedicated project clone, e.g. `/srv/oc-dev/worktrees/aios-dev`, owned entirely by `ocdev`. Never give this user write access to `/root/ai-os-workspaces/ai-os`, `/etc`, `/var/www`, production databases or credentials. Use a separate read-only repository credential for initial clone and a trusted Git PR broker to publish reviewed changes.
3. A standalone OpenCode 2.4.5-compatible binary under `/usr/local/lib/opencode/opencode`, copied and pinned by the operator. No direct execution from a root-only path under `/root`.
4. Create `/srv/oc-dev/.config/opencode-fast/opencode.json` by merging the `permissions` and `policies` entries from `autonomous-permissions.fragment.json` into a **separate** credential-free profile with existing tested five provider selectors. Do not replace the live root config or paste API keys into JSON. Check effective V2 permissions with the actual runtime before enabling tasks. Project instructions should include a compact copy of this folder's `AGENTS.md`, after checking repository AGENTS conflict.
5. Copy the audited, version-pinned ADR-187 `pick_model.py` to `/usr/local/share/tvijo/pick_model.py` (root-owned and readable) to support `--model auto`. This wrapper accepts only its five known selectors and does not switch models inside a running task.
6. Give `ocdev` only a low-spend provider key with externally enforced account limits. The wrapper's timeout is **not an invoice spending cap**. A model can still bill tokens before the timeout.

## Commands (after approved installation)

```bash
# From an authenticated operator session, as the OS user ocdev:
oc-fast aios-dev tui --model ds41f
oc-fast aios-dev run --model glm53f --task "Fix the focused unit test and report the changed files"
oc-fast aios-dev run --model orf --task-file 2d33a50e-1139-43c6-ae68-3d29f02bed8b.txt
oc-fast aios-dev run --model auto --task "Repair the CLI regression" --dry-run
```

The task-file form requires a private 0600 file in `/srv/oc-dev/worktrees/<project>/.ocfast/inbox/`, created by a trusted local broker. It is never a free filesystem path. By default the wrapper refuses to run as root, a mismatched user, a symlinked project, an unknown model, a missing private profile, or a path outside `/srv/oc-dev/worktrees`.

Successful/failed one-shot runs write a 0600 **short** JSON receipt in `<worktree>/.ocfast/runs/<uuid>.json`; private stdout/stderr are stored separately but trimmed after exit to at most 8 KiB / 4 KiB (this does NOT cap temporary disk writes during the process). Receipt includes job ID, timestamps, model, exit status and task SHA-256, but never the prompt, API key or a fabricated cost. `cost_usd: null` means **UNKNOWN**, not free.

Normal `oc-fast` does not use `--auto`: the V2 permission fragment already explicitly allows routine editing, shell, webfetch and search (nested subagents disabled in startup mode). It blocks direct file tools outside the worktree and hard-denies a set of operations including Git push. **This is not a security boundary against arbitrary code executed by the shell.** Only the OS identity, file permissions, separate Git clone and absence of privileged credentials provide meaningful host isolation. Do not place customer data/keys in the worktree. Additional container/sandbox isolation is recommended before exposing this to other tenants. Some registered skills/plugins may add their own permissions; test the effective configuration.

No git push/merge/production deploy is implemented in `oc-fast.py`. The agent can edit and run focused tests; a trusted review/publisher component must create the PR.

## RemDesk orchestration — required next integration

**Current ChatGPT-connected RemDesk can write/read authorized workspaces and delegate to DSHREM workers, but exposes no `opencode.task` or `opencode.result` tool.** This PR alone does NOT make ChatGPT able to call OpenCode on biba2.

Install only after owner-approved broker PR and least-privilege acceptance:

1. A new bounded `opencode.task.submit` tool authenticates the Tvijo account and checks project-specific RBAC/owner scopes, per-user concurrent job count and daily ceiling. It accepts `project_slug`, predefined model alias, short task, and maximum wall time — **not** arbitrary shell, directory, env variables or executable path.
2. A trusted root-owned bridge atomically writes the approved ticket into `ocdev`'s private inbox. It launches an `ocdev` worker through a single fixed entry point (not root OpenCode), never rewires the shared service, and records a task ID with a durable receipt. No broader access to `ocdev` HOME or credentials is granted to the AI model.
3. `opencode.task.status` and `opencode.task.result` return bounded status/results, changed-path list, test exit code, PR candidate and real cost/UNKNOWN. Do not copy raw project files, secrets or complete log files into a public chat.
4. On passing tests the broker may prepare a candidate Git branch/PR through a separately scoped GitHub App. Pushing, merging, deployment, privileged host actions and paid-budget increases remain outside the agent's direct authority.
5. RemDesk public tenant MCP remains read-only unless the account is explicitly granted a scope for this project. Owner-only operation and per-project approval are separate from DeepInfra keys.

**Until this broker is implemented and verified, I can prepare Git code/tasks, write an authorized handoff via RemDesk, and inspect receipts available through the connector, but cannot truthfully claim to directly start OpenCode from this chat.**

## Startup fast mode (no customers / tiny prepaid accounts)

**Goal: maximum coding throughput with minimal infrastructure.** The operator intentionally accepts the risk of losing a small prepaid balance while validating demand. We do not build a token-accounting SaaS, invoice reconciliation service, frequent credit-balance polling, approval prompts per edit, or elaborate tracing for this MVP.

- Use one low-balance account/key per experimental provider (typically **$2–$6 available**, at the operator's discretion), disable auto-top-up and pay-as-you-go overdraft if supported, and set provider-side key/workspace credit ceilings where supported. Do not assume the balance is a hard maximum: in-flight requests may finish after a credit cap is reached.
- The OpenRouter key can have its own spend/credit limit. See [OpenRouter official key-credit limit guidance](https://learn.openrouter.ai/courses/first-request/create-an-api-key) and [settings](https://openrouter.ai/settings/keys). This cap is managed by the provider, not polled in each OpenCode call.
- OpenCode V2 `agents.build.steps=10` limits the primary agent's model steps for **each user task**. No nested subagent calls in this startup profile; RemDesk can manage multiple independent workers later. A new user request starts a new step allowance.
- `oc-fast.py` defaults to **300 seconds** per one-shot job, accepts 60–1800 seconds when explicitly specified and keeps only the last 8 KiB stdout / 4 KiB stderr after completion. Output is private 0600, not published to users. One short receipt is enough: model, job ID, exit code, elapsed time, cost **UNKNOWN** unless confirmed externally.
- Within the isolated `ocdev` worktree, normal edits and focused tests proceed without questions. No automated Git push, production deployment, host privilege escalation or secret-file reads; those boundaries are independent of the small API balance.
- If the agent loops or fails after two repair attempts, stop and return a partial result. Failed calls with unknown billing state are not automatically retried across DeepInfra/DeepSeek/OpenRouter.
- No need to compute cost per operation in this startup phase. The operator can glance at provider dashboards after a work session. A small balance is a risk budget, **not** a verifiable security boundary or guaranteed invoice ceiling.

**Important:** If provider access is through a post-paid account, revolving credit, shared billing account or auto-replenishment, keeping "$6" as a UI balance is insufficient. Prefer a separate low-limit key and no automatic reload. Never store the account's master key in an autonomous worker with arbitrary shell access.

## Cost and performance
Use one model route per task, chosen before dispatch by the pinned ADR-187 helper. DeepInfra/DeepSeek/OpenRouter billing is not inferred from OpenCode's return code; unknown costs are not zero. No cross-provider retry on uncertain charges. Keep the task instructions compact; avoid loading the entire duplicated ~48k-token rules pack for every short fix, but retain the project's required safety instructions.

## Offline checks
```bash
python3 -m unittest discover -s docs/integrations/examples/opencode-fast -p 'test_*.py' -v
python3 -m py_compile docs/integrations/examples/opencode-fast/oc-fast.py
```

No paid API calls or server changes in these tests. Deployment of `ocdev`, integration in RemDesk policy and handling real customer work require separate review and explicit operator approval.
