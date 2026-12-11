"""xAI Grok contract layer.

Grok's Responses API is OpenAI-compatible in shape, not in contract. A portable
client config produces bodies xAI rejects — a zero penalty on a reasoning model,
``reasoning.effort`` on a model that has no effort dial, an OpenAI-shaped
``include`` value, a ``minLength`` in a structured-output schema, an image aspect
ratio from the wrong model generation.

This package owns that boundary. It encodes what each Grok model actually
accepts, normalizes a request before it leaves the process, and raises a
readable error when a value cannot be honored rather than dropping it silently.

What it guarantees:

* a request body built here is one xAI accepts for the named model;
* every per-model difference — effort values, agent count, context window,
  image parameters, tool wire types — is resolved against that model;
* anything that changes billing is either encoded or refused, never guessed.

Standard library only, so the contract can be read and run after a clone.
"""

from __future__ import annotations

from .capabilities import (
    EFFORT_UNSUPPORTED_MODELS,
    MODEL_ALIASES,
    MULTI_AGENT_COUNT,
    EffortSpec,
    agent_count_for_effort,
    canonical_model,
    effort_spec,
    effort_values_for,
    resolve_effort,
    resolve_effort_strict,
    supports_reasoning_effort,
)
from .client import GrokClient, build_responses_payload
from .compaction import (
    COMPACT_ENDPOINT,
    COMPACTION_ITEM_TYPE,
    build_compacted_input,
    compaction_position,
    find_compaction_items,
    is_compaction_item,
    items_before_compaction,
    passthrough_compaction_item,
    validate_compaction_item,
)
from .continuation import (
    STALE_RESPONSE_ERROR,
    WEBSOCKET_ENDPOINT,
    ContinuationPolicy,
    continuation_policy,
    is_stale_response_error,
    recovery_payload,
)
from .errors import GrokAPIError, GrokContractError
from .image import (
    BASE_ASPECT_RATIOS,
    DEFAULT_RESPONSE_FORMAT,
    IMAGE_2_ASPECT_RATIOS,
    IMAGE_2_MODEL,
    IMAGE_MODELS,
    MAX_BATCH_SIZE,
    STORAGE_EXPIRES_MAX_SECONDS,
    STORAGE_EXPIRES_MIN_SECONDS,
    VENDOR_DEFAULT_QUALITY,
    aspect_ratios_for,
    build_image_payload,
    build_storage_options,
    endpoint_for,
    max_edit_images_for,
    normalize_storage_expires_after,
    supports_quality,
)
from .include import INCLUDE_ALIAS_MAP, normalize_include_values
from .models import (
    MODELS,
    STRUCTURED_OUTPUT_TOOL_MODELS,
    UNSUPPORTED_SCHEMA_KEYS,
    XAI_BASE_URL,
    XAI_DEFAULT_TIMEOUT_SECONDS,
    XAI_ENCRYPTED_REASONING_INCLUDE,
    ModelSpec,
    is_reasoning_model,
    resolve_model,
)
from .reasoning import (
    REASONING_EFFORT_VALUES,
    UNSUPPORTED_REASONING_FIELDS,
    always_returns_encrypted_reasoning,
    drop_unsupported_reasoning_effort,
    is_noop_sampling_value,
    needs_encrypted_reasoning_include,
    should_request_encrypted_reasoning,
    validate_reasoning_request,
)
from .retired import (
    LEGACY_IMAGE_REDIRECT_DATE,
    LEGACY_TEXT_REDIRECT_DATE,
    REDIRECTS,
    RETIRED_SLUGS,
    RedirectSpec,
    billing_model_for,
    is_retired,
    redirect_for,
    resolve_redirect,
)
from .schema import (
    find_unsupported,
    prepare_schema,
    strip_json_schema_defaults,
    strip_unsupported,
    supports_structured_output_with_tools,
    validate_supported,
)
from .service_tier import (
    SERVICE_TIERS,
    TRANSMITTED_TIER,
    apply_service_tier,
    is_priority_billed,
    normalize_service_tier,
    served_tier,
)
from .tools import (
    FILE_SEARCH_ALIAS,
    MAX_WEB_SEARCH_DOMAINS,
    MAX_X_SEARCH_HANDLES,
    NATIVE_TOOLS,
    WIRE_TYPES,
    build_code_execution_tool,
    build_collections_search_tool,
    build_mcp_tool,
    build_web_search_tool,
    build_x_search_tool,
    normalize_search_date,
    unsupported_mcp_fields,
    wire_type_for,
)

#: Single source of truth is ``pyproject.toml``. A hardcoded literal here drifts
#: from the packaging metadata the moment a release bumps one and not the other,
#: and then ``grok_contract.__version__`` reports a version that was never
#: published. Resolve it from the installed distribution and fall back to the
#: literal only when running from a source tree that was never installed.
try:  # pragma: no cover - depends on how the package was obtained
    from importlib.metadata import version as _dist_version

    __version__ = _dist_version("grok-contract")
except Exception:  # PackageNotFoundError, or a source tree that was never installed
    __version__ = "1.0.2"

#: Models that implement ``reasoning.effort``. Derived from the capability
#: matrix so the two can never disagree.
REASONING_EFFORT_MODELS: frozenset[str] = frozenset(
    model for model in MODELS if supports_reasoning_effort(model)
) | frozenset(
    alias for alias, target in MODEL_ALIASES.items() if supports_reasoning_effort(target)
)

__all__ = [
    # errors
    "GrokAPIError",
    "GrokContractError",
    # models
    "MODELS",
    "ModelSpec",
    "STRUCTURED_OUTPUT_TOOL_MODELS",
    "UNSUPPORTED_SCHEMA_KEYS",
    "XAI_BASE_URL",
    "XAI_DEFAULT_TIMEOUT_SECONDS",
    "XAI_ENCRYPTED_REASONING_INCLUDE",
    "is_reasoning_model",
    "resolve_model",
    # capabilities
    "EFFORT_UNSUPPORTED_MODELS",
    "MODEL_ALIASES",
    "MULTI_AGENT_COUNT",
    "REASONING_EFFORT_MODELS",
    "EffortSpec",
    "agent_count_for_effort",
    "canonical_model",
    "effort_spec",
    "effort_values_for",
    "resolve_effort",
    "resolve_effort_strict",
    "supports_reasoning_effort",
    # reasoning
    "REASONING_EFFORT_VALUES",
    "UNSUPPORTED_REASONING_FIELDS",
    "always_returns_encrypted_reasoning",
    "drop_unsupported_reasoning_effort",
    "is_noop_sampling_value",
    "needs_encrypted_reasoning_include",
    "should_request_encrypted_reasoning",
    "validate_reasoning_request",
    # include
    "INCLUDE_ALIAS_MAP",
    "normalize_include_values",
    # schema
    "find_unsupported",
    "prepare_schema",
    "strip_json_schema_defaults",
    "strip_unsupported",
    "supports_structured_output_with_tools",
    "validate_supported",
    # image
    "BASE_ASPECT_RATIOS",
    "DEFAULT_RESPONSE_FORMAT",
    "IMAGE_2_ASPECT_RATIOS",
    "IMAGE_2_MODEL",
    "IMAGE_MODELS",
    "MAX_BATCH_SIZE",
    "STORAGE_EXPIRES_MAX_SECONDS",
    "STORAGE_EXPIRES_MIN_SECONDS",
    "VENDOR_DEFAULT_QUALITY",
    "aspect_ratios_for",
    "build_image_payload",
    "build_storage_options",
    "endpoint_for",
    "max_edit_images_for",
    "normalize_storage_expires_after",
    "supports_quality",
    # retired
    "LEGACY_IMAGE_REDIRECT_DATE",
    "LEGACY_TEXT_REDIRECT_DATE",
    "REDIRECTS",
    "RETIRED_SLUGS",
    "RedirectSpec",
    "billing_model_for",
    "is_retired",
    "redirect_for",
    "resolve_redirect",
    # service tier
    "SERVICE_TIERS",
    "TRANSMITTED_TIER",
    "apply_service_tier",
    "is_priority_billed",
    "normalize_service_tier",
    "served_tier",
    # tools
    "FILE_SEARCH_ALIAS",
    "MAX_WEB_SEARCH_DOMAINS",
    "MAX_X_SEARCH_HANDLES",
    "NATIVE_TOOLS",
    "WIRE_TYPES",
    "build_code_execution_tool",
    "build_collections_search_tool",
    "build_mcp_tool",
    "build_web_search_tool",
    "build_x_search_tool",
    "normalize_search_date",
    "unsupported_mcp_fields",
    "wire_type_for",
    # compaction
    "COMPACT_ENDPOINT",
    "COMPACTION_ITEM_TYPE",
    "build_compacted_input",
    "compaction_position",
    "find_compaction_items",
    "is_compaction_item",
    "items_before_compaction",
    "passthrough_compaction_item",
    "validate_compaction_item",
    # continuation
    "STALE_RESPONSE_ERROR",
    "WEBSOCKET_ENDPOINT",
    "ContinuationPolicy",
    "continuation_policy",
    "is_stale_response_error",
    "recovery_payload",
    # client
    "GrokClient",
    "build_responses_payload",
]
