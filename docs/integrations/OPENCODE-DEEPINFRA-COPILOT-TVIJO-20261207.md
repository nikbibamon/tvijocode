# OpenCode + DeepInfra + GitHub Copilot / VS Code + TVIJO MCP

**Status (7 December 2026): configuration guide, NOT an end-to-end acceptance receipt.**

OpenCode, VS Code Copilot and TVIJO are independent components. A model connection in OpenCode does not configure Copilot or authenticate a RemDesk session. Use a separate least-privilege connection for each.

## Three connections

| Client | Model access | TVIJO tools | Charge / identity |
| --- | --- | --- | --- |
| OpenCode on Linux | DeepInfra OpenAI-compatible provider (BYOK) | TVIJO RemDesk remote MCP; optional local `tvijo-dshrem-mcp` | DeepInfra key bills provider; TVIJO account/scopes separate |
| GitHub Copilot chat in VS Code | Add DeepInfra as BYOK **Custom Endpoint** | TVIJO MCP HTTP or approved local stdio MCP | BYOK billing separate; Copilot inline completions are not replaced |
| TVIJO products | RemDesk host policies, DSHREM tasks, VSIX / TvijoCode | Host-scoped tools and audited tasks | TVIJO entitlement, server policy, optional paid task cap |

Do not imply any OpenAI/Copilot subscription includes DeepInfra or paid Tvijo calls.

## OpenCode (V2 provider schema)

First inspect `opencode --version` and existing config; do not overwrite concurrent agent setup or place a secret in Git.

A **configuration example**, not a claim that this exact model has passed tool-calling tests:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "providers": {
    "deepinfra": {
      "name": "DeepInfra BYOK",
      "env": ["DEEPINFRA_TOKEN"],
      "package": "@opencode/ai/providers/openai-compatible",
      "settings": {
        "baseURL": "https://api.deepinfra.com/v1/openai"
      },
      "models": {
        "zai-org/GLM-5.3-Flash": {
          "name": "GLM-5.3-Flash on DeepInfra"
        }
      }
    }
  },
  "mcp": {
    "servers": {
      "tvijoRemDesk": {
        "type": "remote",
        "url": "https://mcp.tvijo.com/mcp"
      }
    }
  }
}
```

Model ID above is published by DeepInfra as an endpoint example; confirm it appears in the current account/catalog, has suitable coding and tool-calling behavior, and meets cost/latency goals. Do not hardcode an untested model as the production default. For the chosen runtime, check actual OpenCode V1/V2 schema before editing.

After configuration:

```sh
opencode --version
opencode mcp list
# If TVIJO is configured and needs auth:
opencode mcp auth tvijoRemDesk
```

OpenCode's remote MCP uses OAuth (PKCE) by default; on SSH servers the loopback callback needs the documented remote-browser handoff. Never paste a real OAuth code into a PR or chat transcript. Start with read-only `tools/list` and host health. A public tenant RemDesk may be read-only; no root/shell grant follows from model access.

## VS Code / GitHub Copilot (separate settings)

1. In VS Code select **Copilot harness**; run **Chat: Manage Language Models** → **Add Models** → **Custom Endpoint**. The older OpenAI Compatible provider is deprecated.
2. Configure a **Chat Completions** endpoint, for example `https://api.deepinfra.com/v1/openai/chat/completions`, an exact currently available DeepInfra model ID, and its API key through VS Code credentials. Use API type `chat-completions` and enable agent tool calling only after an actual tool-call test.
3. For Copilot harness check `chat.agentHost.byokModels.enabled` (experimental) and organization BYOK policy. BYOK works for Chat/agent features only; inline completions, semantic search and embeddings may still use GitHub-managed models or features.
4. Add TVIJO tools separately using **Chat: Open Customizations → MCP Servers → Add Server → HTTP**, server URL `https://mcp.tvijo.com/mcp`; complete publisher OAuth. The portable Copilot config is `~/.copilot/mcp-config.json` or an eligible workspace `.mcp.json` with root key `mcpServers`. Do not paste an OpenCode `mcp.servers` object into it.
5. Alternative for bounded paid TVIJO tasks: the existing local stdio package `tvijo-dshrem-mcp` (see [MCP setup](../mcp/README.md)); it uses existing Tvijo sign-in and an explicit spending cap. Installation is distinct from RemDesk remote MCP and does not grant Linux write access.

Portable Copilot MCP **definition example**, without credentials:

```json
{
  "mcpServers": {
    "tvijoRemDesk": {
      "type": "http",
      "url": "https://mcp.tvijo.com/mcp"
    }
  }
}
```

Do not assume Copilot and OpenCode share model keys, OAuth tokens, sessions, history, context windows or enabled tools; each must be tested independently in its own harness and execution host.

## Security and billability

- Provider key: in each client's secure credentials or environment, never in project config or source, chat, logs or GitHub CI.
- DeepInfra BYOK: user/provider billing. It does **not** automatically send usage through the TVIJO ledger or add a TVIJO markup.
- TVIJO Managed: separate opt-in gateway, subscription/balance and billable-task ledger; never describe it as equivalent to BYOK.
- RemDesk: a bounded remote MCP host policy with OAuth and allowed tools, NOT an unrestricted shell or automatic production deploy.
- Tool calls can send project content to the chosen model provider. Review project data privacy and permissions.
- Check expected costs/actual usage; do not make live paid requests solely to validate a config without owner-approved spending budget. If a paid call times out, never retry blindly.

## Server acceptance matrix

All entries start **NOT_RUN** until evidenced by the actual server agent:

| Test | Evidence required |
| --- | --- |
| OpenCode installed | executable path, version, identity, sanitized config (no secrets) |
| OpenCode DeepInfra configured | provider/model available, valid endpoint, key present (masked) |
| OpenCode model E2E | one approved bounded test, usage/cost receipt; tool-calling result if needed |
| VS Code Copilot BYOK | DeepInfra appears in actual model picker; tool call succeeds with supported model |
| OpenCode TVIJO MCP | OAuth, tools/list and safe read-only health |
| Copilot TVIJO MCP | independently signed-in Copilot harness and safe read-only tool call |
| Billing separation | direct BYOK billed by DeepInfra; TVIJO DSHREM calls only after explicit opt-in |
| Security | no credential disclosure, no policy escalation, no accidental Git changes |

### Official documentation

- [OpenCode providers](https://opencode.ai/docs/providers)
- [OpenCode MCP and OAuth](https://opencode.ai/docs/mcp-servers)
- [VS Code model BYOK](https://code.visualstudio.com/docs/agent-customization/model-providers)
- [VS Code MCP](https://code.visualstudio.com/docs/agent-customization/mcp-servers)
- [Copilot native MCP configuration](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)
- [DeepInfra API endpoint](https://deepinfra.com/blog/glm-5-3-flash-documentation-integration-guide)

**Owner instruction:** Integrate only after inspecting the actual OpenCode/Copilot configuration and any in-progress installation. Do not modify the shared infrastructure by deploying this Markdown. This is documentation, not an implementation claim.
