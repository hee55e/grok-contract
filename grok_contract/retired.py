"""Retired xAI model slugs and where they now point.

xAI does not hard-shut down a model slug. It keeps accepting the old name and
silently redirects it to a current model. Two consequences matter to a caller
and neither is visible from the request:

* the old slug no longer means what it meant, so a pinned model is no longer
  pinned;
* **billing follows the redirect target, not the slug that was sent.** A caller
  who believes they are on a cheap legacy model is charged the target's rate.

The redirect is therefore recorded as data rather than left to documentation.
Where xAI also states the effort the redirect lands on, that is recorded too,
because a redirect that changes the effort changes the cost and the latency of
the same request.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

#: Date xAI began redirecting the legacy text slugs (12:00 PT).
LEGACY_TEXT_REDIRECT_DATE: Final[str] = "2026-05-15"

#: Date the retired image slug began redirecting to Image 2.
LEGACY_IMAGE_REDIRECT_DATE: Final[str] = "2026-11-02"


@dataclass(frozen=True)
class RedirectSpec:
    """Where a retired slug now resolves, and what that costs.

    ``target_effort`` is ``None`` when xAI does not state an effort for the
    redirect. It is never guessed: an unknown effort is left unknown so a
    caller cannot mistake a guess for a contract.
    """

    slug: str
    target_model: str
    target_effort: str | None = None
    target_quality: str | None = None
    redirect_date: str = LEGACY_TEXT_REDIRECT_DATE

    @property
    def bills_as(self) -> str:
        """The model whose pricing this slug is charged at."""
        return self.target_model


#: Retired slug -> redirect target.
#:
#: Reasoning slugs land on ``grok-4.3`` at ``low``; non-reasoning slugs land on
#: ``grok-4.3`` at ``none``. The coding slug and the image slug redirect to
#: different families entirely.
REDIRECTS: Final[dict[str, RedirectSpec]] = {
    spec.slug: spec
    for spec in (
        RedirectSpec("grok-4-1-fast-reasoning", "grok-4.3", target_effort="low"),
        RedirectSpec("grok-4-1-fast-non-reasoning", "grok-4.3", target_effort="none"),
        RedirectSpec("grok-4-fast-reasoning", "grok-4.3", target_effort="low"),
        RedirectSpec("grok-4-fast-non-reasoning", "grok-4.3", target_effort="none"),
        RedirectSpec("grok-4-0709", "grok-4.3"),
        RedirectSpec("grok-code-fast-1", "grok-build-0.1"),
        RedirectSpec("grok-3", "grok-4.3"),
        RedirectSpec(
            "grok-imagine-image-pro",
            "grok-imagine-image-quality",
            redirect_date=LEGACY_IMAGE_REDIRECT_DATE,
        ),
    )
}

#: Slug -> target model, for callers that only need the name.
RETIRED_SLUGS: Final[dict[str, str]] = {
    slug: spec.target_model for slug, spec in REDIRECTS.items()
}

#: Redirects for slugs that are still current but resolve elsewhere.
#:
#: ``grok-imagine-image-quality`` is not retired: it keeps resolving. It does
#: redirect to Image 2 at quality ``low``, so a caller who pins it is billed as
#: Image 2 and gets ``low`` quality rather than the older model's output.
MODEL_REDIRECTS: Final[dict[str, RedirectSpec]] = {
    "grok-imagine-image-quality": RedirectSpec(
        "grok-imagine-image-quality",
        "grok-imagine-image-2.0",
        target_quality="low",
        redirect_date=LEGACY_IMAGE_REDIRECT_DATE,
    ),
}

#: Every redirect hop, retired slugs and still-current slugs alike. Used to
#: follow a chain to its end.
_ALL_REDIRECTS: Final[dict[str, RedirectSpec]] = {**REDIRECTS, **MODEL_REDIRECTS}


def is_retired(model_id: str) -> bool:
    """Whether this slug is retired and silently redirected by xAI."""
    return model_id in REDIRECTS


def redirect_for(model_id: str) -> RedirectSpec | None:
    """The redirect record for a retired slug, or None for an active one."""
    return REDIRECTS.get(model_id)


def resolve_redirect(model_id: str) -> RedirectSpec | None:
    """Follow a redirect chain to its final target.

    Chains are followed rather than assumed to be one hop: the retired image
    slug redirects to ``grok-imagine-image-quality``, which itself redirects to
    Image 2. A caller asking what a slug really is needs the end of that chain.
    """
    spec = _ALL_REDIRECTS.get(model_id)
    if spec is None:
        return None
    seen = {model_id}
    while spec.target_model in _ALL_REDIRECTS:
        if spec.target_model in seen:
            break
        seen.add(spec.target_model)
        spec = _ALL_REDIRECTS[spec.target_model]
    return spec


def billing_model_for(model_id: str) -> str:
    """The model a retired slug is actually billed as.

    An active slug bills as itself.
    """
    resolved = resolve_redirect(model_id)
    return resolved.target_model if resolved is not None else model_id
