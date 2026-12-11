"""grok-contract — make xAI Grok requests that the API actually accepts.

A portable client config written for OpenAI produces bodies xAI rejects:
``presence_penalty: 0`` on a reasoning model, ``reasoning.effort`` on a model
that does not implement it, OpenAI-shaped ``include`` values, ``default``
schema keywords, and image aspect ratios from the wrong model generation.

This package normalizes those before the request leaves the process, and
raises with a readable message when a value cannot be honored instead of
silently dropping it.
"""

from __future__ import annotations

from .client import GrokAPIError, GrokClient, build_responses_payload
from .image import (
    BASE_ASPECT_RATIOS,
    IMAGE_2_ASPECT_RATIOS,
    MAX_BATCH_SIZE,
    aspect_ratios_for,
    build_image_payload,
    max_edit_images_for,
)
from .include import INCLUDE_ALIAS_MAP, normalize_include_values
from .models import (
    MODELS,
    REASONING_EFFORT_MODELS,
    RETIRED_SLUGS,
    STRUCTURED_OUTPUT_TOOL_MODELS,
    UNSUPPORTED_SCHEMA_KEYS,
    XAI_BASE_URL,
    ModelSpec,
    is_reasoning_model,
    is_retired,
    resolve_model,
)
from .reasoning import (
    GrokContractError,
    drop_unsupported_reasoning_effort,
    is_noop_sampling_value,
    supports_reasoning_effort,
    validate_reasoning_request,
)
from .schema import (
    find_unsupported,
    prepare_schema,
    strip_json_schema_defaults,
    strip_unsupported,
    supports_structured_output_with_tools,
    validate_supported,
)

__version__ = "1.0.0"

__all__ = [
    "BASE_ASPECT_RATIOS",
    "GrokAPIError",
    "GrokClient",
    "GrokContractError",
    "IMAGE_2_ASPECT_RATIOS",
    "INCLUDE_ALIAS_MAP",
    "MAX_BATCH_SIZE",
    "MODELS",
    "ModelSpec",
    "REASONING_EFFORT_MODELS",
    "RETIRED_SLUGS",
    "STRUCTURED_OUTPUT_TOOL_MODELS",
    "UNSUPPORTED_SCHEMA_KEYS",
    "XAI_BASE_URL",
    "aspect_ratios_for",
    "build_image_payload",
    "build_responses_payload",
    "drop_unsupported_reasoning_effort",
    "find_unsupported",
    "is_noop_sampling_value",
    "is_reasoning_model",
    "is_retired",
    "max_edit_images_for",
    "normalize_include_values",
    "prepare_schema",
    "resolve_model",
    "strip_json_schema_defaults",
    "strip_unsupported",
    "supports_reasoning_effort",
    "supports_structured_output_with_tools",
    "validate_reasoning_request",
    "validate_supported",
]
