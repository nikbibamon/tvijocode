# RemDesk ↔ OC-FAST orchestration contract (proposed; not deployed)

This document describes a **future bounded RemDesk executor**, not a currently advertised MCP tool. The current ChatGPT-linked RemDesk connector cannot invoke OpenCode directly.

## Owner experience (target)

1. In ChatGPT owner says: "Исправь тест в ai-os через ds41f и сделай PR".
2. ChatGPT submits a structured task to the restricted `opencode.task.submit` connector: allowed project ID, short task, model alias `auto/ds41f/glm53f/or/orf/official`, wall-clock limit, and (when applicable) an independently enforced provider budget.
3. Broker resolves an **owner-approved project** to a disposable private worktree of the dedicated `ocdev` identity. It never accepts arbitrary filesystem paths, environment variables, argv, shell code, users, network targets or new scopes from the task payload.
4. A local trusted worker launches the pinned `oc-fast.py` as `ocdev` using `--standalone` and an explicit per-task model, then produces immutable status and a sanitized, bounded receipt.
5. ChatGPT uses `opencode.task.status` / `opencode.task.result` to inspect outcome and Git diff. An independently scoped Git publisher may create a **reviewable PR**, but does not merge, release, or deploy without the owner's explicit grant.
6. Operator can cancel the task; stopping one worker must never restart the shared root OpenCode service.

## Startup simplification — owner only, no new billing system

**Immediate MVP:** one owner account, one approved repository/worktree, one running task per project, three tools (submit/status/result), and one short receipt. Reuse existing RemDesk owner authorization and audited queue; **do not** build multi-tenant customer onboarding, invoicing, token-accounting dashboards or a new payments database now.

- The operator preloads only roughly $2–$6 on each experiment provider where possible, and disables auto-top-up. If the provider supports per-key caps, use them. **Provider caps may be exceeded by in-flight calls**; no guarantee of exactly $6 maximum.
- The broker does NOT perform per-step balance/usage polling. It records the chosen provider/model before dispatch and returns UNKNOWN for cost unless the provider supplies a trustworthy receipt. Owner may inspect balances manually later.
- Default job: up to 10 OpenCode build steps, up to 300 seconds wall time, no internal subagents, one active job per project. If it fails, give one succinct error and stop; no silent multi-provider retries or runaway loops.
- Log only one private small receipt plus bounded final output/error tails (8 KiB stdout, 4 KiB stderr). No verbose tracing of every token or shell command. Keep existing RemDesk security audit minimal and intact.
- Routine coding/read/edit/focused tests inside an `ocdev`-owned disposable worktree are automatic, with no repetitive user prompts. The trusted boundary for root commands, credential access and production deployment is unchanged.
- Use current authenticated owner-only connector; postpone other-customer roles, plans, billing UI, marketing metrics and extensive multi-tenant quotas until paid demand exists. Reuse a persistent job ID and idempotency check, however, so a repeated ChatGPT message cannot silently start a second expensive task.

## Scoped API, no arbitrary shell

Proposed input example (illustrative only):

```json
{
  "project": "aios-dev",
  "model_alias": "auto",
  "task": "Fix the failing focused unit test in this worktree and report evidence.",
  "max_runtime_seconds": 600,
  "idempotency_key": "user-supplied-uuid"
}
```

Exact schema must be validated with bounded sizes and rejected with a structured error when invalid. All task submissions require an authenticated owner session, grant to this project, and an operations window or explicit policy appropriate for unattended code editing. A client token for read-only MCP tools must never gain an automatic `exec` or `write` grant.

Proposed result:

```json
{
  "job_id": "server-issued-uuid",
  "status": "completed",
  "project": "aios-dev",
  "model": "deepinfra-ds41f/ds41f",
  "exit_code": 0,
  "changed_paths": ["src/example.py"],
  "tests": [{"name":"focused_pytest","result":"PASS"}],
  "candidate_pr_url": null,
  "cost_usd": null,
  "cost_status": "unknown",
  "operator_review_required": true
}
```

Never return a task prompt, provider key, OAuth code, cookies, raw customer file contents, full stderr/stdout, or private history in a publicly readable MCP result. The client may retrieve bounded redacted logs only under a separate approved owner-only operation.

## Execution boundary

- `remdesk` authenticated edge has no root access and no arbitrary command string.
- Use a root-owned, audited, **narrow allowlisted broker** and Unix socket or systemd unit to delegate to `ocdev`; verify peer identity and source grant. Do not let arbitrary `remdesk_fs_write` files under shared workspace trigger billing automatically.
- The `ocdev` process has a separate HOME, config, credentials and writable worktree. It cannot access root's SSH keys, production directories, Docker socket, host service controls or writable deployment paths.
- The agent has automatic editing, shell, webfetch and subagent tools **only within this OS isolation and disposable project copy**. Its OpenCode permission patterns are not a host security boundary for arbitrary shell commands.
- A model API key available to `ocdev` can be exposed by arbitrary shell executed as `ocdev`; give this identity only restricted low-budget credentials. For stronger isolation use a model proxy that keeps upstream credentials outside the worker.
- Code change publication needs a separate app identity. Do not give the unrestricted worker a GitHub write credential; stage/commit/diff in its own worktree, and let a trusted broker open the PR after policy checks.
- Never operate on `/root/ai-os-workspaces/ai-os` directly. Operator-owned root OpenCode is left unchanged.

## Cost / queuing / resilience

- Use the existing time/price policy ADR-187 **before** job creation; never change provider mid-task.
- Set per-project concurrent workers and queue bounds. Serialize writes to the same branch/worktree; allow independent worktrees for parallel tasks.
- A `max_runtime_seconds` is **not** a max-dollar cap. Enforce hard cost limits in a provider gateway/account and log actual usage when available; return UNKNOWN otherwise.
- No automatic cross-provider retry after an ambiguous charge or incomplete tool operation. Use idempotency key, ledger receipt and a reconciliation state.
- Save job IDs, policy hash, model routing receipt, exit code, error class and timestamps; redact credentials and data.
- Reject silent permission prompts in unattended runs as blocked; do not hang forever. The agent should execute normal project coding without prompts because approved in-scope actions are already allowed.
- Keep background service and owner sessions untouched; private `--standalone` per task.

## Implementation milestones

**M0 (this PR):** non-root `oc-fast.py`, fast V2 permission profile, instructions, offline tests and this broker contract. No production installer, no new RemDesk tool.

**M1 (operator-approved):** create `ocdev` safely, clone first project into private worktree and enroll dedicated low-budget provider credentials. Confirm a real OpenCode 2.4.5 isolated task and no root credentials accessible.

**M2 (separate PR in `nikbibamon/remdesk`):** implement submit/status/result tool + broker, RBAC, policy checks, quotas, receipts, cancel, auth, suite tests and allowlisted server deployment. Use DSHREM/cheap worker only as an optional model route; do not confuse its existing `remdesk_delegate` tool with OpenCode execution.

**M3 (reviewed pilot):** from this ChatGPT conversation submit one authorized, budgeted code task to a disposable worktree, verify changes, gather auditable result and create PR. Only then claim ChatGPT↔OpenCode orchestration **PASS**.

Current **M1/M2/M3 are NOT_RUN**. No external executable is installed or privileged policy modified by this PR.
