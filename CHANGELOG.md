# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Per-fact evidence for every contract behavior listed below is recorded in
[docs/observed-behavior.md](docs/observed-behavior.md).

## [1.0.0] - 2026-12-11

First release as a complete per-model contract layer. Earlier commits in this
repository were a partial contract covering reasoning, schemas, includes and
image parameters; this release adds the remaining surfaces and the capability
matrix that ties them together.

### Added

- **Per-model capability matrix** (`capabilities.py`): accepted
  `reasoning.effort` values, defaults and `none` clamping resolved per model
  rather than globally. `xhigh` is a `grok-4.7`/`grok-4.6` property and is
  absent on `grok-4.5`; `none` is accepted only on `grok-4.3`.
- **Multi-agent effort semantics**: on `grok-4.20-multi-agent-0309`, `effort`
  selects the number of collaborating agents (`low`/`medium` → 4, `high`/
  `xhigh` → 16), not thinking depth.
- **Context and output limits** in the model catalog, with `None` preserved
  where xAI publishes no limit rather than substituting a guessed value.
- **`service_tier` contract** (`service_tier.py`): `default` is never sent
  because it is identical to omitting the field; billing is read from the tier
  the response echoes, not the tier requested.
- **Encrypted reasoning asymmetry**: `grok-4.7` returns encrypted reasoning
  without an `include` entry; other Grok 4 reasoning models require
  `include=["reasoning.encrypted_content"]`.
- **Retired-slug redirect table** (`retired.py`), including the billing
  consequence: a redirected slug is charged at the target model's rate.
  Redirect chains are followed to their end, so
  `grok-imagine-image-pro` → `grok-imagine-image-quality` → Image 2 resolves
  fully.
- **Native tool contracts** (`tools.py`): all five server-side tools, the
  `code_execution` → `code_interpreter` wire-type difference, filter caps
  (5 domains, 10 handles), allow/exclude exclusivity, and remote-only MCP that
  drops the unsupported `connector_id` / `require_approval` fields.
- **Compaction contract** (`compaction.py`): opaque `encrypted_content`
  passthrough that is never parsed or re-encoded, plus the ordering rule that
  new turns follow the compaction item.
- **Continuation policy** (`continuation.py`): stale
  `previous_response_id` recovery (one retry, full history, no id) and the
  `store=false` suppression an HTTP client needs because the connection-local
  cache that makes stateless continuation safe is WebSocket-only.
- **Image contract extensions**: `quality` gated to Image 2, `aspect_ratio`
  dropped on single-image edits (xAI derives it from the input),
  `storage_options` with a required `filename` and an expiry bounded to
  3600–2592000s, and `file_id` inputs that can mix with URLs.
- **`docs/observed-behavior.md`**: per-fact provenance with a class
  (`DOC` / `OBS` / `OBS+`) and a reproducible probe for each.
- **CI** (`.github/workflows/ci.yml`): test matrix on Python 3.10, 3.11 and
  3.12, plus a zero-dependency import check that fails if a third-party import
  enters the package.

### Changed

- `GrokContractError` and `GrokAPIError` moved to `errors.py` so every contract
  module shares one failure vocabulary. Both remain importable from the package
  root.
- `REASONING_EFFORT_MODELS` is now derived from the capability matrix, so the
  exported set and the per-model rules cannot drift apart.
- README rewritten to state the guarantee first and to include the model
  capability matrix, so per-model support can be judged without reading the
  source.
- Version bumped to `1.0.0` to match the `v1.0.0` tag.

### Fixed

- `resolve_redirect` stopped one hop short on chains that pass through a
  still-current model. `grok-imagine-image-quality` is not retired but does
  redirect to Image 2, so following only the retired table produced the wrong
  billing target. Chains now resolve through both kinds of hop.

### Tests

247 tests, up from 58. Every contract fact added in this release is asserted by
at least one test.

[1.0.0]: https://github.com/hee55e/grok-contract/releases/tag/v1.0.0
