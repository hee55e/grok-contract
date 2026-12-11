"""Structured-output schema normalization for xAI Grok.

xAI rejects a structured-output schema that contains keywords it does not
implement. The failure is a 400 at request time, far from the schema author,
so the schema is cleaned and validated locally first.

Two distinct operations, deliberately kept apart:

* ``strip_unsupported`` removes keywords that cannot change the meaning of an
  accepted schema (a ``minLength`` on a string that the model will fill anyway).
* ``validate_supported`` raises when the schema still cannot be expressed, so a
  caller is never left believing a constraint was enforced when it was dropped.
"""

from __future__ import annotations

import copy
from typing import Any

from .models import STRUCTURED_OUTPUT_TOOL_MODELS, UNSUPPORTED_SCHEMA_KEYS
from .reasoning import GrokContractError

#: Keys whose value is a schema (or list of schemas) and must be walked.
_SCHEMA_MAP_KEYS = ("properties", "patternProperties", "$defs", "definitions")
_SCHEMA_VALUE_KEYS = ("items", "additionalProperties", "not", "contains", "propertyNames")
_SCHEMA_LIST_KEYS = ("anyOf", "oneOf", "prefixItems", "allOf")


def strip_json_schema_defaults(schema: Any) -> Any:
    """Remove ``default`` values from a schema.

    A ``default`` is an annotation for form generators. xAI does not accept it
    in a structured-output schema, and removing it cannot change validation.
    """
    if isinstance(schema, dict):
        return {
            key: strip_json_schema_defaults(value)
            for key, value in schema.items()
            if key != "default"
        }
    if isinstance(schema, list):
        return [strip_json_schema_defaults(item) for item in schema]
    return schema


def strip_unsupported(schema: Any) -> Any:
    """Remove schema keywords xAI does not implement, recursively."""
    if isinstance(schema, dict):
        cleaned: dict[str, Any] = {}
        for key, value in schema.items():
            if key in UNSUPPORTED_SCHEMA_KEYS:
                continue
            cleaned[key] = strip_unsupported(value)
        return cleaned
    if isinstance(schema, list):
        return [strip_unsupported(item) for item in schema]
    return schema


def find_unsupported(schema: Any, path: str = "$") -> list[str]:
    """Return dotted paths of every unsupported keyword still present."""
    found: list[str] = []
    if isinstance(schema, dict):
        for key, value in schema.items():
            if key in UNSUPPORTED_SCHEMA_KEYS:
                found.append(f"{path}.{key}")
            found.extend(find_unsupported(value, f"{path}.{key}"))
    elif isinstance(schema, list):
        for index, item in enumerate(schema):
            found.extend(find_unsupported(item, f"{path}[{index}]"))
    return found


def prepare_schema(schema: dict[str, Any] | None) -> dict[str, Any]:
    """Produce the schema actually sent to xAI.

    An absent schema becomes an open object rather than being omitted, because
    xAI requires a schema whenever structured output is requested.
    """
    if not isinstance(schema, dict):
        return {"type": "object", "properties": {}}
    return strip_unsupported(strip_json_schema_defaults(copy.deepcopy(schema)))


def validate_supported(schema: dict[str, Any]) -> None:
    """Raise when a prepared schema still carries keywords xAI rejects."""
    remaining = find_unsupported(schema)
    if remaining:
        raise GrokContractError(
            "xAI structured output does not support these schema keywords: "
            + ", ".join(remaining)
        )


def supports_structured_output_with_tools(model_id: str) -> bool:
    """Whether this model accepts a response_format together with tools."""
    return model_id in STRUCTURED_OUTPUT_TOOL_MODELS
