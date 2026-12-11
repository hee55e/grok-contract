"""xAI Grok model catalog and capability sets.

Facts here were derived from observed xAI Responses API behaviour, not from
guessing. Where xAI retires a slug it keeps accepting it for a while and
silently redirects it, which is why retired slugs are listed separately from
active ones: sending a retired slug still works, but it bills at the target
model's rate and loses whatever the retired slug used to mean.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

XAI_BASE_URL: Final[str] = "https://api.x.ai/v1"
XAI_DEFAULT_TIMEOUT_SECONDS: Final[float] = 3600.0

#: xAI Responses include value that returns encrypted reasoning content so a
#: later turn can continue reasoning without re-sending plaintext reasoning.
XAI_ENCRYPTED_REASONING_INCLUDE: Final[str] = "reasoning.encrypted_content"


@dataclass(frozen=True)
class ModelSpec:
    id: str
    context_window: int | None
    max_output_tokens: int | None
    supports: frozenset[str] = field(default_factory=frozenset)
    redirect_model: str | None = None

    @property
    def is_reasoning(self) -> bool:
        return "reasoning" in self.supports

    @property
    def is_image(self) -> bool:
        return "image_generation" in self.supports


def _spec(
    model_id: str,
    context_window: int | None,
    max_output_tokens: int | None,
    supports: tuple[str, ...],
    redirect_model: str | None = None,
) -> ModelSpec:
    return ModelSpec(
        id=model_id,
        context_window=context_window,
        max_output_tokens=max_output_tokens,
        supports=frozenset(supports),
        redirect_model=redirect_model,
    )


_TEXT_SUPPORTS: Final[tuple[str, ...]] = (
    "text",
    "vision",
    "reasoning",
    "tools",
    "structured_outputs",
)

MODELS: Final[dict[str, ModelSpec]] = {
    spec.id: spec
    for spec in (
        _spec("grok-4.7", 500_000, None, _TEXT_SUPPORTS),
        _spec("grok-4.6", 500_000, None, _TEXT_SUPPORTS),
        _spec("grok-4.5", 500_000, 100_000, _TEXT_SUPPORTS),
        _spec("grok-4.3", 1_000_000, 100_000, _TEXT_SUPPORTS),
        _spec("grok-build-0.1", 256_000, 64_000, _TEXT_SUPPORTS),
        _spec("grok-4.20-0309-reasoning", 1_000_000, 100_000, _TEXT_SUPPORTS),
        _spec(
            "grok-4.20-0309-non-reasoning",
            1_000_000,
            100_000,
            ("text", "vision", "tools", "structured_outputs"),
        ),
        _spec("grok-4.20-multi-agent-0309", 2_000_000, 100_000, _TEXT_SUPPORTS),
        _spec("grok-imagine-image-2.0", None, None, ("image_generation",)),
        _spec("grok-imagine-image", None, None, ("image_generation",)),
        _spec(
            "grok-imagine-image-quality",
            None,
            None,
            ("image_generation",),
            redirect_model="grok-imagine-image-2.0",
        ),
    )
}

#: Slugs xAI still accepts but redirects. Sending one is not an error; it just
#: silently becomes the target model and bills at that model's rate.
RETIRED_SLUGS: Final[dict[str, str]] = {
    "grok-4-1-fast-reasoning": "grok-4.3",
    "grok-4-1-fast-non-reasoning": "grok-4.3",
    "grok-4-fast-reasoning": "grok-4.3",
    "grok-4-fast-non-reasoning": "grok-4.3",
    "grok-4-0709": "grok-4.3",
    "grok-code-fast-1": "grok-build-0.1",
    "grok-3": "grok-4.3",
    "grok-imagine-image-pro": "grok-imagine-image-quality",
}

#: Only these accept `reasoning.effort`. Everything else must omit it, and
#: sending it on another reasoning model is a 400, not a silent downgrade.
REASONING_EFFORT_MODELS: Final[frozenset[str]] = frozenset(
    {
        "grok-4.7",
        "grok-4.6",
        "grok-4.5",
        "grok-4.5-latest",
        "grok-4.3",
        "grok-4.3-latest",
        "grok-latest",
        "grok-4.20-multi-agent",
        "grok-4.20-multi-agent-0309",
    }
)

#: Reasoning models that reject presence_penalty / frequency_penalty / stop
#: outright unless the value is a no-op default.
REASONING_MODELS: Final[frozenset[str]] = frozenset(
    model_id for model_id, spec in MODELS.items() if spec.is_reasoning
) | frozenset({"grok-4.20", "grok-4.20-reasoning", "grok-4.20-reasoning-latest"})

#: Models that accept structured outputs together with tool calling.
STRUCTURED_OUTPUT_TOOL_MODELS: Final[frozenset[str]] = frozenset(
    {
        "grok-4.7",
        "grok-4.6",
        "grok-4.5",
        "grok-4.5-latest",
        "grok-4.3",
        "grok-4.3-latest",
        "grok-latest",
        "grok-build-0.1",
        "grok-code-fast",
        "grok-4.20",
        "grok-4.20-reasoning",
        "grok-4.20-reasoning-latest",
        "grok-4.20-0309-reasoning",
        "grok-4.20-non-reasoning",
        "grok-4.20-non-reasoning-latest",
        "grok-4.20-0309-non-reasoning",
        "grok-4.20-multi-agent",
        "grok-4.20-multi-agent-0309",
    }
)

#: JSON Schema keywords xAI rejects inside a structured-output schema.
UNSUPPORTED_SCHEMA_KEYS: Final[frozenset[str]] = frozenset(
    {
        "allOf",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "maxItem",
        "minContains",
        "maxContains",
    }
)


def resolve_model(model_id: str) -> ModelSpec | None:
    """Return the spec for an active model slug, or None when unknown."""
    return MODELS.get(model_id)


def is_retired(model_id: str) -> bool:
    return model_id in RETIRED_SLUGS


def is_reasoning_model(model_id: str) -> bool:
    spec = MODELS.get(model_id)
    if spec is not None:
        return spec.is_reasoning
    return model_id in REASONING_MODELS or "reasoning" in model_id
