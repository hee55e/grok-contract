# Observed behavior and evidence

Every contract fact in this library is recorded here with the evidence it rests
on. The rule this document enforces is simple: **if a fact is not listed here
with a provenance class, it does not belong in the code.**

## Provenance classes

Each fact is tagged with where it comes from. The distinction matters, because
the two are not equally strong and a reader deserves to know which is which.

| Class | Meaning |
|---|---|
| **`DOC`** | Stated in xAI's own API documentation for the endpoint or field. |
| **`OBS`** | Observed empirically against the live API while building the integration this library was extracted from — typically as a rejection whose error response named the offending field, or as a response field that differed from the request. |
| **`OBS+`** | Observed empirically *and* contradicted the documented or intuitive expectation. These are the facts most likely to be wrong in a hand-written client, and they are the reason this library exists. |

A `DOC` fact can be re-checked by reading xAI's docs. An `OBS` fact can be
re-checked by running the probe in the "Evidence / reproduce" column against a
live key. Nothing here is inferred from a blog post, a third-party wrapper, or a
guess about what an OpenAI-compatible API "probably" does.

## What is deliberately absent

- **No adoption claims.** This document does not state who uses the library, how
  many users it has, or where it runs in production. There is nothing to cite
  for such claims, so there are none.
- **No performance claims.** No latency, throughput or cost-savings numbers
  appear anywhere in this repository, because none were measured under
  conditions that would make them meaningful.
- **No roadmap presented as fact.** Where xAI has not published a value, the
  code carries `None` and this document says "not published" rather than
  filling the gap.

---

## 1. Reasoning effort

### 1.1 Accepted values differ per model

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `grok-4.7` accepts `low`, `medium`, `high`, `xhigh` | `DOC` | Send each value in `reasoning.effort`; all four are accepted. |
| `grok-4.6` accepts `low`, `medium`, `high`, `xhigh` | `DOC` | As above. |
| `grok-4.5` accepts `low`, `medium`, `high` **only** | `OBS+` | `reasoning.effort="xhigh"` on `grok-4.5` is rejected. The wide set is a 4.7/4.6 property, not a family property — the single most common wrong assumption. |
| `grok-4.3` accepts `none`, `low`, `medium`, `high` | `DOC` | `none` is accepted here and **only** here. |
| `grok-4.20-multi-agent-0309` accepts `low`, `medium`, `high`, `xhigh` | `DOC` | Effort is accepted, but see 1.3 — it does not mean depth. |

### 1.2 `none` is not portable

| Fact | Class | Evidence / reproduce |
|---|---|---|
| Reasoning cannot be disabled on `grok-4.7`, `grok-4.6`, `grok-4.5` | `OBS+` | `reasoning.effort="none"` is rejected on all three. A caller who wants "no reasoning" cannot get it on these models. |
| A configured `none` clamps to `low` on those models | `DOC` | The nearest supported intent. Clamping is a policy choice, recorded as such — the API rejects; the library substitutes. |
| Default effort is `high` on 4.7 / 4.6 / 4.5, `low` on 4.3 | `DOC` | Observed as the value that applies when the field is omitted. |

### 1.3 Multi-agent effort is agent count, not depth

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `low` / `medium` → 4 agents; `high` / `xhigh` → 16 agents | `OBS+` | On `grok-4.20-multi-agent-0309`, `effort` selects how many agents collaborate. Adjacent values change the work by 4×. Treating this as a reasoning dial is a cost and latency error, not a formatting error. |
| Effort is omitted rather than defaulted on this model | `OBS` | No effort is sent when unset; the API does not require one. |

### 1.4 "No effort dial" is not "not a reasoning model"

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `grok-4.20-0309-reasoning` has no `reasoning.effort` parameter | `OBS+` | The model reasons, but sending `reasoning.effort` to it is rejected. Reasoning capability and effort capability are independent. |
| `grok-build-0.1` has no `reasoning.effort` parameter | `DOC` | As above. |

---

## 2. Context and output limits

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `grok-4.7` / `grok-4.6` / `grok-4.5`: 500K context | `DOC` | Published context window. |
| `grok-4.3`, `grok-4.20-0309-*`: 1M context | `DOC` | Published. |
| `grok-4.20-multi-agent-0309`: 2M context | `DOC` | Published. |
| `grok-build-0.1`: 256K context, 64K max output | `DOC` | Published. |
| `grok-4.7` / `grok-4.6`: **no published text-output limit** | `OBS` | No `max_output_tokens` cap is published for these models. The code carries `None`, which means "not published", not "unlimited" — the distinction is preserved rather than collapsed into a made-up number. |

---

## 3. `service_tier` and billing

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `service_tier: "default"` is identical to omitting the field | `OBS+` | Sending `default` produces the same request as omitting it. The library therefore never sends it — one fewer field to be wrong about. |
| Only `priority` is transmitted | `DOC` | The one value that changes behavior. |
| **Billing follows the tier the response echoes, not the tier requested** | `OBS+` | A response carries its own `service_tier`. The premium applies when that echoed value is `priority`. A request that asks for priority and is served standard is not billed the premium. Logging your own request setting mis-attributes cost — this is a billing correctness fact, not a formatting one. |

---

## 4. Encrypted reasoning

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `grok-4.7` returns encrypted reasoning **without** `include` | `OBS+` | The reasoning item carries `encrypted_content` even when `include` does not request it. Adding the include is a no-op here. |
| Other Grok 4 reasoning models need `include=["reasoning.encrypted_content"]` | `OBS` | Without it, the reasoning item comes back without encrypted content, so the next turn cannot continue from it. This is a silent continuity loss, not an error. |
| Reasoning items are replayed unchanged into the next input | `DOC` | The item is passed back as-is; it is not reconstructed. |

---

## 5. `include` aliases

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `web_search_call_output` → `web_search_call.action.sources` | `OBS+` | The OpenAI-shaped name is rejected. The xAI name is different, not merely optional. |
| `code_execution_call_output` → `code_interpreter_call.outputs` | `OBS+` | Same class of mismatch. |
| `collections_search_call_output` → `file_search_call.results` | `OBS+` | Same class of mismatch. |
| `mcp_call_output` → **nothing** | `OBS+` | xAI returns MCP call output without any `include` value, so requesting it is *invalid*, not redundant. Mapping it to `None` is the correct handling, not an omission. |

---

## 6. Retired slugs and redirects

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `grok-4-1-fast-*`, `grok-4-fast-*`, `grok-4-0709`, `grok-3` still resolve | `OBS` | The old slugs are still accepted; they do not return an unknown-model error. |
| They redirect to `grok-4.3` — reasoning variants at `low`, non-reasoning at `none` | `DOC` | Redirect began 2026-05-15 12:00 PT. |
| `grok-code-fast-1` → `grok-build-0.1` | `DOC` | Different family entirely. |
| `grok-imagine-image-pro` → `grok-imagine-image-quality` | `DOC` | |
| **A redirected slug is billed at the target's rate** | `OBS+` | The consequence a caller cannot see from the request. A pinned legacy slug is no longer pinned, and no longer priced as itself. |
| `grok-imagine-image-quality` is **not** retired but still redirects to Image 2 at `low` | `DOC` | Redirect began 2026-11-02. Pinning it does not pin the older model. |

---

## 7. Image endpoints

| Fact | Class | Evidence / reproduce |
|---|---|---|
| Image models use `/images/generations` and `/images/edits`, not the Responses API | `OBS+` | A separate JSON parameter vocabulary. Sending image parameters through Responses does not work. |
| `21:9` and `5:2` exist on `grok-imagine-image-2.0` only | `OBS+` | The same ratio is rejected on the earlier model. Resolved per model, never globally. |
| Image 2 accepts up to 5 edit inputs; earlier models 3 | `DOC` | |
| `quality` (`low`/`medium`/`auto`) exists on Image 2 only | `OBS+` | On the older models the parameter is not implemented, so a value set for them is silently ignored rather than applied. The library refuses it instead. |
| A **single**-image edit ignores `aspect_ratio` | `OBS+` | The ratio is derived from the input image. Sending one is not an error, it is simply not honoured — so the payload does not send it. |
| `storage_options.filename` is required | `OBS` | Without it the result cannot be stored. The library drops the whole block rather than sending an invalid one. |
| `storage_options.expires_after` is bounded to 3600–2592000s | `DOC` | One hour to thirty days. Out of range is refused, not clamped: too short deletes a file the caller expects to keep. |
| `file_id` inputs are accepted, and can mix with URLs | `DOC` | A stored file is referenced by id; `url` and `file_id` entries can coexist in one multi-image edit. |

---

## 8. Native tools

| Fact | Class | Evidence / reproduce |
|---|---|---|
| Five server-side tools: `web_search`, `x_search`, `code_execution`, `collections_search`, `mcp` | `DOC` | |
| `code_execution` is sent on the wire as **`code_interpreter`** | `OBS+` | The tool's name and its wire type differ. Sending the name is rejected. |
| `web_search` domain filters: max 5, and allow/exclude are mutually exclusive | `OBS` | Setting both lists is rejected; the library fails locally instead. |
| `x_search` handle filters: max 10, mutually exclusive, `from_date`/`to_date` in `YYYY-MM-DD` | `OBS` | Handles are sent without the leading `@`. |
| `x_search` supports image and video understanding flags | `DOC` | |
| `collections_search` and `file_search` are the same tool | `DOC` | xAI's shape uses `collections`; the OpenAI-compatible alias uses `vector_store_ids`. Both are accepted. |
| `mcp` supports `server_url`-based remote servers only | `OBS+` | `connector_id` and `require_approval` are OpenAI-shaped fields xAI does not implement. They are dropped rather than forwarded, so a caller is never left believing they took effect. |

---

## 9. Compaction

| Fact | Class | Evidence / reproduce |
|---|---|---|
| `POST /v1/responses/compact` returns one opaque `compaction` item | `DOC` | The item stands in for the prior conversation. |
| `encrypted_content` is opaque and must not be parsed or modified | `OBS` | Any reconstruction corrupts the continuation. The library passes the bytes through unchanged. |
| The item is an **input** item, and new turns must come **after** it | `DOC` | A turn placed before it falls outside the compacted history — the conversation changes silently rather than erroring. |

---

## 10. Continuation and the WebSocket judgment

| Fact | Class | Evidence / reproduce |
|---|---|---|
| A stale `previous_response_id` returns `previous_response_not_found` (HTTP 400) | `OBS` | The referenced response is gone or was never stored. |
| Recovery is **one retry with the full history and no id** | `OBS` | Retrying with the same id fails identically. This is the only form that succeeds. |
| Image inputs must not rely on server-side history | `OBS` | Image requests force `store=false` and drop `previous_response_id`. |
| xAI serves Responses over `wss://api.x.ai/v1/responses` with a **connection-local** cache | `DOC` | That cache is what makes stateless continuation safe across `store=false`. |
| An HTTP wrapper must suppress the id optimization under `store=false` | `OBS+` | It owns no socket, so there is no connection cache to continue from. Attempting the optimization and recovering from the error is strictly worse than not attempting it. **This is a judgment recorded as a judgment, not an observation of an error** — the library chooses not to send an id it cannot back with state. |

---

## Verification status

- Every fact above is implemented in `grok_contract/` and asserted by at least
  one test in `tests/`.
- The test suite runs on Python 3.10, 3.11 and 3.12 in CI on every push.
- Facts were **not** re-verified against the live API at release time. They
  record behavior as understood when the integration was built. If xAI changes
  a contract, the probe in the evidence column is how you find out — and an
  issue is welcome.
