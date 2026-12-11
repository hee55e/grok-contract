"""Reasoning and sampling contract for xAI Grok reasoning models.

xAI reasoning models reject `presence_penalty`, `frequency_penalty` and `stop`
with a 400. The trap is that most clients persist a provider default of `0`
for the penalties and an empty list for `stop`, which are no-ops rather than
real requests. Sending those defaults fails a request that never asked for
anything. This module separates the two cases:

* a no-op default is dropped silently, because removing it changes nothing;
* a real value raises, because silently dropping it would change the answer.

`reasoning.effort` is only accepted on a subset of models. On any other
reasoning model it must be removed, not downgraded.
"""

from __future__ import annotations

from typing import Any, Final

from .models import REASONING_EFFORT_MODELS, is_reasoning_model

#: Fields xAI reasoning models do not implement.
UNSUPPORTED_REASONING_FIELDS: Final[tuple[str, ...]] = (
    "presence_penalty",
    "frequency_penalty",
    "stop",
)

#: Values xAI accepts for `reasoning.effort`.
REASONING_EFFORT_VALUES: Final[frozenset[str]] = frozenset(
    {"none", "low", "medium", "high", "xhigh"}
)


class GrokContractError(ValueError):
    """Raised when a request would be rejected by xAI, before it is sent."""


def is_noop_sampling_value(field_name: str, value: Any) -> bool:
    """True when the value is a client default that does not change sampling.

    A zero penalty and an empty stop list are the residue of an OpenAI-shaped
    config carried over to a provider that has no such option. A non-zero
    penalty or a real stop sequence is an explicit request and is not a no-op.
    """
    if field_name in {"presence_penalty", "frequency_penalty"}:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return False
        return float(value) == 0.0
    if field_name == "stop":
        if value is None:
            return True
        if isinstance(value, str):
            return not value.strip()
        if isinstance(value, (list, tuple)):
            return not any(isinstance(item, str) and item.strip() for item in value)
    return False


def supports_reasoning_effort(model_id: str) -> bool:
    return model_id in REASONING_EFFORT_MODELS


def drop_unsupported_reasoning_effort(payload: dict[str, Any]) -> bool:
    """Remove `reasoning.effort` / `reasoning_effort` when the model rejects it.

    Returns True when something was removed. The caller passes the model
    separately because the payload does not carry it.
    """
    removed = False
    reasoning = payload.get("reasoning")
    if isinstance(reasoning, dict) and "effort" in reasoning:
        trimmed = dict(reasoning)
        trimmed.pop("effort", None)
        if trimmed:
            payload["reasoning"] = trimmed
        else:
            payload.pop("reasoning", None)
        removed = True
    if payload.pop("reasoning_effort", None) is not None:
        removed = True
    return removed


def validate_reasoning_request(model_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize a request body for an xAI reasoning model, in place.

    Drops no-op sampling defaults, raises on real unsupported values, and
    removes `reasoning.effort` on models that do not implement it.
    """
    if not is_reasoning_model(model_id):
        return payload

    if not supports_reasoning_effort(model_id):
        reasoning = payload.get("reasoning")
        if isinstance(reasoning, dict) and "effort" in reasoning:
            raise GrokContractError(
                f"xAI reasoning.effort is not supported on {model_id}. "
                "Supported: grok-4.7, grok-4.6, grok-4.5, grok-4.3, grok-4.20-multi-agent."
            )
        if "reasoning_effort" in payload:
            raise GrokContractError(
                f"xAI reasoning_effort is not supported on {model_id}. "
                "Supported: grok-4.7, grok-4.6, grok-4.5, grok-4.3, grok-4.20-multi-agent."
            )

    for field_name in UNSUPPORTED_REASONING_FIELDS:
        if field_name not in payload:
            continue
        if is_noop_sampling_value(field_name, payload[field_name]):
            payload.pop(field_name, None)
            continue
        raise GrokContractError(
            f"xAI reasoning model {model_id} does not support {field_name}. "
            "Only a no-op default (0 / empty) is tolerated and dropped."
        )

    return payload
