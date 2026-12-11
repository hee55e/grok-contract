"""Tests for include alias normalization and image parameter contracts.

The include failure: an OpenAI-shaped include value reaches xAI and the request
is rejected for a field the caller never meant to send. The image failure: an
aspect ratio valid on one image model generation is a 400 on the other.
"""

from __future__ import annotations

import pytest

from grok_contract import (
    BASE_ASPECT_RATIOS,
    IMAGE_2_ASPECT_RATIOS,
    MAX_BATCH_SIZE,
    GrokContractError,
    aspect_ratios_for,
    build_image_payload,
    max_edit_images_for,
    normalize_include_values,
)


class TestIncludeNormalization:
    def test_translates_known_alias(self):
        assert normalize_include_values("web_search_call_output") == [
            "web_search_call.action.sources"
        ]

    def test_drops_mcp_alias_because_xai_returns_it_unconditionally(self):
        assert normalize_include_values("mcp_call_output") == []

    def test_passes_through_unknown_value(self):
        # An already-xAI-shaped value must survive untouched.
        assert normalize_include_values("reasoning.encrypted_content") == [
            "reasoning.encrypted_content"
        ]

    def test_accepts_list_and_preserves_order(self):
        result = normalize_include_values(
            ["code_execution_call_output", "collections_search_call_output"]
        )
        assert result == [
            "code_interpreter_call.outputs",
            "file_search_call.results",
        ]

    def test_deduplicates(self):
        result = normalize_include_values(["web_search_call_output", "web_search_call_output"])
        assert result == ["web_search_call.action.sources"]

    def test_ignores_non_string_and_blank(self):
        assert normalize_include_values([None, 5, "", "  "]) == []

    def test_ignores_unsupported_container(self):
        assert normalize_include_values({"a": 1}) == []


class TestAspectRatios:
    def test_image_2_has_wide_ratios(self):
        assert "21:9" in IMAGE_2_ASPECT_RATIOS
        assert "5:2" in IMAGE_2_ASPECT_RATIOS

    def test_base_model_lacks_wide_ratios(self):
        assert "21:9" not in BASE_ASPECT_RATIOS
        assert "5:2" not in BASE_ASPECT_RATIOS

    def test_resolution_is_per_model(self):
        assert aspect_ratios_for("grok-imagine-image-2.0") == IMAGE_2_ASPECT_RATIOS
        assert aspect_ratios_for("grok-imagine-image") == BASE_ASPECT_RATIOS


class TestEditImageLimits:
    def test_image_2_accepts_more_references(self):
        assert max_edit_images_for("grok-imagine-image-2.0") == 5
        assert max_edit_images_for("grok-imagine-image") == 3


class TestBuildImagePayload:
    def test_minimal_payload(self):
        payload = build_image_payload("grok-imagine-image-2.0", "a lighthouse")
        assert payload["model"] == "grok-imagine-image-2.0"
        assert payload["prompt"] == "a lighthouse"
        assert payload["n"] == 1

    def test_rejects_empty_prompt(self):
        with pytest.raises(GrokContractError, match="prompt"):
            build_image_payload("grok-imagine-image-2.0", "   ")

    def test_accepts_wide_ratio_on_image_2(self):
        payload = build_image_payload("grok-imagine-image-2.0", "x", aspect_ratio="21:9")
        assert payload["aspect_ratio"] == "21:9"

    def test_rejects_wide_ratio_on_base_model(self):
        # This is the exact cross-generation mistake that returns a 400.
        with pytest.raises(GrokContractError, match="aspect_ratio"):
            build_image_payload("grok-imagine-image", "x", aspect_ratio="21:9")

    def test_rejects_unknown_resolution(self):
        with pytest.raises(GrokContractError, match="resolution"):
            build_image_payload("grok-imagine-image-2.0", "x", resolution="4k")

    def test_rejects_unknown_quality(self):
        with pytest.raises(GrokContractError, match="quality"):
            build_image_payload("grok-imagine-image-2.0", "x", quality="ultra")

    def test_rejects_unknown_response_format(self):
        with pytest.raises(GrokContractError, match="response_format"):
            build_image_payload("grok-imagine-image-2.0", "x", response_format="png")

    def test_clamps_batch_size_to_max(self):
        payload = build_image_payload("grok-imagine-image-2.0", "x", n=50)
        assert payload["n"] == MAX_BATCH_SIZE

    def test_rejects_zero_batch_size(self):
        with pytest.raises(GrokContractError, match="at least 1"):
            build_image_payload("grok-imagine-image-2.0", "x", n=0)

    def test_rejects_non_integer_batch_size(self):
        with pytest.raises(GrokContractError, match="integer"):
            build_image_payload("grok-imagine-image-2.0", "x", n="3")

    def test_accepts_reference_images_within_limit(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0", "x", reference_images=["a.png", "b.png"]
        )
        assert payload["image"] == ["a.png", "b.png"]

    def test_rejects_too_many_reference_images(self):
        with pytest.raises(GrokContractError, match="reference images"):
            build_image_payload(
                "grok-imagine-image", "x", reference_images=["a", "b", "c", "d"]
            )
