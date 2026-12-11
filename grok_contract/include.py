"""xAI Responses ``include`` alias normalization.

xAI names server-side tool output includes differently from the OpenAI
Responses API. A client that carries OpenAI-shaped include values over to xAI
gets a 400 for a field it never meant to send, so the aliases are translated
and unknown values are dropped rather than forwarded.

One alias maps to ``None`` on purpose: xAI returns MCP call output without any
``include`` value, so requesting it is not just unnecessary, it is invalid.
"""

from __future__ import annotations

from typing import Any, Final

#: OpenAI-shaped include value -> xAI include value. ``None`` means the value
#: must be dropped because xAI returns that output unconditionally.
INCLUDE_ALIAS_MAP: Final[dict[str, str | None]] = {
    "web_search_call_output": "web_search_call.action.sources",
    "code_execution_call_output": "code_interpreter_call.outputs",
    "collections_search_call_output": "file_search_call.results",
    "mcp_call_output": None,
}


def normalize_include_values(raw_include: Any) -> list[str]:
    """Translate include values to xAI names, dropping unknown and redundant ones.

    Accepts a single string or a list. Order is preserved and duplicates are
    removed, because a repeated include value is rejected by xAI.
    """
    if isinstance(raw_include, str):
        raw_items: list[Any] = [raw_include]
    elif isinstance(raw_include, list):
        raw_items = list(raw_include)
    else:
        raw_items = []

    normalized: list[str] = []
    for raw_item in raw_items:
        if not isinstance(raw_item, str):
            continue
        name = raw_item.strip()
        if not name:
            continue
        mapped = INCLUDE_ALIAS_MAP.get(name, name)
        if mapped is None:
            continue
        if mapped not in normalized:
            normalized.append(mapped)
    return normalized


def wants_encrypted_reasoning(*candidates: Any) -> bool:
    """Whether any config surface asks for encrypted reasoning content.

    Checked in order so a nested ``reasoning`` block wins over a flat flag,
    which is the order a user expects when both are present.
    """
    for candidate in candidates:
        if candidate is None:
            continue
        return bool(candidate)
    return False
