"""xAI context compaction: the opaque ``compaction`` item.

``POST /v1/responses/compact`` returns one opaque item that stands in for the
conversation so far. The contract is narrow and easy to break in three ways:

* ``encrypted_content`` is opaque. It must be passed through byte-for-byte. Any
  attempt to parse, inspect or "clean" it corrupts the continuation.
* The item is an *input* item on the next request, not a message. It goes in the
  input list as ``{"type": "compaction", "id": ..., "encrypted_content": ...}``.
* New turns must come **after** the compaction item. A turn placed before it is
  outside the compacted history and changes the conversation.

This module validates and passes the item through. It never re-encodes it.
"""

from __future__ import annotations

import copy
from typing import Any, Final

from .errors import GrokContractError

#: Endpoint that produces a compaction item.
COMPACT_ENDPOINT: Final[str] = "/responses/compact"

#: The item type xAI returns and accepts back.
COMPACTION_ITEM_TYPE: Final[str] = "compaction"

#: Required keys on a compaction input item.
REQUIRED_KEYS: Final[tuple[str, ...]] = ("type", "id", "encrypted_content")


def is_compaction_item(item: Any) -> bool:
    """Whether this input item is a compaction item."""
    return isinstance(item, dict) and item.get("type") == COMPACTION_ITEM_TYPE


def validate_compaction_item(item: Any) -> dict[str, Any]:
    """Check a compaction item and return it unchanged.

    The returned object is the same content the caller passed: this function
    exists to reject a malformed item, not to rewrite a valid one.
    """
    if not isinstance(item, dict):
        raise GrokContractError(
            f"compaction item must be a mapping, got {type(item).__name__}"
        )
    if item.get("type") != COMPACTION_ITEM_TYPE:
        raise GrokContractError(
            f"compaction item must have type={COMPACTION_ITEM_TYPE!r}, "
            f"got {item.get('type')!r}"
        )

    item_id = item.get("id")
    if not isinstance(item_id, str) or not item_id.strip():
        raise GrokContractError("compaction item requires a non-empty id")

    encrypted = item.get("encrypted_content")
    if not isinstance(encrypted, str) or not encrypted.strip():
        raise GrokContractError(
            "compaction item requires a non-empty encrypted_content. "
            "It is opaque: pass it back exactly as received."
        )

    return item


def passthrough_compaction_item(item: Any) -> dict[str, Any]:
    """Return a compaction item ready to place in a request's input list.

    Only the three contract keys are carried. ``encrypted_content`` is copied
    as-is and never decoded.
    """
    validated = validate_compaction_item(item)
    return {
        "type": COMPACTION_ITEM_TYPE,
        "id": validated["id"],
        "encrypted_content": validated["encrypted_content"],
    }


def build_compacted_input(
    compaction_item: Any,
    new_items: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Assemble an input list with the compaction item first.

    ``new_items`` are the turns that happened after compaction. They are placed
    after the item because anything before it falls outside the compacted
    history.
    """
    head = passthrough_compaction_item(compaction_item)
    tail = [copy.deepcopy(item) for item in (new_items or [])]
    return [head, *tail]


def find_compaction_items(input_items: Any) -> list[dict[str, Any]]:
    """Every compaction item in an input list, in order."""
    if not isinstance(input_items, (list, tuple)):
        return []
    return [item for item in input_items if is_compaction_item(item)]


def compaction_position(input_items: Any) -> int | None:
    """Index of the last compaction item, or None when there is none."""
    if not isinstance(input_items, (list, tuple)):
        return None
    position: int | None = None
    for index, item in enumerate(input_items):
        if is_compaction_item(item):
            position = index
    return position


def items_before_compaction(input_items: Any) -> list[dict[str, Any]]:
    """Items that precede the last compaction item.

    These are outside the compacted history. They are reported rather than
    removed, because dropping a caller's turns silently is worse than telling
    them the turns will not be seen.
    """
    position = compaction_position(input_items)
    if position is None or not isinstance(input_items, (list, tuple)):
        return []
    return list(input_items[:position])
