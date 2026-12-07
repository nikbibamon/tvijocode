# OC-FAST installed on biba2 — 2026-12-07

Status: **working launch verified offline**. No paid model call, no root
OpenCode change, no shared-service restart during this work.

Owner instruction: implement the minimal autonomous OC-FAST, keep the root
OpenCode untouched, no billing, no paid tests without approval.

## What was installed

| Item | Path | Owner / mode |
| --- | --- | --- |
| OS identity | `ocdev` (uid 1001, gid 1001, no sudo/groups) | — |
| Home / config | `/srv/oc-dev` | ocdev 0750 |
| Fast profile | `/srv/oc-dev/.config/opencode-fast/opencode.json` | ocdev 0644 |
| Fast rules | `/srv/oc-dev/.config/opencode-fast/AGENTS.md` | ocdev 0644 |
| Session DB / data | `/srv/oc-dev/.local/share/opencode` -> `/mnt/HC_Volume_107088246/oc-dev/data` | ocdev, DB 0600 |
| Worktrees | `/mnt/HC_Volume_107088246/oc-dev/worktrees` | ocdev 0750 |
| Project clone | `/mnt/HC_Volume_107088246/oc-dev/worktrees/aios-fast` (branch `main`) | ocdev |
| OpenCode binary | `/usr/local/lib/opencode/opencode` (2.4.5) | root 0755 |
| Worker | `/usr/local/lib/tvijo/oc-fast.py` (from PR #23) | root 0644 |
| ADR-187 router | `/usr/local/share/tvijo/pick_model.py` | root 0755 |
| Launcher | `/usr/local/bin/oc-fast` | root 0755 |

`ocdev` service port is set to **49474** so it never collides with the root
service on 49374; the launcher itself uses `--standalone` with port 0.

## Commands

```bash
oc-fast aios-fast tui --model ds41f
oc-fast aios-fast tui --model glm53f
oc-fast aios-fast run --model ds41f --task "Fix the focused unit test"
oc-fast aios-fast run --model auto --task "..." --dry-run
```

Five selectors: `glm53f`, `ds41f`, `official`, `or`, `orf`; `auto` uses the
ADR-187 clock rule (official off-peak, DeepInfra in peak). The model is chosen
once per task and never switched in-flight.

Fast profile: `agents.build.steps=10`, nested subagents denied, edit/shell/
webfetch allowed inside the non-root worktree, `update` disabled and
`logLevel=warn`. One-shot timeout defaults to 300 s (60–1800 allowed); local
logs are trimmed to 8 KiB stdout / 4 KiB stderr after exit; one 0600 receipt
with `cost_usd: null` (UNKNOWN, never zero).

## Evidence (all offline)

- PR #23 unit suite as `ocdev`: **8/8 PASS** (fake binary, no inference).
- Router test: **PASS** (5 aliases + auto selector).
- `oc-fast ... --dry-run` for all five aliases and `auto`: **PASS**, `user=ocdev`,
  `root_execution=false`, no prompt sent.
- Effective config: **steps=10**, 16 permissions, 18 policies, 4 providers.
- Isolation: `cat /root/ai-os-workspaces/.env` → Permission denied;
  `touch /var/aios/...` → Permission denied; worktree write → OK.
- TUI in tmux: `Build · DeepSeek V4.1 Flash 1017 (DeepInfra)`, process owner
  `ocdev`, private listener; root service PID unchanged; clean exit.
- Root OpenCode config hash unchanged:
  `64ddbd12fa3d4f3940f6488eba107fb665c05c885f38f05f142d31174c7e7787`.
- Live task with a provider: **NOT_RUN** (no paid approval).
- RemDesk `task.submit/status/result` broker: **NOT_RUN** (not implemented here;
  docs only).

## Provider money limits

- OpenRouter key: `limit` is **null** (no key cap). The current key cannot set a
  limit; a Provisioning API key is not present. Manual action:
  https://openrouter.ai/settings/keys — set a key limit and disable auto top-up.
- DeepInfra: no public balance/usage endpoint (404); set the limit in the
  dashboard manually.
- DeepSeek official: balance **$0.22** at review time.
- A $2–6 balance is a risk budget, not a hard ceiling: in-flight requests may
  finish after the cap. No auto retry of an ambiguous paid request.

## Rollback

```bash
pkill -u ocdev -f '/usr/local/lib/opencode/opencode' || true
rm -f /usr/local/bin/oc-fast /usr/local/lib/tvijo/oc-fast.py
rm -f /usr/local/share/tvijo/pick_model.py /usr/local/lib/opencode/opencode
userdel -r ocdev
rm -rf /mnt/HC_Volume_107088246/oc-dev
```

The root service (`opencode serve --service`, PID 973414) and
`/root/.config/opencode` are not touched by rollback.

## Creation commands used

```bash
useradd --create-home --home-dir /srv/oc-dev --shell /bin/bash ocdev
install -d -m 0755 /usr/local/lib/opencode /usr/local/lib/tvijo /usr/local/share/tvijo
install -m 0755 /root/.opencode/bin/opencode /usr/local/lib/opencode/opencode
install -d -o ocdev -g ocdev -m 0750 /srv/oc-dev/.config/opencode-fast \
  /srv/oc-dev/.local/share /srv/oc-dev/.local/state /mnt/HC_Volume_107088246/oc-dev/data
ln -s /mnt/HC_Volume_107088246/oc-dev/data /srv/oc-dev/.local/share/opencode
git clone --no-hardlinks --depth 1 file:///root/ai-os-workspaces/ai-os \
  /mnt/HC_Volume_107088246/oc-dev/worktrees/aios-fast
# then fetch/checkout origin/main and chown -R ocdev:ocdev
```

Credentials were imported into `ocdev`'s own OpenCode DB from the existing
env file without printing values; the temporary import file was mode 0600 and
deleted. No key string is stored in this repository or in the profile JSON.
