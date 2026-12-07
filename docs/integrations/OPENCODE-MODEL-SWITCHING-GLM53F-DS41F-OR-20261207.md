# OpenCode provider switching: glm53f / ds41f / ds41f-or

**Date:** 2026-12-07. **Status:** reviewed config template; NOT a server install or paid model-call receipt.

Existing V2 OpenCode provider template: [opencode-three-provider-switch.example.json](./examples/opencode-three-provider-switch.example.json). **Merge its `providers` entries** into the current owner-approved OpenCode config, rather than overwriting it. First run `opencode --version` and identify whether the installed runtime uses V1 or V2. On V1, adapt to the documented schema; do not paste V2 JSON into V1.

## Keys and model IDs

| UI selector in OpenCode | Actual provider | API model ID | Credential environment |
| --- | --- | --- | --- |
| `deepinfra-glm53f/glm53f` | DeepInfra | `zai-org/GLM-5.3-Flash` | `DEEPINFRA_GLM53F_KEY` |
| `deepinfra-ds41f/ds41f` | DeepInfra | `deepseek-ai/DeepSeek-V4.1-Flash-1017` | `DEEPINFRA_DS41F_KEY` |
| `openrouter/ds41f-or` | OpenRouter | `deepseek/deepseek-v4.1-flash-1017` | `OPENROUTER_API_KEY` |
| `openrouter/ds41f-or-floor` | OpenRouter | `deepseek/deepseek-v4.1-flash-1017:floor` | `OPENROUTER_API_KEY` |

OpenRouter supports native routing. Keep the **native** `openrouter` provider package rather than replacing it with a generic OpenAI-compatible package: this retains OpenRouter-specific routing/reasoning behavior. `:floor` means cheapest-provider-first, *not a cost guarantee*. The normal model chooses providers by OpenRouter's quality/latency/cost algorithm.

If both DeepInfra profiles use the **same account key**, the operator may change both environment names to the single existing secure variable. If distinct DeepInfra keys were issued, keep them separate. **Never paste key strings into the JSON, GitHub PR, logs, chat or shell history.** Use the existing environment/credential manager for the agent process and check that each variable is *present*, without printing its value.

## Switching without overwriting OpenCode or VS Code settings

Inside OpenCode, use `/models` and select one of the listed profile IDs. Selecting it changes the **current session**, not the default. For a single run use `opencode run --model deepinfra-glm53f/glm53f "..." ` or the equivalent `--model openrouter/ds41f-or`. **These examples trigger billable model inference if actually run.** Do not execute them without an approved spending limit.

1. Preserve current `model`, other providers, MCP servers, existing sessions and keys.
2. Merge only the profile entries in the template into the installed V2 config, after a config backup.
3. Verify profile visibility using the OpenCode model catalogue and `/models` without generating a prompt.
4. Test model function calling, streaming, structured responses and long-context requirements with a separately approved **bounded** prompt. A provider supporting Chat Completions is not proof of agent tool-call compatibility.
5. Configure VS Code/Copilot **independently**. Copilot does not inherit OpenCode keys or its model picker. The TVIJO MCP connection is separate from model inference; keep OAuth, scopes and allowed operations unchanged.

## Snapshot of public prices (USD per 1M tokens)

| Candidate | Input (noncached) | Output | Cached input |
| --- | ---: | ---: | ---: |
| DeepInfra GLM-5.3-Flash | $0.15 | $0.50 | $0.03 |
| DeepInfra DeepSeek-V4.1-Flash-1017 | $0.098 | $0.294 | $0.00294 |
| OpenRouter DeepSeek-V4.1-Flash-1017 | **From** $0.02 | **From** $0.20 | **From** $0.001 |

**Sources checked 2026-12-07:** [DeepInfra GLM](https://deepinfra.com/glm), [DeepInfra DS41F 1017](https://deepinfra.com/deepseek-ai/DeepSeek-V4.1-Flash-1017/api), [OpenRouter DS41F pricing/providers](https://openrouter.ai/deepseek/deepseek-v4.1-flash-1017), [OpenRouter pricing](https://openrouter.ai/pricing). These are **volatile catalog snapshots**, not a quote for a customer's account. Pricing differs by endpoint/tier (Flex, Priority), promotion, chosen OpenRouter upstream, cache hit and payment method. OpenRouter Standard credit purchase currently carries a **5.5% platform fee (min $0.80 for card)**, not an added per-call markup.

**Illustrative arithmetic only, not an observed task:** at 1M uncached input tokens and 0.5M output tokens, the three snapshot costs above are $0.40 / $0.245 / $0.12 respectively. If OpenRouter routes at the shown minimum and the 5.5% purchase fee is allocated proportionally, its effective illustration is $0.1266 (minimum top-up fee excluded). **Do not promise this price on every request.**

For each completed task calculate:

```text
inference_usd = (uncached_input * input_rate + cached_input * cache_rate + output * output_rate) / 1e6
funding_usd   = allocatable_credit_purchase_fee   # OpenRouter only when applicable
accepted_task_cost = (all measured inference costs + allocated funding costs + paid retries) / accepted_tasks
```

Do not confuse per-token minimum with actual effective cost. Compare **three identical tasks** under identical prompt/context/tool budget, evaluating success criteria and cost:

- task success / correctness, tool-call completion, repeated attempts;
- first-token latency, total runtime, rate limits, HTTP 429/5xx, context behavior;
- tokens input, output, cache read, cost returned by each provider and actual charge reconciliation;
- provider/route identity when available; OpenRouter may select another upstream;
- privacy and routing constraints (e.g., data residency), with unknowns marked as unknown.

**Default selection:** do not change the user's current configured model until these comparisons are accepted. For price-only tests, `ds41f-or-floor` is a candidate. For more predictable attribution use direct DeepInfra DS41F. For other tasks benchmark GLM53F independently.

**Failover:** do not silently retry a paid operation through another gateway after a timeout or unknown billing outcome. OpenRouter has its own documented within-request provider fallback; client-side cross-gateway retries need separate idempotency and charge reconciliation. Never present an unknown charge as zero.

## Agent acceptance / deliverables

Read-only initial report: actual `opencode --version`, V1/V2 config schema, active provider IDs, selected model, **key presence booleans only**, actual OpenCode model listing and any existing TVIJO MCP registration. Then an isolated, secret-free config-diff PR if a shared config template changes; do not commit the working config itself.

Report status PASS/FAIL/NOT_RUN independently for:
- profile merge + OpenCode model selection for each of four selectors;
- keys loaded without exposure;
- model tool-call support and paid inference E2E (NOT_RUN without explicit budget);
- Copilot BYOK provider setup, distinct from OpenCode;
- TVIJO MCP OAuth/tools list, no permission escalation;
- cost table from provider receipts, spend counters and "unknown cost" rows.

**No production install, key relocation, provider payment, model call, service restart or automatic routing is authorized by this documentation file alone.**
