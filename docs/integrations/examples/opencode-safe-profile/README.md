# OpenCode safe profile (P0 hardening)

Files for the P0 acceptance report
[`../../OPENCODE-P0-ACCEPTANCE-20261207.md`](../../OPENCODE-P0-ACCEPTANCE-20261207.md).

| File | Purpose |
| --- | --- |
| `opencode.json` | Same five providers/models/aliases as the working host, but edit/shell/webfetch/subagent = `ask`, secret reads denied, no `--auto`. |
| `AGENTS.md` | Global rules for the private server (shared-worktree preservation, no secrets, no heavy suites). |
| `oc-safe` | Launches OpenCode with `OPENCODE_CONFIG_DIR` pointing at this profile, process-scoped `OPENCODE_MODEL`, and `--standalone`. Never restarts the shared service. |
| `oc-process-scoped` | Proposed replacement for the live `/usr/local/bin/oc`: same aliases and policy, but the TUI uses a private `--standalone` server instead of `service set env` + `service restart`. |
| `install-os-identity.sh` | Optional dedicated `ocdev` user + isolated worktree + binary copy. **Not executed; needs owner approval.** |

## Install the safe profile (no live model changes)

```bash
install -d -m 0750 /root/.config/opencode-safe
install -m 0644 opencode.json AGENTS.md /root/.config/opencode-safe/
install -m 0755 oc-safe /usr/local/bin/oc-safe
```

Run:

```bash
cd /root/ai-os-workspaces/ai-os
oc-safe                    # approvals on, policy model, private server
OC_MODEL=deepinfra-glm53f/glm53f oc-safe
```

## Why the shared service must not be mutated

The live `oc` TUI path calls `opencode service set env OPENCODE_MODEL` and
`opencode service restart` when the policy model differs from the service env.
That restart can interrupt another session's in-flight turn. Sessions keep their
own model (proven in the P0 dry test), but streams do not survive a restart.

`oc-process-scoped` / `oc-safe` use `opencode --standalone`: the model comes from
the process environment, the listener is another loopback port, and the shared
service PID never changes.

## Credentials

The provider credentials stay in the OpenCode data DB, keyed by integration id.
This profile uses the same ids, so no key string is copied into these files.
A dedicated OS identity (`install-os-identity.sh`) has its own data dir and needs
its own one-time `auth login`.
