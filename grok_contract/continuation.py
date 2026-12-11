"""Conversation continuation: ``previous_response_id`` and its failure modes.

xAI keeps server-side response state so a caller can send only the new turn and
reference the prior response by id. That optimization is safe only while the
referenced response still exists, and it fails in a specific, recoverable way:

* ``previous_response_not_found`` (HTTP 400) means the referenced response is
  gone or was never stored. The recovery is one retry with the **full history**
  and **no** ``previous_response_id``. Retrying with the same id just fails the
  same way.

There is a second, subtler limit. xAI also serves Responses over a WebSocket at
``wss://api.x.ai/v1/responses`` with a connection-local response cache. That
cache is what makes stateless continuation safe across ``store=false``. An HTTP
wrapper does not own a socket, so it has no such cache: with ``store=false``
there is nothing to continue from, and the id optimization must be suppressed
rather than attempted and recovered from. This module encodes that judgment.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Final

#: Error code xAI returns when the referenced response cannot be found.
STALE_RESPONSE_ERROR: Final[str] = "previous_response_not_found"

#: HTTP status that carries the stale-response error.
STALE_RESPONSE_STATUS: Final[int] = 400

#: WebSocket endpoint that owns a connection-local cache.
WEBSOCKET_ENDPOINT: Final[str] = "wss://api.x.ai/v1/responses"

#: The HTTP surface this package speaks.
HTTP_RESPONSES_PATH: Final[str] = "/responses"


def is_stale_response_error(error: Any, status: int | None = None) -> bool:
    """Whether an error is the recoverable stale-continuation failure.

    Matches on the documented code and on the message text, because the code is
    not always surfaced separately by every transport.
    """
    if status is not None and status != STALE_RESPONSE_STATUS:
        return False

    parts: list[str] = []
    if isinstance(error, str):
        parts.append(error)
    elif isinstance(error, BaseException):
        parts.append(str(error))
        body = getattr(error, "body", None)
        if isinstance(body, str):
            parts.append(body)
        code = getattr(error, "code", None)
        if isinstance(code, str):
            parts.append(code)
    elif isinstance(error, dict):
        for key in ("code", "message", "error", "type"):
            value = error.get(key)
            if isinstance(value, str):
                parts.append(value)
            elif isinstance(value, dict):
                for nested in value.values():
                    if isinstance(nested, str):
                        parts.append(nested)
    else:
        parts.append(str(error))

    haystack = " ".join(parts).lower()
    if STALE_RESPONSE_ERROR in haystack:
        return True
    return "previous response" in haystack and "not found" in haystack


def recovery_payload(payload: dict[str, Any], full_history: list[dict[str, Any]]) -> dict[str, Any]:
    """Build the one retry that recovers from a stale continuation.

    The retry carries the complete history and no ``previous_response_id``,
    which is the only form that succeeds after the referenced response is gone.
    """
    recovered = {key: value for key, value in payload.items() if key != "previous_response_id"}
    recovered["input"] = list(full_history)
    return recovered


@dataclass(frozen=True)
class ContinuationPolicy:
    """Whether ``previous_response_id`` may be used for this request.

    ``allowed`` is the decision; ``reason`` explains it so a caller can log why
    an optimization was skipped instead of guessing.
    """

    allowed: bool
    reason: str


def continuation_policy(
    *,
    store: bool | None,
    has_previous_response_id: bool,
    owns_websocket: bool = False,
    has_image_input: bool = False,
    enabled: bool = True,
) -> ContinuationPolicy:
    """Decide whether to send ``previous_response_id``.

    ``store=false`` suppresses the optimization on an HTTP client because the
    cache that makes stateless continuation safe is WebSocket-only and this
    package owns no socket. A WebSocket owner can continue from its own cache,
    so the flag is honoured there.
    """
    if not enabled:
        return ContinuationPolicy(False, "continuation disabled by configuration")
    if not has_previous_response_id:
        return ContinuationPolicy(False, "no previous response id supplied")
    if has_image_input:
        return ContinuationPolicy(
            False, "image input must not rely on server-side history"
        )
    if store is False and not owns_websocket:
        return ContinuationPolicy(
            False,
            "store=false without a WebSocket connection cache: there is no "
            "server-side state to continue from",
        )
    return ContinuationPolicy(True, "server-side continuation is safe")
