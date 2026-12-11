# grok-contract

A portable client config written for OpenAI produces request bodies that the xAI
Grok API rejects. This package catches those before the request is sent, and
raises a readable error when a value cannot be honored instead of silently
dropping it.

Zero dependencies. Standard library only. `git clone` and run the tests.

```bash
python -m pytest tests -q
# 58 passed
```

---

## The problem this solves

Grok's Responses API is OpenAI-compatible in shape, not in contract. Moving a
working OpenAI integration onto `api.x.ai` fails in five specific places, and
each failure is an opaque `400` that names no field:

| What a portable config sends | What xAI does | What this package does |
|---|---|---|
| `presence_penalty: 0` on a reasoning model | `400` — field unsupported | Drops it: a zero penalty is a client default, not a request |
| `presence_penalty: 0.7` on a reasoning model | `400` | Raises, naming the field — dropping it would change the answer |
| `reasoning.effort` on `grok-4.20-0309-reasoning` | `400` — effort not implemented | Removes effort, keeps the rest of the reasoning block |
| `include: ["web_search_call_output"]` | `400` — unknown include | Translates to `web_search_call.action.sources` |
| `{"minLength": 1}` in a structured-output schema | `400`, no field named | Strips it, and can report exactly which keyword it removed |

The distinction that matters throughout: **a no-op default is dropped, a real
request raises.** Silently removing `presence_penalty: 0` changes nothing.
Silently removing `presence_penalty: 0.7` would make the caller believe a
constraint was applied when it was not.

---

## Install

No install. Clone and import:

```bash
git clone https://github.com/hee55e/grok-contract
cd grok-contract
python -m pytest tests -q
```

Requires Python 3.10+ (`X | None` annotations).

---

## Usage

### Build a request that xAI accepts

```python
from grok_contract import build_responses_payload

payload = build_responses_payload(
    "grok-4.7",
    "Explain why a retry loop needs backoff.",
    instructions="Be concise.",
    reasoning_effort="high",
    # A portable config carries these; xAI reasoning models reject them.
    presence_penalty=0,
    frequency_penalty=0.0,
    stop=[],
)
# presence_penalty / frequency_penalty / stop are gone.
# reasoning.effort survived because grok-4.7 implements it.
```

A real penalty is not silently discarded:

```python
build_responses_payload("grok-4.7", "hi", presence_penalty=0.7)
# GrokContractError: xAI reasoning model grok-4.7 does not support presence_penalty.
# Only a no-op default (0 / empty) is tolerated and dropped.
```

### Effort on a model that does not implement it

```python
payload = build_responses_payload(
    "grok-4.20-0309-reasoning", "hi", reasoning_effort="high"
)
# effort removed; the model still reasons, it just has no effort dial.
```

### Structured output

```python
from grok_contract import prepare_schema, validate_supported

schema = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "minLength": 1, "default": "untitled"},
    },
    "required": ["title"],
}
prepared = prepare_schema(schema)
# {"type": "object", "properties": {"title": {"type": "string"}}, "required": ["title"]}
validate_supported(prepared)  # passes
```

### Images

Grok does not serve image generation through the Responses API. It has its own
endpoints, and the two image model generations accept different values.

```python
from grok_contract import build_image_payload

build_image_payload("grok-imagine-image-2.0", "a lighthouse at dusk", aspect_ratio="21:9")
# ok — 21:9 exists only on the 2.0 model

build_image_payload("grok-imagine-image", "a lighthouse at dusk", aspect_ratio="21:9")
# GrokContractError: grok-imagine-image does not accept aspect_ratio='21:9'
```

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

## What is encoded here, and why it is worth trusting

Every constant in this package came from observing the live xAI API, not from
reading a summary of it. The details that are easy to get wrong:

- **Retired slugs still work.** `grok-4-0709`, `grok-code-fast-1`, `grok-3` and
  others are still accepted and silently redirected to a current model, billed
  at the target's rate. `RETIRED_SLUGS` records the mapping so a caller can see
  what their old slug actually became.
- **`service_tier: "default"` is not sent.** xAI treats it as identical to
  omitting the field, so only `"priority"` is ever transmitted. The served tier
  echoed in the response is what gets billed, not what was requested.
- **`mcp_call_output` maps to nothing.** xAI returns MCP call output without any
  `include` value, so requesting it is invalid rather than redundant.
- **`grok-imagine-image-quality` redirects to `grok-imagine-image-2.0`.** The
  spec carries the redirect rather than pretending the slug is independent.
- **`grok-4.20-0309-non-reasoning` has no `reasoning` capability** while its
  reasoning sibling does, even though both share a context window. Capability
  is per model, not per family.

---

## Design rules

1. **Drop a no-op, raise on a real request.** The only silent transformations
   are ones that cannot change the result.
2. **Normalize per model, never globally.** An aspect ratio, an effort value, a
   schema keyword — all resolved against the specific model.
3. **Fail before the network.** A contract error is local, readable, and names
   the field. A `400` from xAI names nothing.
4. **No dependencies.** The package must run after a clone with no install step,
   so the contract can be inspected and verified without trusting a lockfile.

---

## Test coverage

58 tests, grouped by the failure each one prevents:

- `test_reasoning.py` — no-op vs. real sampling values, effort support per model
- `test_schema.py` — default stripping, unsupported keyword removal, path reporting
- `test_include_and_image.py` — include aliases, per-model aspect ratios, edit limits

```bash
python -m pytest tests -q
```

---

## Scope

This is the contract layer, not a full SDK. It does not manage conversation
state, retries, or token accounting — those belong to the application. What it
does own is the boundary between "a request my config produced" and "a request
xAI will accept", which is where portable integrations actually break.

## License

MIT — see [LICENSE](LICENSE).
