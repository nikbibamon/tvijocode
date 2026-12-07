# OpenCode / TVIJO P0 acceptance — 2026-12-07

Status: P0 review complete. No reinstalls, no model/default changes, no
provider inference and no shared-service restart were performed during this
review. Live config hash before and after:
`64ddbd12fa3d4f3940f6488eba107fb665c05c885f38f05f142d31174c7e7787`
(`/root/.config/opencode/opencode.json`).

This file returns PASS / FAIL / NOT_RUN with sanitized evidence. Fixes are
offered as files under `examples/opencode-safe-profile/`; the live `oc` wrapper
was not hot-patched.

## 1. Security identity and isolation

| Check | Result | Evidence |
| --- | --- | --- |
| Process owner | FAIL (least privilege) | `id`: `uid=0(root) gid=0(root) groups=0(root)`; `opencode serve --service` runs as root |
| Linux capabilities | FAIL (least privilege) | `/proc/973414/status`: `CapEff=000001ffffffffff`, `NoNewPrivs=0`, `Seccomp=0` (full root capability set) |
| Executable path | PASS (documented) | `/mnt/HC_Volume_107088246/aios-tools/opencode-home/bin/opencode` (v2.4.5) |
| Service registration | PASS | `/root/.local/state/opencode/service.json`, mode `0600` |
| Credential/session DB at rest | PASS | `/mnt/HC_Volume_107088246/aios-tools/opencode-data/opencode.db`, mode `0600` |
| Config/agent files | PASS (no secrets) | `/root/.config/opencode/opencode.json` and `AGENTS.md` mode `0644`, no keys inside |

A full-access coding agent with edit/shell/webfetch/subagent permissions running
as root is **not a safe default** for production or customer repositories. The
operator's own host can accept it consciously; a normal-development profile is
offered in section 7 and an optional dedicated OS identity script is included in
the PR (not executed).

## 2. Permission audit

Live profile (`/root/.config/opencode/opencode.json`):

- allow: `read *`, `edit *`, `shell *`, `webfetch *`, `subagent *`, `skill *`
- deny: `read **/.env`, `shell git clean *`, `shell git reset --hard *`

Rules are last-match-wins. Result:

| Check | Result | Evidence |
| --- | --- | --- |
| Secret boundary | FAIL | the `read **/.env` deny does not stop `shell`; `cat .env` matches `shell *` **allow** |
| Destructive-command boundary | FAIL (partial) | only two literal command prefixes denied; shell allow-all still permits `rm`, `mv`, `truncate`, reverse patches and indirect secret exfiltration |
| Web exfiltration boundary | FAIL | `webfetch *` allow, no domain allowlist |
| Subagent boundary | FAIL | `subagent *` allow, no depth/agent restriction |

The live wrapper also passes `--auto`, so nothing is asked. The safe profile in
`examples/opencode-safe-profile/opencode.json` changes edit/shell/webfetch/
subagent to `ask`, keeps the secret read denies, and is launched without
`--auto` (`oc-safe`).

## 3. Service network exposure

| Check | Result | Evidence |
| --- | --- | --- |
| Shared server bind | PASS | `ss -ltnp`: `127.0.0.1:49374` only, PID 973414 |
| Internet exposure | PASS | no non-loopback listener for opencode |
| Unauthenticated API | PASS | direct `curl POST /api/session` without service credentials → `401 UnauthorizedError` |
| Standalone private server | PASS | prototype bound `127.0.0.1:44725`, separate process, shared server untouched |

The shared HTTP service owns sessions, config and execution, but it is
loopback-only and requires the registration credential. Good.

## 4. Two concurrent sessions / `oc` interference

Dry, config-only test; **no inference**, no shared service restart:

- session A `ses_db087b301ffeo7hEtDjU53mpEb` created with
  `deepinfra-glm53f/glm53f`;
- session B `ses_db087b267ffeXJc3vn3oHFPY4I` created with
  `deepinfra-ds41f/ds41f`;
- A switched through `POST /api/session/{id}/model` to
  `openrouter/ds41f-or`;
- re-read: A = OpenRouter, B = DeepInfra, both `cost=0`, `tokens=0`;
- shared service PID and listener unchanged.

PASS: model selection is stored per session; switching one session does not
change another.

**Design risk — shared-service restart:** the current `/usr/local/bin/oc` TUI
path runs `opencode service set env OPENCODE_MODEL` and `opencode service
restart` whenever the policy model differs from the service env. A restart can
interrupt another session's in-flight turn (sessions persist, streams do not).
This path was deliberately **not executed** during review. Result: FAIL as a
design for concurrent users.

**Fix in this PR:** `examples/opencode-safe-profile/oc-process-scoped` launches
the TUI with `opencode --standalone` and a process-scoped `OPENCODE_MODEL`,
never touching the shared service. Prototype evidence: standalone TUI rendered
`Build · GLM 5.3 Flash (DeepInfra)`, private listener `127.0.0.1:44725`, shared
PID 973414 alive before and after, private listener gone after exit. PASS for
the prototype; live wrapper unchanged pending PR approval.

## 5. Cost and usage reconciliation

Token counts are from the stored step records; client costs from the CLI JSON.

| Run | Model selector | Steps | Input | Cache read | Output | Client cost | Provider receipt |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ds41f smoke | `deepinfra-ds41f/ds41f` | 1 | 12,024 | 384 | 2 | 0 (UNKNOWN) | no usage API (404) |
| glm53f smoke | `deepinfra-glm53f/glm53f` | 1 | 11,880 | 0 | 3 | 0 (UNKNOWN) | no usage API (404) |
| or smoke | `openrouter/ds41f-or` | 1 | 12,045 | 384 | 3 | $0.0023526126 | covered by key delta |
| official smoke | `deepseek-official/ds41f-official` | 1 | 12,368 | 0 | 2 | 0 (UNKNOWN) | balance only |
| auto run | `deepinfra-ds41f/ds41f` | 1 | 3,958 | 6,272 | 4 | 0 (UNKNOWN) | no usage API |
| floor run | `openrouter/ds41f-or-floor` | 1 | 40 | 10,368 | 5 (+1 reasoning) | $0.00010812 | covered by key delta |
| write test | `deepinfra-ds41f/ds41f` | 3 | 248 | 30,720 | 171 | 0 (UNKNOWN) | no usage API |
| instruction test | `deepinfra-ds41f/ds41f` | 1 | 47,990 | 1,664 | 204 | 0 (UNKNOWN) | no usage API |

Provider-side receipts and estimates:

- **OpenRouter** `/api/v1/key`: usage was `10.765880569` before the smoke and
  `10.768935001` after → account delta **$0.003054432**. Client-reported sum is
  $0.0024607326; **$0.0005936994 is unexplained** (routing/fees/rounding — not
  attributed, not treated as zero).
- **DeepInfra**: no public usage endpoint (`/v1/openai/usage`, `/v1/usage`,
  `/v1/billing/usage` → 404). Receipt **UNKNOWN**. Token estimates only:
  promo rates $0.098/$0.294/$0.00294 → **$0.00768547**; conservative table
  $0.20/$0.60/$0.006 → **$0.01568464**.
- **DeepSeek official**: `/user/balance` = **$0.22** now; no prior balance was
  recorded, so the delta is **UNKNOWN**. Token estimate at the observed peak
  window (Mon 07:33 UTC, `$0.30/$1.20`) = **$0.00371280**; off-peak would be
  $0.00185640.
- No retries: one `step_finish` per smoke run; the write test had 3 agent steps,
  all `cost=0`, and no provider retry marker.

Unknown cost is reported as UNKNOWN, never as zero. No paid request was made
during this P0 review.

## 6. Route policy / ADR-187 verification

- `tests/test_route_price.py` + `tests/test_ds41_official_route.py`:
  **30 passed**, rc=0.
- Policy at 2026-12-07 07:32 UTC (Monday, peak 06:00-10:00):
  `deepinfra-ds41f/ds41f` — correct per ADR-187.
- Off-peak the same code ranks the official `deepseek-flash` first.
- `:floor` is a routing variant, not a guaranteed price; the PR #21 caveat is
  preserved.

PASS for the clock/cost implementation. Five selectors remain present; no
default model or alias was changed.

## 7. Safe profile for normal development

Files in `examples/opencode-safe-profile/`:

- `opencode.json` — same five providers, models and aliases, but permissions:
  read allow except `.env`, `.ssh`, `*.pem`; edit/shell/webfetch/subagent =
  `ask`; a few read-only git commands allowed; no `--auto`.
- `AGENTS.md` — global rules for the private safe server (shared-worktree
  preservation, secrets, heavy-suite offload); avoids the `~/.claude/CLAUDE.md`
  fallback that the shared config normally replaces.
- `oc-safe` — launches with `OPENCODE_CONFIG_DIR` pointing at the profile and
  does not auto-approve.
- `oc-process-scoped` — fixed interactive launcher using `--standalone` and a
  process-scoped model; no shared-service mutation/restart.
- `install-os-identity.sh` — optional dedicated `ocdev` user + isolated
  worktree, **not executed**; needs owner approval because it changes the OS.

Measured nuance: the shared background service ignores a client-side
`OPENCODE_CONFIG_DIR` (debug shows `/root/.config/opencode/opencode.json`, 9
permissions). A private server started with `--standalone` does honor it
(debug shows `/root/.config/opencode-safe/opencode.json`, 16 permissions). That
is why `oc-safe` uses `--standalone`; changing the shared service config would
again mean mutating shared state.

Credentials live in the OpenCode data DB keyed by integration id; the safe
profile keeps the same provider ids, so keys remain usable without copying
secret strings. The optional OS identity needs its own key login.

## 8. Client integrations

| Check | Result | Evidence |
| --- | --- | --- |
| Interactive TUI start | PASS | tmux launch rendered `Ask anything…` and `Build · DeepSeek V4.1 Flash 1017 (DeepInfra)` |
| Interactive `/models` | PASS | picker listed provider groups; filtering `balanced` and `cheapest` showed both custom OpenRouter selectors |
| Interactive `/connect` | PASS (list only) | integration list includes OpenCode, OpenAI, Anthropic, GitHub Copilot, Google, 302.AI |
| Prompt/inference from TUI | NOT_RUN | deliberately not sent; no paid call |
| VS Code Copilot BYOK | NOT_RUN | `/root/.vscode-server/data/User/settings.json` (133 B) has no custom endpoint/BYOK entries; paid tool-call not approved |
| TVIJO RemDesk MCP | NOT_RUN | `opencode mcp list` → `No MCP servers configured`; config has no `mcp` key; nothing to preserve or test |

## 9. Project instruction size

Measured preset: 148,522 bytes total (global AGENTS 1,322; project AGENTS 28,903;
workspace CLAUDE 2,404; project CLAUDE 84,089; four `.clinerules` 13,039;
`.cursorrules` 9,379; `.windsurfrules` 5,861; Copilot instructions 3,525).
First ai-os call reported **47,990 input tokens + 1,664 cache-read**. Redundancy
candidate for a later, separately approved change: `.github/copilot-instructions.md`
repeats AGENTS.md and `.windsurfrules`/`.cursorrules` overlap (≈19 KB, ≈5k
tokens). Not changed here: safety rules stay, and the operator asked for the
current preset.

## 10. Live-state preservation

- Config hash unchanged (see top).
- Five credentials still stored; `auth list` shows five integrations.
- Models and aliases unchanged.
- No MCP server was configured before or after.
- Only additive artifacts created live: two empty dry sessions and tmux test
  sessions that were terminated. No shared service restart during review.
