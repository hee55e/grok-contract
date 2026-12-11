"""xAI native server-side tools and their parameter contracts.

Grok runs five tools server-side, so the caller sends configuration rather than
an implementation. Each has a wire shape with limits that are not obvious from
the name, and three of them have a trap:

* ``code_execution`` is the tool's name but ``code_interpreter`` is the wire
  type. Sending the internal name is a 400.
* ``collections_search`` and ``file_search`` are the same tool. xAI's own shape
  uses ``collections``; the OpenAI-compatible alias uses ``vector_store_ids``.
  Accepting one and forwarding the other is the difference between working and
  a 400.
* ``mcp`` only supports remote servers reached by ``server_url``.
  ``connector_id`` and ``require_approval`` are OpenAI-shaped fields xAI does
  not implement, so they are dropped rather than forwarded.

Domain and handle filters are also mutually exclusive within a tool: setting
both an allow list and a deny list is rejected, so it fails here instead.
"""

from __future__ import annotations

from typing import Any, Final

from .errors import GrokContractError

#: Tools xAI executes server-side on the Responses API.
NATIVE_TOOLS: Final[frozenset[str]] = frozenset(
    {"web_search", "x_search", "code_execution", "collections_search", "mcp"}
)

#: ``file_search`` is the OpenAI-compatible alias of ``collections_search``.
FILE_SEARCH_ALIAS: Final[str] = "file_search"

#: Tool name -> wire ``type`` value. Only code execution differs.
WIRE_TYPES: Final[dict[str, str]] = {
    "web_search": "web_search",
    "x_search": "x_search",
    "code_execution": "code_interpreter",
    "collections_search": "collections_search",
    "file_search": "file_search",
    "mcp": "mcp",
}

#: Maximum entries accepted in a domain or handle filter list.
MAX_WEB_SEARCH_DOMAINS: Final[int] = 5
MAX_X_SEARCH_HANDLES: Final[int] = 10


def wire_type_for(tool_name: str) -> str:
    """The ``type`` value to send for a tool name."""
    wire = WIRE_TYPES.get(tool_name)
    if wire is None:
        raise GrokContractError(
            f"unknown xAI native tool {tool_name!r}. "
            f"Known: {', '.join(sorted(WIRE_TYPES))}"
        )
    return wire


def _normalize_filter_list(raw: Any, *, limit: int | None, label: str) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items: list[Any] = [raw]
    elif isinstance(raw, (list, tuple)):
        items = list(raw)
    else:
        raise GrokContractError(f"{label} must be a string or list of strings")

    normalized: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, str):
            continue
        value = item.strip()
        if not value:
            continue
        key = value.lower()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(value)

    if limit is not None and len(normalized) > limit:
        raise GrokContractError(
            f"xAI {label} accepts at most {limit} entries, got {len(normalized)}"
        )
    return normalized


def _reject_both(allowed: list[str], excluded: list[str], *, label: str) -> None:
    if allowed and excluded:
        raise GrokContractError(
            f"xAI {label} cannot set allowed and excluded lists together; "
            "choose one."
        )


def build_web_search_tool(
    *,
    allowed_domains: Any = None,
    excluded_domains: Any = None,
    enable_image_understanding: bool | None = None,
) -> dict[str, Any]:
    """Build a ``web_search`` tool body.

    ``allowed_domains`` and ``excluded_domains`` are mutually exclusive and each
    is capped at five entries.
    """
    allowed = _normalize_filter_list(
        allowed_domains, limit=MAX_WEB_SEARCH_DOMAINS, label="web_search.allowed_domains"
    )
    excluded = _normalize_filter_list(
        excluded_domains, limit=MAX_WEB_SEARCH_DOMAINS, label="web_search.excluded_domains"
    )
    _reject_both(allowed, excluded, label="web_search")

    tool: dict[str, Any] = {"type": WIRE_TYPES["web_search"]}
    filters: dict[str, Any] = {}
    if allowed:
        filters["allowed_domains"] = allowed
    if excluded:
        filters["excluded_domains"] = excluded
    if filters:
        tool["filters"] = filters
    if enable_image_understanding is True:
        tool["enable_image_understanding"] = True
    return tool


def build_x_search_tool(
    *,
    allowed_x_handles: Any = None,
    excluded_x_handles: Any = None,
    from_date: str | None = None,
    to_date: str | None = None,
    enable_image_understanding: bool | None = None,
    enable_video_understanding: bool | None = None,
) -> dict[str, Any]:
    """Build an ``x_search`` tool body.

    Handles are normalized without the leading ``@`` because xAI expects the
    bare handle. Handle lists are mutually exclusive and capped at ten. Dates
    are ``YYYY-MM-DD``.
    """
    allowed = _normalize_filter_list(
        allowed_x_handles, limit=MAX_X_SEARCH_HANDLES, label="x_search.allowed_x_handles"
    )
    excluded = _normalize_filter_list(
        excluded_x_handles, limit=MAX_X_SEARCH_HANDLES, label="x_search.excluded_x_handles"
    )
    _reject_both(allowed, excluded, label="x_search")

    tool: dict[str, Any] = {"type": WIRE_TYPES["x_search"]}
    if allowed:
        tool["allowed_x_handles"] = [handle.lstrip("@") for handle in allowed]
    if excluded:
        tool["excluded_x_handles"] = [handle.lstrip("@") for handle in excluded]
    if from_date:
        tool["from_date"] = normalize_search_date(from_date)
    if to_date:
        tool["to_date"] = normalize_search_date(to_date)
    if enable_image_understanding is True:
        tool["enable_image_understanding"] = True
    if enable_video_understanding is True:
        tool["enable_video_understanding"] = True
    return tool


def normalize_search_date(raw: str) -> str:
    """Normalize a search date to ``YYYY-MM-DD``.

    Accepts a bare date or a full ISO timestamp, because a caller passing a
    datetime should not have to truncate it themselves.
    """
    from datetime import date, datetime

    if not isinstance(raw, str) or not raw.strip():
        raise GrokContractError("x_search date must be a non-empty string")
    candidate = raw.strip()
    try:
        return date.fromisoformat(candidate).isoformat()
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(candidate.replace("Z", "+00:00")).date().isoformat()
    except ValueError as exc:
        raise GrokContractError(
            f"x_search date must be YYYY-MM-DD or ISO8601, got {raw!r}"
        ) from exc


def build_code_execution_tool() -> dict[str, Any]:
    """Build a code execution tool body using the ``code_interpreter`` wire type."""
    return {"type": WIRE_TYPES["code_execution"]}


def build_collections_search_tool(
    collections: Any = None,
    *,
    vector_store_ids: Any = None,
    max_num_results: int | None = None,
) -> dict[str, Any]:
    """Build a ``collections_search`` tool body.

    Accepts either xAI's canonical ``collections`` ids or the
    OpenAI-compatible ``vector_store_ids`` alias, so a portable config works
    without being rewritten.
    """
    ids = collections if collections is not None else vector_store_ids
    normalized = _normalize_filter_list(
        ids, limit=None, label="collections_search.collections"
    )
    if not normalized:
        raise GrokContractError(
            "xAI collections_search requires at least one collection id"
        )

    tool: dict[str, Any] = {
        "type": WIRE_TYPES["collections_search"],
        "collections": normalized,
    }
    if max_num_results is not None:
        if isinstance(max_num_results, bool) or not isinstance(max_num_results, int):
            raise GrokContractError("max_num_results must be an integer")
        if max_num_results < 1:
            raise GrokContractError("max_num_results must be at least 1")
        tool["max_num_results"] = max_num_results
    return tool


def build_mcp_tool(
    server_url: str,
    *,
    server_label: str | None = None,
    server_description: str | None = None,
    allowed_tool_names: Any = None,
    allowed_tools: Any = None,
    extra_headers: Any = None,
    headers: Any = None,
    connector_id: Any = None,
    require_approval: Any = None,
) -> dict[str, Any]:
    """Build a remote ``mcp`` tool body.

    Only ``server_url``-based remote servers are supported. ``connector_id`` and
    ``require_approval`` are accepted as arguments and deliberately not
    forwarded: they are OpenAI-shaped fields xAI does not implement, and a
    caller passing them has carried a config across providers. Legacy
    ``allowed_tools``/``headers`` are normalized to their xAI names.
    """
    if not isinstance(server_url, str) or not server_url.strip():
        raise GrokContractError("xAI remote mcp requires a non-empty server_url")
    normalized_url = server_url.strip()
    if not normalized_url.startswith(("https://", "http://")):
        raise GrokContractError(
            f"xAI remote mcp server_url must be an http(s) URL, got {server_url!r}"
        )

    tool: dict[str, Any] = {"type": WIRE_TYPES["mcp"], "server_url": normalized_url}

    label = (server_label or "").strip()
    if label:
        tool["server_label"] = label
    description = (server_description or "").strip()
    if description:
        tool["server_description"] = description

    names = _normalize_filter_list(
        allowed_tool_names if allowed_tool_names is not None else allowed_tools,
        limit=None,
        label="mcp.allowed_tool_names",
    )
    if names:
        tool["allowed_tool_names"] = names

    header_source = extra_headers if extra_headers is not None else headers
    if isinstance(header_source, dict):
        normalized_headers = {
            str(key): str(value)
            for key, value in header_source.items()
            if str(key).strip()
        }
        if normalized_headers:
            tool["extra_headers"] = normalized_headers

    return tool


def unsupported_mcp_fields(
    *, connector_id: Any = None, require_approval: Any = None
) -> list[str]:
    """Names of MCP fields that were supplied but cannot be sent.

    Exposed so a caller can report what was ignored instead of assuming it took
    effect.
    """
    dropped: list[str] = []
    if connector_id:
        dropped.append("connector_id")
    if require_approval:
        dropped.append("require_approval")
    return dropped
