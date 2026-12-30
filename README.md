# grok-contract

[![CI](https://github.com/hee55e/grok-contract/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/hee55e/grok-contract/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Catch incompatible Grok request settings before sending a prompt.**

An independent Python library by [Hee Lee](https://github.com/hee55e).
It checks requests against bundled model rules, not a live endpoint.
A local pass does not guarantee API acceptance. No runtime dependencies.

**[Grok in KAIT: one search, two direct answers](docs/grok-in-kait.md)** · [Watch the runtime (2:16)](https://raw.githubusercontent.com/hee55e/kait-proof/master/kait-demo-2026-12-11.mp4) · [Try Studio without signing in](https://hee55e.github.io/kait-public/)

I build KAIT, a runtime where each agent has its own model and tools. For a Korean research assistant, I wanted Grok to look up a changing event schedule but answer a question about an idiom without opening a browser. [The field note](docs/grok-in-kait.md) separates those live checks from the offline request checks below.

## Try it offline: same prompt, three settings

A shared client may supply a default penalty of `0`. Dropping that default
is different from silently discarding a penalty someone explicitly requested.
Run [the example](examples/preflight.py) from the repository root with Python 3.10+:

```bash
python -m examples.preflight
```

```text
0 -> {"input": "Explain backoff.", "model": "grok-4.7"}
0.7 -> blocked: presence_penalty
false -> blocked: presence_penalty
```

The last case catches a Python trap: `False == 0`, but JSON `false` is not a
numeric default. No API key, network call, or paid inference is involved.

More by Hee Lee: [KAIT agent runtime demo](https://github.com/hee55e/kait-proof) · [Browser automation contracts](https://github.com/hee55e/browser-contract).

## Install

```bash
pip install grok-contract
```

From the repository instead, if you prefer to track `main`:

```bash
pip install git+https://github.com/hee55e/grok-contract.git
```

To work on the library itself:

```bash
git clone https://github.com/hee55e/grok-contract
cd grok-contract
python -m pytest tests -q
```

Requires Python 3.10+. CI runs the suite on Python 3.10, 3.11 and 3.12.

Published on PyPI as [`grok-contract`](https://pypi.org/project/grok-contract/).
The main branch may include changes not yet on PyPI.

---

## What it checks

Five properties, each enforced by tests:

1. **Local validation.** The builder checks covered fields against the named
   model’s bundled rules and reports unsupported settings locally.
2. **Per-model, never global.** Effort values, agent count, context window,
   image parameters, tool wire types and schema keywords are all resolved
   against the specific model. There is no "one value for every Grok model".
3. **A no-op is dropped; a real request raises.** Removing `presence_penalty: 0`
   changes nothing, so it is dropped silently. Removing `presence_penalty: 0.7`
   would change the answer, so it raises instead.
4. **Billing-relevant facts are encoded or refused, never guessed.** Where xAI
   documents a cost consequence — a redirect target, a served tier — it is data
   you can read. Where it does not, the value stays `None` rather than a guess.
5. **Opaque data stays opaque.** Compaction `encrypted_content` is passed
   through byte-for-byte and never parsed, cleaned or re-encoded.

---

## Model capability matrix

Everything below is per model. Capability is **not** uniform across the family:
`grok-4.20-0309-non-reasoning` has no reasoning capability while its reasoning
sibling does, and they share a context window.

### Text and reasoning models

| Model | Context | Max output | `reasoning.effort` values | Default | `none` behavior |
|---|---|---|---|---|---|
| `grok-4.7` | 500K | no published limit | `low` `medium` `high` `xhigh` | `high` | not supported → clamps to `low` |
| `grok-4.6` | 500K | no published limit | `low` `medium` `high` `xhigh` | `high` | not supported → clamps to `low` |
| `grok-4.5` | 500K | 100K | `low` `medium` `high` | `high` | not supported → clamps to `low` |
| `grok-4.3` | 1M | 100K | `none` `low` `medium` `high` | `low` | **supported** |
| `grok-build-0.1` | 256K | 64K | *no effort dial* | — | — |
| `grok-4.20-0309-reasoning` | 1M | 100K | *no effort dial* | — | — |
| `grok-4.20-0309-non-reasoning` | 1M | 100K | *no effort dial* | — | — |
| `grok-4.20-multi-agent-0309` | 2M | 100K | `low` `medium` `high` `xhigh` | omitted | — |

Reading the matrix:

- **`xhigh` is real on 4.7/4.6 and absent on 4.5.** A shared value set is wrong
  on one of them.
- **Only `grok-4.3` accepts `none`.** On 4.7/4.6/4.5 reasoning cannot be
  disabled, so a configured `none` clamps to `low` — the nearest supported
  intent — rather than being forwarded as a `400`.
- **"No effort dial" is not "not a reasoning model".**
  `grok-4.20-0309-reasoning` reasons; it simply has no effort parameter.
- **`no published limit` is a fact, not a missing value.** `max_output_tokens`
  is `None` for 4.7/4.6 because xAI publishes no text-output cap.

### The multi-agent model is different in kind

On `grok-4.20-multi-agent-0309`, `effort` does **not** control thinking depth.
It selects how many agents collaborate:

| `effort` | Agents |
|---|---|
| `low` | 4 |
| `medium` | 4 |
| `high` | 16 |
| `xhigh` | 16 |

Treating it as a reasoning dial changes cost and latency by a factor of four
between adjacent values. `high` is not "think harder" — it is "run four times
as many agents".

### Image models

All three use the JSON image endpoints (`/images/generations`, `/images/edits`),
**not** the Responses API.

| Model | Aspect ratios | Edit inputs | `quality` | Notes |
|---|---|---|---|---|
| `grok-imagine-image-2.0` | base + `21:9` `5:2` | up to 5 | `low` `medium` `auto` | extended parameter set |
| `grok-imagine-image` | base only | up to 3 | *not supported* | |
| `grok-imagine-image-quality` | base only | up to 3 | *not supported* | redirects to Image 2 |

Base ratios: `1:1` `16:9` `9:16` `4:3` `3:4` `3:2` `2:3` `2:1` `1:2` `19.5:9`
`9:19.5` `20:9` `9:20` `auto`.

---

## The failures this prevents

| What a portable config sends | What xAI does | What this package does |
|---|---|---|
| `presence_penalty: 0` on a reasoning model | `400` — field unsupported | Drops it: a zero penalty is a client default, not a request |
| `presence_penalty: 0.7` on a reasoning model | `400` | Raises, naming the field |
| `reasoning.effort: "xhigh"` on `grok-4.5` | `400` | Raises; `xhigh` exists only on 4.7/4.6 |
| `reasoning.effort` on `grok-4.20-0309-reasoning` | `400` — no effort dial | Removes effort, keeps the rest of the reasoning block |
| `include: ["web_search_call_output"]` | `400` — unknown include | Translates to `web_search_call.action.sources` |
| `{"minLength": 1}` in a structured-output schema | `400`, no field named | Strips it, and can report which keyword it removed |
| `type: "code_execution"` as a tool | `400` — wrong wire type | Sends `code_interpreter` |
| `quality` on `grok-imagine-image` | silently ignored | Refuses: only Image 2 has `quality` |
| `aspect_ratio` on a single-image edit | silently ignored | Drops it; xAI derives the ratio from the input |
| `service_tier: "default"` | identical to omitting it | Never sent; only `priority` goes on the wire |

---

## Usage

### Build a request that xAI accepts

```python
from grok_contract import build_responses_payload

payload = build_responses_payload(
    "grok-4.7",
    "Explain why a retry loop needs backoff.",
    reasoning_effort="high",
    # A portable config carries these; xAI reasoning models reject them.
    # Pass provider-shaped leftovers through `extra` — they are inspected,
    # not forwarded blindly.
    extra={
        "presence_penalty": 0,
        "frequency_penalty": 0.0,
        "stop": [],
    },
)
# {'model': 'grok-4.7', 'input': '...', 'reasoning': {'effort': 'high'}}
# presence_penalty / frequency_penalty / stop are gone.
# reasoning.effort survived because grok-4.7 implements it.
```

A real penalty is not silently discarded:

```python
build_responses_payload("grok-4.7", "hi", extra={"presence_penalty": 0.7})
# GrokContractError: xAI reasoning model grok-4.7 does not support presence_penalty.
# Only a no-op default (0 / empty) is tolerated and dropped.
```

### Resolve effort per model

```python
from grok_contract import resolve_effort, agent_count_for_effort

resolve_effort("grok-4.7", "none")   # "low"  — reasoning cannot be disabled
resolve_effort("grok-4.3", "none")   # "none" — genuinely supported
resolve_effort("grok-4.5", "xhigh")  # "high" — xhigh does not exist on 4.5

agent_count_for_effort("grok-4.20-multi-agent-0309", "high")   # 16
agent_count_for_effort("grok-4.7", "high")                     # None — depth, not agents
```

Use `resolve_effort_strict` when you would rather be told your value was
ignored than discover later that a different effort ran.

### Native tools

```python
from grok_contract import (
    build_web_search_tool, build_x_search_tool,
    build_code_execution_tool, build_mcp_tool,
)

build_code_execution_tool()          # {"type": "code_interpreter"}
build_web_search_tool(allowed_domains=["x.ai", "docs.x.ai"])
build_x_search_tool(allowed_x_handles=["@xai"], from_date="2026-01-01")

# Both lists at once is rejected by xAI, so it fails here:
build_web_search_tool(allowed_domains=["x.ai"], excluded_domains=["spam.example"])
# GrokContractError: xAI web_search cannot set allowed and excluded lists together
```

Remote MCP only. `connector_id` and `require_approval` are OpenAI-shaped fields
xAI does not implement, so they are dropped rather than forwarded:

```python
build_mcp_tool("https://mcp.example.com/mcp", connector_id="conn_123")
# {"type": "mcp", "server_url": "..."}  — connector_id is not forwarded
```

### Images

```python
from grok_contract import build_image_payload

build_image_payload("grok-imagine-image-2.0", "a lighthouse at dusk", aspect_ratio="21:9")
# ok — 21:9 exists only on the 2.0 model

build_image_payload("grok-imagine-image", "a lighthouse at dusk", aspect_ratio="21:9")
# GrokContractError: grok-imagine-image does not accept aspect_ratio='21:9'
```

Persist the result to the Files API. `filename` is required; the expiry window
is one hour to thirty days:

```python
build_image_payload(
    "grok-imagine-image-2.0",
    "a lighthouse at dusk",
    storage_options={"filename": "lighthouse.png", "expires_after": 86_400},
)
```

### Compaction

`POST /v1/responses/compact` returns one opaque item. Pass it back unchanged,
and put new turns **after** it:

```python
from grok_contract import build_compacted_input

input_items = build_compacted_input(compaction_item, new_turns)
# [compaction item, *new_turns]
```

`encrypted_content` is never decoded. A malformed item is rejected locally
rather than corrupting the continuation.

### Continuation and stale recovery

```python
from grok_contract import continuation_policy, is_stale_response_error

continuation_policy(store=False, has_previous_response_id=True)
# ContinuationPolicy(allowed=False, reason="store=false without a WebSocket
# connection cache: there is no server-side state to continue from")
```

`GrokClient.create_response` retries once on `previous_response_not_found`
(HTTP 400) with the full history and no `previous_response_id` — the only form
that can succeed, since the referenced response is gone.

### Live client

```python
import os
from grok_contract import GrokClient

client = GrokClient(api_key=os.environ["XAI_API_KEY"])

response = client.create_response(
    model="grok-4.7",
    input_items="Say hello in five words.",
    store=False,
)
print(response["output"])
```

Streaming returns parsed SSE events:

```python
for event in client.stream_response(model="grok-4.7", input_items="Count to three."):
    print(event.get("type"))
```

---

## Details that are easy to get wrong

- **Retired slugs still work, and bill as their target.** `grok-3`,
  `grok-4-0709`, `grok-code-fast-1` and others are still accepted and silently
  redirected, **charged at the target model's rate**. `REDIRECTS` records each
  target, and `billing_model_for()` follows the chain to the end. Reasoning
  slugs land on `grok-4.3` at `low`; non-reasoning slugs at `none`.
- **`grok-imagine-image-quality` is not retired but does redirect.** It
  resolves to Image 2 at quality `low`, so pinning it does not pin the old
  model.
- **`service_tier` is billed on what the response echoes, not what you asked
  for.** A request can ask for `priority` and be served standard. Read
  `is_priority_billed(response)`, never your own request setting.
- **`grok-4.7` returns encrypted reasoning without being asked.** The other
  Grok 4 reasoning models need `include=["reasoning.encrypted_content"]`.
  Omitting it there silently loses reasoning continuity.
- **`mcp_call_output` maps to nothing.** xAI returns MCP call output without any
  `include` value, so requesting it is invalid rather than redundant.
- **Include aliases are not cosmetic.** `web_search_call_output` →
  `web_search_call.action.sources`, `code_execution_call_output` →
  `code_interpreter_call.outputs`, `collections_search_call_output` →
  `file_search_call.results`.
- **`file_search` and `collections_search` are the same tool.** xAI's shape uses
  `collections`; the OpenAI-compatible alias uses `vector_store_ids`. Both are
  accepted.
- **WebSocket mode is deliberately not wrapped.** xAI serves Responses over
  `wss://api.x.ai/v1/responses` with a connection-local cache. That cache is
  what makes stateless continuation safe across `store=false`. An HTTP wrapper
  owns no socket, so it suppresses the `previous_response_id` optimization
  instead of attempting and recovering from it.

---

## How these facts were established

Every constant in this package traces to a specific xAI API behavior, and each
one is recorded in [docs/observed-behavior.md](docs/observed-behavior.md) with a
provenance class and a reproducible probe:

| Class | Meaning |
|---|---|
| `DOC` | Stated in xAI's API documentation for the endpoint or field. |
| `OBS` | Observed against the live API: a rejection whose error named the field, or a response field that differed from the request. |
| `OBS+` | Observed **and** contradicted the documented or intuitive expectation. |

The `OBS+` entries are the reason this library exists. They are the facts a
careful engineer still gets wrong, because the API accepts the request and does
something other than what the field name implies:

- `xhigh` is accepted on `grok-4.7`/`grok-4.6` and rejected on `grok-4.5` — the
  value set is per model, not per family.
- `effort` on `grok-4.20-multi-agent-0309` selects agent count (4 or 16), not
  thinking depth. Adjacent values differ by 4× in work.
- `service_tier: "default"` is identical to omitting the field, and the premium
  is billed on the tier the **response** echoes rather than the one requested.
- A redirected legacy slug is billed at the target model's rate, so a pinned
  slug is neither pinned nor priced as itself.
- `code_execution` must be sent on the wire as `code_interpreter`.
- `quality` on the older image models is not implemented, so a value set for
  them is ignored rather than applied.
- A single-image edit ignores `aspect_ratio`, because xAI derives it from the
  input.
- `grok-4.7` returns encrypted reasoning without being asked; the other Grok 4
  reasoning models need the `include` entry or continuity is lost silently.

Two limits on these claims, stated plainly:

- **Facts were not re-verified against the live API at release time.** They
  record behavior as understood when the integration was built. The probe in
  each evidence row is how you re-check one; if xAI changes a contract, an issue
  is welcome.
- **No usage, adoption or performance claims are made anywhere in this
  repository.** There is nothing to cite for them, so there are none. What this
  library claims is narrower and checkable: the request it builds is one xAI
  accepts for the model you named, and `247` tests assert that.

---

## Design rules

1. **Drop a no-op, raise on a real request.** The only silent transformations
   are ones that cannot change the result.
2. **Normalize per model, never globally.** An aspect ratio, an effort value, a
   schema keyword, a tool wire type — all resolved against the specific model.
3. **Fail before the network.** A contract error is local, readable, and names
   the field. A `400` from xAI names nothing.
4. **Never guess a documented-unknown.** Where xAI states no value, the answer
   is `None`, not a plausible default. `grok-4-0709`'s redirect effort is
   unknown and stays unknown.
5. **No dependencies.** The package must run after a clone with no install step,
   so the contract can be inspected and verified without trusting a lockfile.

---

## Scope

This is the **contract layer**, and that boundary is deliberate: it owns the
difference between "a request my config produced" and "a request xAI will
accept", which is where portable integrations break. It does not own
conversation storage, retries beyond the documented stale-continuation
recovery, token accounting, or application state — those belong to your
application, and wrapping them here would mean shipping a half-SDK whose
opinions you would have to fight.

What it does own is complete for that boundary: model capability, reasoning and
sampling, structured-output schemas, include aliases, native tools, image
parameters and storage, compaction passthrough, continuation policy, and
billing-relevant redirect and tier facts.

---

## Test coverage

247 tests, grouped by the failure each one prevents:

| File | Covers |
|---|---|
| `test_reasoning.py` | no-op vs. real sampling values, effort support per model |
| `test_capabilities.py` | effort matrix, `none` clamping, agent count, context windows |
| `test_schema.py` | default stripping, unsupported keyword removal, path reporting |
| `test_include_and_image.py` | include aliases, per-model aspect ratios, edit limits |
| `test_image_and_encrypted_reasoning.py` | quality gating, single-edit ratio, storage options, encrypted-reasoning asymmetry |
| `test_tools.py` | wire types, filter caps, allow/exclude exclusivity, MCP restrictions |
| `test_compaction_and_continuation.py` | opaque passthrough, ordering, stale recovery, `store=false` policy |
| `test_service_tier_and_retired.py` | tier omission, response-echoed billing, redirect table |

Model behavior may change between releases. See the evidence notes above.

## License

MIT — see [LICENSE](LICENSE).
