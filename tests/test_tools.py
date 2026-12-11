"""Tests for xAI native tool contracts.

The failures these prevent are all wire-shape mistakes that return an opaque 400:

* sending ``code_execution`` as the wire type when xAI expects
  ``code_interpreter``;
* setting both an allow list and a deny list, which xAI rejects;
* exceeding the documented filter caps;
* forwarding OpenAI-shaped MCP fields (``connector_id``, ``require_approval``)
  that xAI does not implement, or an MCP server with no ``server_url``.
"""

from __future__ import annotations

import pytest

from grok_contract import (
    FILE_SEARCH_ALIAS,
    MAX_WEB_SEARCH_DOMAINS,
    MAX_X_SEARCH_HANDLES,
    NATIVE_TOOLS,
    WIRE_TYPES,
    GrokContractError,
    build_code_execution_tool,
    build_collections_search_tool,
    build_mcp_tool,
    build_web_search_tool,
    build_x_search_tool,
    normalize_search_date,
    unsupported_mcp_fields,
    wire_type_for,
)


class TestWireTypes:
    def test_code_execution_sends_code_interpreter(self):
        # The name and the wire type differ; this is the whole trap.
        assert wire_type_for("code_execution") == "code_interpreter"
        assert build_code_execution_tool() == {"type": "code_interpreter"}

    def test_other_tools_keep_their_name(self):
        assert wire_type_for("web_search") == "web_search"
        assert wire_type_for("x_search") == "x_search"
        assert wire_type_for("mcp") == "mcp"

    def test_unknown_tool_raises(self):
        with pytest.raises(GrokContractError, match="unknown"):
            wire_type_for("image_gen")

    def test_five_native_tools(self):
        assert NATIVE_TOOLS == {
            "web_search",
            "x_search",
            "code_execution",
            "collections_search",
            "mcp",
        }

    def test_file_search_is_an_alias(self):
        assert FILE_SEARCH_ALIAS == "file_search"
        assert FILE_SEARCH_ALIAS not in NATIVE_TOOLS


class TestWebSearch:
    def test_minimal_tool(self):
        assert build_web_search_tool() == {"type": "web_search"}

    def test_allowed_domains(self):
        tool = build_web_search_tool(allowed_domains=["x.ai", "docs.x.ai"])
        assert tool["filters"]["allowed_domains"] == ["x.ai", "docs.x.ai"]

    def test_excluded_domains(self):
        tool = build_web_search_tool(excluded_domains=["spam.example"])
        assert tool["filters"]["excluded_domains"] == ["spam.example"]

    def test_both_lists_rejected(self):
        # xAI rejects the combination, so it fails here instead.
        with pytest.raises(GrokContractError, match="cannot set allowed and excluded"):
            build_web_search_tool(
                allowed_domains=["x.ai"], excluded_domains=["spam.example"]
            )

    def test_domain_cap_is_five(self):
        assert MAX_WEB_SEARCH_DOMAINS == 5
        build_web_search_tool(allowed_domains=[f"d{i}.com" for i in range(5)])
        with pytest.raises(GrokContractError, match="at most 5"):
            build_web_search_tool(allowed_domains=[f"d{i}.com" for i in range(6)])

    def test_image_understanding_flag(self):
        tool = build_web_search_tool(enable_image_understanding=True)
        assert tool["enable_image_understanding"] is True

    def test_false_flag_is_omitted(self):
        tool = build_web_search_tool(enable_image_understanding=False)
        assert "enable_image_understanding" not in tool

    def test_deduplicates_case_insensitively(self):
        tool = build_web_search_tool(allowed_domains=["X.ai", "x.ai"])
        assert tool["filters"]["allowed_domains"] == ["X.ai"]


class TestXSearch:
    def test_minimal_tool(self):
        assert build_x_search_tool() == {"type": "x_search"}

    def test_handles_strip_at_sign(self):
        # xAI expects the bare handle.
        tool = build_x_search_tool(allowed_x_handles=["@xai", "elonmusk"])
        assert tool["allowed_x_handles"] == ["xai", "elonmusk"]

    def test_excluded_handles(self):
        tool = build_x_search_tool(excluded_x_handles=["@spam"])
        assert tool["excluded_x_handles"] == ["spam"]

    def test_both_handle_lists_rejected(self):
        with pytest.raises(GrokContractError, match="cannot set allowed and excluded"):
            build_x_search_tool(
                allowed_x_handles=["@xai"], excluded_x_handles=["@spam"]
            )

    def test_handle_cap_is_ten(self):
        assert MAX_X_SEARCH_HANDLES == 10
        build_x_search_tool(allowed_x_handles=[f"h{i}" for i in range(10)])
        with pytest.raises(GrokContractError, match="at most 10"):
            build_x_search_tool(allowed_x_handles=[f"h{i}" for i in range(11)])

    def test_date_range(self):
        tool = build_x_search_tool(from_date="2026-01-01", to_date="2026-02-01")
        assert tool["from_date"] == "2026-01-01"
        assert tool["to_date"] == "2026-02-01"

    def test_media_understanding_flags(self):
        tool = build_x_search_tool(
            enable_image_understanding=True, enable_video_understanding=True
        )
        assert tool["enable_image_understanding"] is True
        assert tool["enable_video_understanding"] is True


class TestSearchDates:
    def test_bare_date(self):
        assert normalize_search_date("2026-03-09") == "2026-03-09"

    def test_iso_timestamp_is_truncated(self):
        assert normalize_search_date("2026-03-09T12:34:56Z") == "2026-03-09"

    def test_invalid_date_raises(self):
        with pytest.raises(GrokContractError, match="YYYY-MM-DD"):
            normalize_search_date("March 9")

    def test_empty_raises(self):
        with pytest.raises(GrokContractError, match="non-empty"):
            normalize_search_date("   ")


class TestCollectionsSearch:
    def test_canonical_shape(self):
        tool = build_collections_search_tool(["col-1", "col-2"])
        assert tool["type"] == "collections_search"
        assert tool["collections"] == ["col-1", "col-2"]

    def test_accepts_openai_alias(self):
        # A portable config sends vector_store_ids; it must still work.
        tool = build_collections_search_tool(vector_store_ids=["vs-1"])
        assert tool["collections"] == ["vs-1"]

    def test_requires_at_least_one_collection(self):
        with pytest.raises(GrokContractError, match="at least one collection"):
            build_collections_search_tool([])

    def test_max_num_results(self):
        tool = build_collections_search_tool(["c"], max_num_results=5)
        assert tool["max_num_results"] == 5

    def test_rejects_non_positive_max_num_results(self):
        with pytest.raises(GrokContractError, match="at least 1"):
            build_collections_search_tool(["c"], max_num_results=0)


class TestMcp:
    def test_remote_server(self):
        tool = build_mcp_tool("https://mcp.example.com/mcp")
        assert tool["type"] == "mcp"
        assert tool["server_url"] == "https://mcp.example.com/mcp"

    def test_server_url_required(self):
        with pytest.raises(GrokContractError, match="server_url"):
            build_mcp_tool("")

    def test_non_http_url_rejected(self):
        with pytest.raises(GrokContractError, match="http"):
            build_mcp_tool("ftp://mcp.example.com")

    def test_label_and_description(self):
        tool = build_mcp_tool(
            "https://mcp.example.com",
            server_label="example",
            server_description="A test server",
        )
        assert tool["server_label"] == "example"
        assert tool["server_description"] == "A test server"

    def test_connector_id_is_not_forwarded(self):
        # OpenAI-shaped field xAI does not implement.
        tool = build_mcp_tool("https://mcp.example.com", connector_id="conn_123")
        assert "connector_id" not in tool

    def test_require_approval_is_not_forwarded(self):
        tool = build_mcp_tool("https://mcp.example.com", require_approval="always")
        assert "require_approval" not in tool

    def test_legacy_allowed_tools_normalized(self):
        tool = build_mcp_tool("https://mcp.example.com", allowed_tools=["ask_question"])
        assert tool["allowed_tool_names"] == ["ask_question"]

    def test_legacy_headers_normalized(self):
        tool = build_mcp_tool("https://mcp.example.com", headers={"X-Trace": "1"})
        assert tool["extra_headers"] == {"X-Trace": "1"}

    def test_canonical_names_win(self):
        tool = build_mcp_tool(
            "https://mcp.example.com",
            allowed_tool_names=["canonical"],
            allowed_tools=["legacy"],
        )
        assert tool["allowed_tool_names"] == ["canonical"]

    def test_unsupported_fields_are_reported(self):
        dropped = unsupported_mcp_fields(connector_id="c", require_approval="always")
        assert dropped == ["connector_id", "require_approval"]

    def test_nothing_dropped_when_absent(self):
        assert unsupported_mcp_fields() == []


class TestWireTypeTable:
    def test_every_tool_has_a_wire_type(self):
        for tool in NATIVE_TOOLS:
            assert tool in WIRE_TYPES
