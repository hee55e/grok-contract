"""xAI image endpoint parameter contract.

Grok does not serve image generation through the Responses API. It has its own
JSON endpoints with their own parameter vocabulary, and the two image model
generations accept different values. Sending an image-2 aspect ratio to an
image-1 model is a 400, so the valid set is resolved per model rather than
being one global constant.
"""

from __future__ import annotations

from typing import Any, Final

from .reasoning import GrokContractError

GENERATION_ENDPOINT: Final[str] = "/images/generations"
EDIT_ENDPOINT: Final[str] = "/images/edits"

RESPONSE_FORMATS: Final[frozenset[str]] = frozenset({"url", "b64_json"})
RESOLUTIONS: Final[frozenset[str]] = frozenset({"1k", "2k"})
QUALITIES: Final[frozenset[str]] = frozenset({"low", "medium", "auto"})

BASE_ASPECT_RATIOS: Final[frozenset[str]] = frozenset(
    {
        "1:1",
        "16:9",
        "9:16",
        "4:3",
        "3:4",
        "3:2",
        "2:3",
        "2:1",
        "1:2",
        "19.5:9",
        "9:19.5",
        "20:9",
        "9:20",
        "auto",
    }
)

#: grok-imagine-image-2.0 adds two wide ratios the earlier model rejects.
IMAGE_2_ASPECT_RATIOS: Final[frozenset[str]] = BASE_ASPECT_RATIOS | {"21:9", "5:2"}

MAX_EDIT_IMAGES: Final[int] = 3
IMAGE_2_MAX_EDIT_IMAGES: Final[int] = 5
MAX_BATCH_SIZE: Final[int] = 10

#: The model that defines the extended parameter set.
IMAGE_2_MODEL: Final[str] = "grok-imagine-image-2.0"


def aspect_ratios_for(model_id: str) -> frozenset[str]:
    """Valid aspect ratios for a specific image model."""
    if model_id == IMAGE_2_MODEL:
        return IMAGE_2_ASPECT_RATIOS
    return BASE_ASPECT_RATIOS


def max_edit_images_for(model_id: str) -> int:
    """How many reference images this image model accepts for an edit."""
    if model_id == IMAGE_2_MODEL:
        return IMAGE_2_MAX_EDIT_IMAGES
    return MAX_EDIT_IMAGES


def normalize_batch_size(raw: Any) -> int:
    """Clamp a requested batch size into the range xAI accepts.

    A request for more than the maximum is reduced rather than rejected: the
    caller wants as many images as possible, and the cap is a provider limit,
    not a caller mistake.
    """
    if raw is None:
        return 1
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise GrokContractError(f"batch size must be an integer, got {type(raw).__name__}")
    if raw < 1:
        raise GrokContractError(f"batch size must be at least 1, got {raw}")
    return min(raw, MAX_BATCH_SIZE)


def build_image_payload(
    model_id: str,
    prompt: str,
    *,
    n: Any = None,
    aspect_ratio: str | None = None,
    resolution: str | None = None,
    quality: str | None = None,
    response_format: str | None = None,
    reference_images: list[str] | None = None,
) -> dict[str, Any]:
    """Build a validated image request body for xAI.

    Every optional value is checked against the set this model actually
    accepts, so a bad value fails here with a readable message instead of
    coming back as an opaque 400.
    """
    if not isinstance(prompt, str) or not prompt.strip():
        raise GrokContractError("image prompt must be a non-empty string")

    payload: dict[str, Any] = {"model": model_id, "prompt": prompt}
    payload["n"] = normalize_batch_size(n)

    if aspect_ratio is not None:
        allowed = aspect_ratios_for(model_id)
        if aspect_ratio not in allowed:
            raise GrokContractError(
                f"{model_id} does not accept aspect_ratio={aspect_ratio!r}. "
                f"Allowed: {', '.join(sorted(allowed))}"
            )
        payload["aspect_ratio"] = aspect_ratio

    if resolution is not None:
        if resolution not in RESOLUTIONS:
            raise GrokContractError(
                f"resolution must be one of {', '.join(sorted(RESOLUTIONS))}, got {resolution!r}"
            )
        payload["resolution"] = resolution

    if quality is not None:
        if quality not in QUALITIES:
            raise GrokContractError(
                f"quality must be one of {', '.join(sorted(QUALITIES))}, got {quality!r}"
            )
        payload["quality"] = quality

    if response_format is not None:
        if response_format not in RESPONSE_FORMATS:
            raise GrokContractError(
                "response_format must be one of "
                f"{', '.join(sorted(RESPONSE_FORMATS))}, got {response_format!r}"
            )
        payload["response_format"] = response_format

    if reference_images:
        limit = max_edit_images_for(model_id)
        if len(reference_images) > limit:
            raise GrokContractError(
                f"{model_id} accepts at most {limit} reference images, got {len(reference_images)}"
            )
        payload["image"] = list(reference_images)

    return payload
