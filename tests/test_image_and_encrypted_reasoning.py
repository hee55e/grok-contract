"""Tests for the extended image contract and encrypted-reasoning asymmetry.

Image failures prevented:

* sending ``quality`` to a model that has no quality parameter (only Image 2
  does), where it is silently ignored rather than applied;
* sending ``aspect_ratio`` on a single-image edit, where xAI derives the ratio
  from the input and ignores the field;
* an invalid ``storage_options`` block — no filename, or an expiry outside one
  hour to thirty days — reaching the provider.

Encrypted-reasoning failure prevented: assuming every Grok 4 model returns
encrypted reasoning unconditionally. Only ``grok-4.7`` does; on the others,
omitting the include silently loses reasoning continuity.
"""

from __future__ import annotations

import pytest

from grok_contract import (
    DEFAULT_RESPONSE_FORMAT,
    IMAGE_MODELS,
    STORAGE_EXPIRES_MAX_SECONDS,
    STORAGE_EXPIRES_MIN_SECONDS,
    VENDOR_DEFAULT_QUALITY,
    GrokContractError,
    always_returns_encrypted_reasoning,
    build_image_payload,
    build_storage_options,
    endpoint_for,
    needs_encrypted_reasoning_include,
    normalize_storage_expires_after,
    should_request_encrypted_reasoning,
    supports_quality,
)


class TestQualityGating:
    def test_only_image_2_has_quality(self):
        assert supports_quality("grok-imagine-image-2.0") is True
        assert supports_quality("grok-imagine-image") is False
        assert supports_quality("grok-imagine-image-quality") is False

    def test_image_2_accepts_quality(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0", "x", quality="medium"
        )
        assert payload["quality"] == "medium"

    def test_older_model_refuses_quality(self):
        # Silently ignoring it would leave the caller believing it applied.
        with pytest.raises(GrokContractError, match="does not implement the quality"):
            build_image_payload("grok-imagine-image", "x", quality="low")

    def test_explicit_auto_is_preserved(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0", "x", quality="auto"
        )
        assert payload["quality"] == "auto"

    def test_vendor_default_recorded(self):
        assert VENDOR_DEFAULT_QUALITY == "auto"


class TestSingleEditAspectRatio:
    def test_single_edit_drops_aspect_ratio(self):
        # xAI derives the ratio from the input image.
        payload = build_image_payload(
            "grok-imagine-image-2.0", "x", aspect_ratio="16:9", reference_images=["a.png"]
        )
        assert "aspect_ratio" not in payload

    def test_multi_edit_keeps_aspect_ratio(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0",
            "x",
            aspect_ratio="16:9",
            reference_images=["a.png", "b.png"],
        )
        assert payload["aspect_ratio"] == "16:9"

    def test_generation_keeps_aspect_ratio(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0", "x", aspect_ratio="21:9"
        )
        assert payload["aspect_ratio"] == "21:9"

    def test_single_edit_still_validates_the_value(self):
        # The ratio is dropped, but an invalid one is still a caller mistake.
        with pytest.raises(GrokContractError, match="aspect_ratio"):
            build_image_payload(
                "grok-imagine-image",
                "x",
                aspect_ratio="21:9",
                reference_images=["a.png"],
            )


class TestFileIdInputs:
    def test_file_ids_are_accepted_as_references(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0", "x", file_ids=["file-1"]
        )
        assert payload["image"] == ["file-1"]

    def test_urls_and_file_ids_mix(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0",
            "x",
            reference_images=["https://example.com/a.png"],
            file_ids=["file-1"],
        )
        assert payload["image"] == ["https://example.com/a.png", "file-1"]

    def test_combined_cap_is_enforced(self):
        with pytest.raises(GrokContractError, match="at most 5"):
            build_image_payload(
                "grok-imagine-image-2.0",
                "x",
                reference_images=["a", "b", "c"],
                file_ids=["d", "e", "f"],
            )


class TestStorageOptions:
    def test_filename_is_required(self):
        assert build_storage_options(filename="") is None
        assert build_storage_options(filename=None) is None

    def test_minimal_options(self):
        assert build_storage_options(filename="skyline.jpg") == {
            "filename": "skyline.jpg"
        }

    def test_filename_is_trimmed(self):
        assert build_storage_options(filename="  a.png  ")["filename"] == "a.png"

    def test_expiry_within_range(self):
        options = build_storage_options(filename="a.png", expires_after=3600)
        assert options["expires_after"] == 3600

    def test_expiry_bounds(self):
        assert STORAGE_EXPIRES_MIN_SECONDS == 3600
        assert STORAGE_EXPIRES_MAX_SECONDS == 2_592_000

    def test_expiry_below_minimum_raises(self):
        with pytest.raises(GrokContractError, match="between"):
            build_storage_options(filename="a.png", expires_after=3599)

    def test_expiry_above_maximum_raises(self):
        with pytest.raises(GrokContractError, match="between"):
            build_storage_options(filename="a.png", expires_after=2_592_001)

    def test_non_integer_expiry_raises(self):
        with pytest.raises(GrokContractError, match="integer"):
            build_storage_options(filename="a.png", expires_after="1h")

    def test_public_url_bool(self):
        options = build_storage_options(filename="a.png", public_url=True)
        assert options["public_url"] is True

    def test_public_url_object_with_expiry(self):
        options = build_storage_options(
            filename="a.png", public_url={"expires_after": 7200}
        )
        assert options["public_url"] == {"expires_after": 7200}

    def test_public_url_object_without_expiry_becomes_true(self):
        options = build_storage_options(filename="a.png", public_url={})
        assert options["public_url"] is True

    def test_invalid_public_url_type_raises(self):
        with pytest.raises(GrokContractError, match="public_url"):
            build_storage_options(filename="a.png", public_url="yes")

    def test_payload_carries_storage_options(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0",
            "x",
            storage_options={"filename": "out.png", "expires_after": 3600},
        )
        assert payload["storage_options"]["filename"] == "out.png"

    def test_payload_drops_storage_options_without_filename(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0", "x", storage_options={"expires_after": 3600}
        )
        assert "storage_options" not in payload


class TestExpiryHelper:
    def test_absent_is_none(self):
        assert normalize_storage_expires_after(None) is None

    def test_bool_is_rejected(self):
        # bool is an int subclass; True would otherwise read as 1 second.
        with pytest.raises(GrokContractError, match="integer"):
            normalize_storage_expires_after(True)


class TestEndpoints:
    def test_generation_without_references(self):
        payload = build_image_payload("grok-imagine-image-2.0", "x")
        assert endpoint_for(payload) == "/images/generations"

    def test_edit_with_references(self):
        payload = build_image_payload(
            "grok-imagine-image-2.0", "x", reference_images=["a.png"]
        )
        assert endpoint_for(payload) == "/images/edits"

    def test_all_image_models_use_json_endpoints(self):
        assert IMAGE_MODELS == {
            "grok-imagine-image-2.0",
            "grok-imagine-image",
            "grok-imagine-image-quality",
        }

    def test_default_response_format(self):
        assert DEFAULT_RESPONSE_FORMAT == "b64_json"


class TestEncryptedReasoningAsymmetry:
    def test_47_returns_it_unconditionally(self):
        assert always_returns_encrypted_reasoning("grok-4.7") is True

    def test_other_models_do_not(self):
        assert always_returns_encrypted_reasoning("grok-4.6") is False
        assert always_returns_encrypted_reasoning("grok-4.5") is False

    def test_47_needs_no_include(self):
        assert needs_encrypted_reasoning_include("grok-4.7") is False

    def test_other_reasoning_models_need_the_include(self):
        # Omitting it here silently loses reasoning continuity.
        assert needs_encrypted_reasoning_include("grok-4.6") is True
        assert needs_encrypted_reasoning_include("grok-4.5") is True

    def test_non_reasoning_model_needs_nothing(self):
        assert needs_encrypted_reasoning_include("grok-4.20-0309-non-reasoning") is False

    def test_requesting_on_47_is_a_noop(self):
        # It always returns it, so adding the include changes nothing.
        assert should_request_encrypted_reasoning("grok-4.7", requested=True) is False

    def test_requesting_on_46_adds_the_include(self):
        assert should_request_encrypted_reasoning("grok-4.6", requested=True) is True

    def test_not_requested_adds_nothing(self):
        assert should_request_encrypted_reasoning("grok-4.6", requested=False) is False
