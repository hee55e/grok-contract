# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Per-fact evidence for every contract behavior listed below is recorded in
[docs/observed-behavior.md](docs/observed-behavior.md).

## [1.0.2] - 2026-12-11

### Changed

- Published to PyPI as `grok-contract`. `pip install grok-contract` now
  resolves; the `git+https` form still works and installs identical code.
- README no longer claims the package is absent from PyPI.

## [1.0.1] - 2026-12-11

### Fixed

- **The Usage example on the repository page did not run.** Both blocks under
  `## Usage` passed `presence_penalty`, `frequency_penalty` and `stop` as direct
  keyword arguments of `build_responses_payload`. The signature has no such
  parameters — provider-shaped leftovers travel through `extra=` — so the first
  code a visitor copies raised
  `TypeError: build_responses_payload() got an unexpected keyword argument
  'presence_penalty'` before any payload existed. The examples now use `extra=`,
  which is the path that still raises on a real penalty.
- **Packaging metadata that would stop building.** `project.license` was a TOML
  table and the classifiers carried `License :: OSI Approved :: MIT License`.
  Both are deprecated and are rejected by setuptools from 2027-02-18. Replaced
  with the SPDX string `license = "MIT"` plus `license-files`, so the wheel now
  emits `License-Expression: MIT`. The build is warning-free.

### Added

- **`tests/test_readme_examples.py`**: the documentation is now executed by the
  suite. One test runs the primary Usage block, one walks every
  `build_responses_payload(...)` call in the README and asserts each keyword is
  a real parameter, and one guards the inverse mistake by asserting the sampling
  fields never become named parameters. Verified by negative control: restoring
  the old README makes two of the three fail.

### Tests

250 tests, up from 247.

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
