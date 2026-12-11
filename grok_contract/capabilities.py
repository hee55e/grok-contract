"""Per-model capability matrix: what each Grok model actually accepts.

Grok models look interchangeable and are not. The same ``reasoning.effort``
field means different things across the family, the accepted value sets differ,
and one model has no effort dial at all. Sending a value from the wrong row is a
400, so the matrix is data, resolved per model, not a global constant.

Two facts are easy to miss and are encoded explicitly:

* ``grok-4.20-multi-agent`` does not use ``effort`` as thinking depth. It
  selects how many agents collaborate: ``low``/``medium`` run 4, ``high``/
  ``xhigh`` run 16. Treating it as a reasoning dial silently changes cost and
  latency by a factor of four.
* ``none`` is not a universal value. Only ``grok-4.3`` accepts it. On
  ``grok-4.7``/``4.6``/``4.5`` reasoning cannot be disabled, so a configured
  ``none`` is clamped to ``low`` — the nearest supported intent.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from .errors import GrokContractError

#: Accepted ``reasoning.effort`` values per model family.
EFFORT_VALUES_47: Final[frozenset[str]] = frozenset({"low", "medium", "high", "xhigh"})
EFFORT_VALUES_46: Final[frozenset[str]] = EFFORT_VALUES_47
EFFORT_VALUES_45: Final[frozenset[str]] = frozenset({"low", "medium", "high"})
EFFORT_VALUES_43: Final[frozenset[str]] = frozenset({"none", "low", "medium", "high"})
EFFORT_VALUES_MULTI_AGENT: Final[frozenset[str]] = frozenset(
    {"low", "medium", "high", "xhigh"}
)

#: Models on which ``reasoning.effort`` is not implemented at all.
EFFORT_UNSUPPORTED_MODELS: Final[frozenset[str]] = frozenset(
    {
        "grok-4.20-0309-reasoning",
        "grok-4.20-0309-non-reasoning",
        "grok-build-0.1",
    }
)

#: Agent count selected by ``effort`` on the multi-agent model.
MULTI_AGENT_COUNT: Final[dict[str, int]] = {
    "low": 4,
    "medium": 4,
    "high": 16,
    "xhigh": 16,
}


@dataclass(frozen=True)
class EffortSpec:
    """How ``reasoning.effort`` behaves on one model.

    ``default_effort`` is what the provider sends when the caller sets nothing.
    ``None`` means the field is omitted rather than defaulted, which is a real
    distinction: an omitted effort is not the same as a sent one.
    """

    model: str
    values: frozenset[str]
    default_effort: str | None
    none_clamps_to: str | None = None
    controls_agent_count: bool = False
    ui_default_effort: str | None = None

    @property
    def supports_effort(self) -> bool:
        return bool(self.values)

    def agent_count_for(self, effort: str) -> int | None:
        """Agents used at this effort, or None when effort is not agent count."""
        if not self.controls_agent_count:
            return None
        return MULTI_AGENT_COUNT.get(effort)


_EFFORT_SPECS: Final[dict[str, EffortSpec]] = {
    "grok-4.7": EffortSpec(
        model="grok-4.7",
        values=EFFORT_VALUES_47,
        default_effort="high",
        none_clamps_to="low",
    ),
    "grok-4.6": EffortSpec(
        model="grok-4.6",
        values=EFFORT_VALUES_46,
        default_effort="high",
        none_clamps_to="low",
    ),
    "grok-4.5": EffortSpec(
        model="grok-4.5",
        values=EFFORT_VALUES_45,
        default_effort="high",
        none_clamps_to="low",
    ),
    "grok-4.3": EffortSpec(
        model="grok-4.3",
        values=EFFORT_VALUES_43,
        default_effort="low",
    ),
    # Effort is omitted when unset on the multi-agent model: the provider sends
    # no effort rather than inventing a default agent count. A reference UI may
    # preselect `medium`, which is a default of that surface, not of the API.
    "grok-4.20-multi-agent-0309": EffortSpec(
        model="grok-4.20-multi-agent-0309",
        values=EFFORT_VALUES_MULTI_AGENT,
        default_effort=None,
        controls_agent_count=True,
        ui_default_effort="medium",
    ),
}

#: Aliases that resolve to a canonical model. Kept here so effort lookup works
#: for a caller who used the alias rather than the dated slug.
MODEL_ALIASES: Final[dict[str, str]] = {
    "grok-4.5-latest": "grok-4.5",
    "grok-4.3-latest": "grok-4.3",
    "grok-latest": "grok-4.3",
    "grok-4.20": "grok-4.20-0309-reasoning",
    "grok-4.20-reasoning": "grok-4.20-0309-reasoning",
    "grok-4.20-reasoning-latest": "grok-4.20-0309-reasoning",
    "grok-4.20-non-reasoning": "grok-4.20-0309-non-reasoning",
    "grok-4.20-non-reasoning-latest": "grok-4.20-0309-non-reasoning",
    "grok-4.20-multi-agent": "grok-4.20-multi-agent-0309",
    "grok-code-fast": "grok-build-0.1",
}


def canonical_model(model_id: str) -> str:
    """Resolve an alias to its canonical slug; unknown ids pass through."""
    return MODEL_ALIASES.get(model_id, model_id)


def effort_spec(model_id: str) -> EffortSpec | None:
    """The effort contract for a model, or None when effort is unsupported."""
    return _EFFORT_SPECS.get(canonical_model(model_id))


def supports_reasoning_effort(model_id: str) -> bool:
    """Whether this model implements ``reasoning.effort`` at all."""
    spec = effort_spec(model_id)
    return spec is not None and spec.supports_effort


def effort_values_for(model_id: str) -> frozenset[str]:
    """Accepted effort values, empty when the model has no effort dial."""
    spec = effort_spec(model_id)
    return spec.values if spec is not None else frozenset()


def resolve_effort(model_id: str, requested: str | None) -> str | None:
    """The effort value actually sent for this model.

    Returns ``None`` when no effort should be sent. Applies the documented
    fallbacks: ``none`` clamps to the model's nearest supported value, and an
    unrecognized value falls back to the model default rather than being
    forwarded to a 400.
    """
    spec = effort_spec(model_id)
    if spec is None or not spec.supports_effort:
        return None

    normalized = str(requested or "").strip().lower()
    if not normalized:
        return spec.default_effort
    if normalized in spec.values:
        return normalized
    if normalized == "none" and spec.none_clamps_to is not None:
        return spec.none_clamps_to
    return spec.default_effort


def resolve_effort_strict(model_id: str, requested: str | None) -> str | None:
    """Like ``resolve_effort`` but raises instead of falling back.

    Use this when a caller would rather be told their value was ignored than
    discover later that a different effort ran.
    """
    spec = effort_spec(model_id)
    if spec is None or not spec.supports_effort:
        if requested:
            raise GrokContractError(
                f"xAI {model_id} does not implement reasoning.effort. "
                "Omit it; the model still reasons."
            )
        return None

    normalized = str(requested or "").strip().lower()
    if not normalized:
        return spec.default_effort
    if normalized in spec.values:
        return normalized
    if normalized == "none" and spec.none_clamps_to is not None:
        return spec.none_clamps_to
    raise GrokContractError(
        f"xAI {model_id} does not accept reasoning.effort={requested!r}. "
        f"Allowed: {', '.join(sorted(spec.values))}"
    )


def agent_count_for_effort(model_id: str, effort: str) -> int | None:
    """Parallel agents at this effort, for the multi-agent model only.

    Returns None for every other model, because effort there is thinking depth
    and has no agent count.
    """
    spec = effort_spec(model_id)
    if spec is None:
        return None
    return spec.agent_count_for(str(effort or "").strip().lower())
