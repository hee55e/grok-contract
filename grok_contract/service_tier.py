"""xAI Priority Processing: what ``service_tier`` does and what it costs.

Two facts drive this module, and both are about billing rather than transport:

* ``default`` is identical to omitting the field. Sending it is noise, so this
  module never sends it. The request body carries ``service_tier`` only when the
  caller actually asked for ``priority``.
* **The premium is billed on the tier the response echoes, not the tier the
  request asked for.** A request can ask for ``priority`` and be served at the
  standard tier; charging is decided by the response. A caller who logs their
  own request setting will mis-attribute cost, so the served value is what this
  module exposes.
"""

from __future__ import annotations

from typing import Any, Final

from .errors import GrokContractError

#: Values xAI documents for ``service_tier``.
SERVICE_TIERS: Final[frozenset[str]] = frozenset({"default", "priority"})

#: The only tier ever written into a request body.
TRANSMITTED_TIER: Final[str] = "priority"


def normalize_service_tier(raw: Any) -> str | None:
    """Normalize a configured tier into the value to send, or None to omit.

    ``default`` becomes ``None`` because omitting the field is the same request
    and one fewer thing to be wrong about. An unrecognized value raises rather
    than being dropped: a typo in a billing-relevant field should not be silent.
    """
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise GrokContractError(
            f"service_tier must be a string, got {type(raw).__name__}"
        )
    normalized = raw.strip().lower()
    if not normalized:
        return None
    if normalized == "default":
        return None
    if normalized == "priority":
        return TRANSMITTED_TIER
    raise GrokContractError(
        f"service_tier must be one of {', '.join(sorted(SERVICE_TIERS))}, got {raw!r}"
    )


def apply_service_tier(payload: dict[str, Any], raw: Any) -> dict[str, Any]:
    """Set ``service_tier`` on a request body only when it is ``priority``."""
    tier = normalize_service_tier(raw)
    if tier is not None:
        payload["service_tier"] = tier
    return payload


def served_tier(response: Any) -> str | None:
    """The tier xAI reports as served, read from the response.

    This is the value billing follows. It is read from the response object or
    mapping, so it works with either a parsed SDK object or a plain dict.
    """
    if response is None:
        return None
    if isinstance(response, dict):
        value = response.get("service_tier")
    else:
        value = getattr(response, "service_tier", None)
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip().lower()


def is_priority_billed(response: Any) -> bool:
    """Whether the response confirms the priority tier, which is when it bills.

    A request that asked for priority but was served ``default`` is not billed
    the premium, so this reads the response and never the request.
    """
    return served_tier(response) == TRANSMITTED_TIER
