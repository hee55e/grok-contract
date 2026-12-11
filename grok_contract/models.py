"""xAI Grok model catalog.

Two things make this catalog more than a list of names. First, capability is per
model, not per family: `grok-4.20-0309-non-reasoning` has no reasoning capability
while its reasoning sibling does, and they share a context window. Second, a
retired slug is not gone — xAI keeps accepting it and silently redirects it,
billed at the target's rate, so retired slugs are recorded separately rather
than being treated as unknown models.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from .retired import RETIRED_SLUGS, is_retired

__all__ = [
    "MODELS",
    "RETIRED_SLUGS",
    "STRUCTURED_OUTPUT_TOOL_MODELS",
    "UNSUPPORTED_SCHEMA_KEYS",
    "XAI_BASE_URL",
    "XAI_DEFAULT_TIMEOUT_SECONDS",
    "XAI_ENCRYPTED_REASONING_INCLUDE",
    "ModelSpec",
    "is_retired",
    "is_reasoning_model",
    "resolve_model",
]

XAI_BASE_URL: Final[str] = "https://api.x.ai/v1"
XAI_DEFAULT_TIMEOUT_SECONDS: Final[float] = 3600.0

#: xAI Responses include value that returns encrypted reasoning content so a
#: later turn can continue reasoning without re-sending plaintext reasoning.
XAI_ENCRYPTED_REASONING_INCLUDE: Final[str] = "reasoning.encrypted_content"


@dataclass(frozen=True)
class ModelSpec:
    """What one Grok model accepts and how much it can hold.

    ``max_output_tokens`` is ``None`` where xAI publishes no text-output limit,
    which is a fact about the model rather than a missing value.
    """

    id: str
    context_window: int | None
    max_output_tokens: int | None
    supports: frozenset[str] = field(default_factory=frozenset)
    knowledge_cutoff: str | None = None
    redirect_model: str | None = None

    @property
    def is_reasoning(self) -> bool:
        return "reasoning" in self.supports

    @property
    def is_image(self) -> bool:
        return "image_generation" in self.supports

    @property
    def has_published_output_limit(self) -> bool:
        return self.max_output_tokens is not None


def _spec(
    model_id: str,
    context_window: int | None,
    max_output_tokens: int | None,
    supports: tuple[str, ...],
    *,
    knowledge_cutoff: str | None = None,
    redirect_model: str | None = None,
) -> ModelSpec:
    return ModelSpec(
        id=model_id,
        context_window=context_window,
        max_output_tokens=max_output_tokens,
        supports=frozenset(supports),
        knowledge_cutoff=knowledge_cutoff,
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
        _spec(
            "grok-4.7",
            500_000,
            None,
            _TEXT_SUPPORTS,
            knowledge_cutoff="May 2026",
        ),
        _spec(
            "grok-4.6",
            500_000,
            None,
            _TEXT_SUPPORTS,
            knowledge_cutoff="February 1, 2026",
        ),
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

#: Reasoning models that reject presence_penalty / frequency_penalty / stop
#: outright unless the value is a no-op default.
REASONING_MODELS: Final[frozenset[str]] = frozenset(
    model_id for model_id, spec in MODELS.items() if spec.is_reasoning
)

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


def is_reasoning_model(model_id: str) -> bool:
    """Whether xAI treats this model as a reasoning model for request shaping."""
    spec = MODELS.get(model_id)
    if spec is not None:
        return spec.is_reasoning
    return model_id in REASONING_MODELS or "reasoning" in model_id
