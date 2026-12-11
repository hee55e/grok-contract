"""xAI image endpoint parameter contract.

Grok does not serve image generation through the Responses API. It has its own
JSON endpoints with their own parameter vocabulary, and the two image model
generations accept different values. Sending an image-2 aspect ratio to an
image-1 model is a 400, so the valid set is resolved per model rather than
being one global constant.

Three further asymmetries are encoded here because each one is a silent
behaviour change rather than an error:

* ``quality`` exists only on Image 2. The older models have no such parameter,
  so it is refused instead of being forwarded to be ignored.
* A single-image edit ignores ``aspect_ratio``: xAI derives the ratio from the
  input image. Sending one is not an error, it is simply not honoured, so the
  payload builder does not send it and the caller is told.
* ``storage_options`` persists the result to the Files API. ``filename`` is
  required, and the expiry window is bounded to one hour through thirty days.
"""

from __future__ import annotations

from typing import Any, Final

from .errors import GrokContractError

GENERATION_ENDPOINT: Final[str] = "/images/generations"
EDIT_ENDPOINT: Final[str] = "/images/edits"

RESPONSE_FORMATS: Final[frozenset[str]] = frozenset({"url", "b64_json"})
RESOLUTIONS: Final[frozenset[str]] = frozenset({"1k", "2k"})
QUALITIES: Final[frozenset[str]] = frozenset({"low", "medium", "auto"})

#: xAI's own default when ``quality`` is omitted. Recorded so a caller can tell
#: "the vendor default" apart from "a value I chose".
VENDOR_DEFAULT_QUALITY: Final[str] = "auto"

#: Default response format when the caller sets none.
DEFAULT_RESPONSE_FORMAT: Final[str] = "b64_json"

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

#: Every image model, all of which use the JSON image endpoints.
IMAGE_MODELS: Final[frozenset[str]] = frozenset(
    {IMAGE_2_MODEL, "grok-imagine-image", "grok-imagine-image-quality"}
)

#: Bounds for ``storage_options.expires_after``: one hour to thirty days.
STORAGE_EXPIRES_MIN_SECONDS: Final[int] = 3600
STORAGE_EXPIRES_MAX_SECONDS: Final[int] = 2_592_000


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


def supports_quality(model_id: str) -> bool:
    """Whether this image model implements the ``quality`` parameter.

    Only Image 2 does. The older models have no quality dial, so a value set
    for them is a configuration mistake worth reporting.
    """
    return model_id == IMAGE_2_MODEL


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


def normalize_storage_expires_after(raw: Any, *, field_label: str = "expires_after") -> int | None:
    """Validate a Files expiry window in seconds.

    Returns None for an absent value and raises for a present but invalid one.
    A wrong expiry is not a formatting problem: too short deletes a file the
    caller expects to keep, so it fails instead of being clamped.
    """
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise GrokContractError(
            f"{field_label} must be an integer number of seconds, got {type(raw).__name__}"
        )
    if not (STORAGE_EXPIRES_MIN_SECONDS <= raw <= STORAGE_EXPIRES_MAX_SECONDS):
        raise GrokContractError(
            f"{field_label} must be between {STORAGE_EXPIRES_MIN_SECONDS} and "
            f"{STORAGE_EXPIRES_MAX_SECONDS} seconds, got {raw}"
        )
    return raw


def build_storage_options(
    *,
    filename: Any = None,
    expires_after: Any = None,
    public_url: Any = None,
) -> dict[str, Any] | None:
    """Build a validated ``storage_options`` block, or None when unusable.

    ``filename`` is required: without it xAI cannot store the result, so the
    whole block is dropped rather than sent invalid. ``public_url`` accepts a
    bool or an object carrying its own expiry, because the public link can
    outlive the file itself.
    """
    if not isinstance(filename, str) or not filename.strip():
        return None

    options: dict[str, Any] = {"filename": filename.strip()}

    expiry = normalize_storage_expires_after(
        expires_after, field_label="storage_options.expires_after"
    )
    if expiry is not None:
        options["expires_after"] = expiry

    if isinstance(public_url, bool):
        options["public_url"] = public_url
    elif isinstance(public_url, dict):
        public_expiry = normalize_storage_expires_after(
            public_url.get("expires_after"),
            field_label="storage_options.public_url.expires_after",
        )
        options["public_url"] = (
            {"expires_after": public_expiry} if public_expiry is not None else True
        )
    elif public_url is not None:
        raise GrokContractError(
            "storage_options.public_url must be a bool or an object with "
            f"expires_after, got {type(public_url).__name__}"
        )

    return options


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
    file_ids: list[str] | None = None,
    storage_options: dict[str, Any] | None = None,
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

    # A single-image edit derives its ratio from the input, so an explicit
    # aspect_ratio is dropped rather than sent to be ignored.
    references = list(reference_images or []) + list(file_ids or [])
    single_edit = len(references) == 1

    if aspect_ratio is not None:
        allowed = aspect_ratios_for(model_id)
        if aspect_ratio not in allowed:
            raise GrokContractError(
                f"{model_id} does not accept aspect_ratio={aspect_ratio!r}. "
                f"Allowed: {', '.join(sorted(allowed))}"
            )
        if not single_edit:
            payload["aspect_ratio"] = aspect_ratio

    if resolution is not None:
        if resolution not in RESOLUTIONS:
            raise GrokContractError(
                f"resolution must be one of {', '.join(sorted(RESOLUTIONS))}, got {resolution!r}"
            )
        payload["resolution"] = resolution

    if quality is not None:
        if not supports_quality(model_id):
            raise GrokContractError(
                f"{model_id} does not implement the quality parameter; only "
                f"{IMAGE_2_MODEL} does. Omit it to use the vendor default "
                f"({VENDOR_DEFAULT_QUALITY})."
            )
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

    if storage_options is not None:
        built = build_storage_options(
            filename=storage_options.get("filename"),
            expires_after=storage_options.get("expires_after"),
            public_url=storage_options.get("public_url"),
        )
        if built is not None:
            payload["storage_options"] = built

    if references:
        limit = max_edit_images_for(model_id)
        if len(references) > limit:
            raise GrokContractError(
                f"{model_id} accepts at most {limit} reference images, got {len(references)}"
            )
        payload["image"] = references

    return payload


def endpoint_for(payload: dict[str, Any]) -> str:
    """Which image endpoint a built payload belongs to.

    An edit request carries reference images; a generation request does not.
    """
    return EDIT_ENDPOINT if payload.get("image") else GENERATION_ENDPOINT
