"""Tests for service_tier and the retired-slug redirect table.

Two billing failures are prevented here:

* sending ``service_tier: "default"``, which is the same request as omitting the
  field and therefore pure noise;
* attributing cost to the tier that was *requested*. The premium is billed on
  the tier the response echoes, so a request that asked for priority but was
  served standard is not billed the premium.
"""

from __future__ import annotations

import pytest

from grok_contract import (
    REDIRECTS,
    RETIRED_SLUGS,
    SERVICE_TIERS,
    TRANSMITTED_TIER,
    GrokContractError,
    apply_service_tier,
    billing_model_for,
    is_priority_billed,
    is_retired,
    normalize_service_tier,
    redirect_for,
    resolve_redirect,
    served_tier,
)


class TestNormalizeServiceTier:
    def test_default_is_not_sent(self):
        # Identical to omitting the field, so it must not reach the wire.
        assert normalize_service_tier("default") is None

    def test_priority_is_sent(self):
        assert normalize_service_tier("priority") == "priority"

    def test_case_and_whitespace_normalized(self):
        assert normalize_service_tier("  PRIORITY ") == "priority"

    def test_absent_is_absent(self):
        assert normalize_service_tier(None) is None
        assert normalize_service_tier("") is None

    def test_unknown_value_raises(self):
        # A typo in a billing field must not be silent.
        with pytest.raises(GrokContractError, match="service_tier"):
            normalize_service_tier("turbo")

    def test_non_string_raises(self):
        with pytest.raises(GrokContractError, match="string"):
            normalize_service_tier(1)

    def test_documented_values(self):
        assert SERVICE_TIERS == {"default", "priority"}
        assert TRANSMITTED_TIER == "priority"


class TestApplyServiceTier:
    def test_priority_is_written(self):
        payload = {}
        apply_service_tier(payload, "priority")
        assert payload["service_tier"] == "priority"

    def test_default_writes_nothing(self):
        payload = {"model": "grok-4.7"}
        apply_service_tier(payload, "default")
        assert "service_tier" not in payload

    def test_absent_writes_nothing(self):
        payload = {}
        apply_service_tier(payload, None)
        assert "service_tier" not in payload


class TestBillingFollowsTheResponse:
    def test_served_priority_bills_priority(self):
        assert is_priority_billed({"service_tier": "priority"}) is True

    def test_served_default_does_not_bill_priority(self):
        # The request may have asked for priority; the response decides.
        assert is_priority_billed({"service_tier": "default"}) is False

    def test_missing_tier_is_not_billed(self):
        assert is_priority_billed({}) is False
        assert is_priority_billed(None) is False

    def test_reads_attribute_from_object(self):
        class Response:
            service_tier = "priority"

        assert served_tier(Response()) == "priority"
        assert is_priority_billed(Response()) is True

    def test_served_tier_normalized(self):
        assert served_tier({"service_tier": "  PRIORITY  "}) == "priority"


class TestRetiredSlugs:
    def test_legacy_reasoning_slugs_redirect_to_43(self):
        assert RETIRED_SLUGS["grok-4-1-fast-reasoning"] == "grok-4.3"
        assert RETIRED_SLUGS["grok-4-fast-reasoning"] == "grok-4.3"

    def test_legacy_non_reasoning_slugs_redirect_to_43(self):
        assert RETIRED_SLUGS["grok-4-1-fast-non-reasoning"] == "grok-4.3"
        assert RETIRED_SLUGS["grok-4-fast-non-reasoning"] == "grok-4.3"

    def test_undated_legacy_slug(self):
        assert RETIRED_SLUGS["grok-4-0709"] == "grok-4.3"

    def test_coding_slug_redirects_to_build(self):
        assert RETIRED_SLUGS["grok-code-fast-1"] == "grok-build-0.1"

    def test_grok_3_redirects(self):
        assert RETIRED_SLUGS["grok-3"] == "grok-4.3"

    def test_image_pro_redirects_to_quality(self):
        assert RETIRED_SLUGS["grok-imagine-image-pro"] == "grok-imagine-image-quality"

    def test_is_retired(self):
        assert is_retired("grok-3") is True
        assert is_retired("grok-4.7") is False


class TestRedirectDetails:
    def test_reasoning_redirect_records_effort(self):
        spec = redirect_for("grok-4-1-fast-reasoning")
        assert spec.target_model == "grok-4.3"
        assert spec.target_effort == "low"

    def test_non_reasoning_redirect_records_none_effort(self):
        spec = redirect_for("grok-4-fast-non-reasoning")
        assert spec.target_effort == "none"

    def test_unknown_effort_is_not_guessed(self):
        # grok-4-0709 has no documented target effort, so it stays unknown.
        assert redirect_for("grok-4-0709").target_effort is None

    def test_image_redirect_carries_its_own_date(self):
        spec = redirect_for("grok-imagine-image-pro")
        assert spec.redirect_date == "2026-11-02"

    def test_active_model_has_no_redirect(self):
        assert redirect_for("grok-4.7") is None

    def test_chain_is_followed_to_the_end(self):
        # image-pro -> image-quality -> image-2.0
        resolved = resolve_redirect("grok-imagine-image-pro")
        assert resolved.target_model == "grok-imagine-image-2.0"


class TestBillingModel:
    def test_retired_slug_bills_as_its_final_target(self):
        # The consequence a caller cannot see: billing follows the redirect.
        assert billing_model_for("grok-imagine-image-pro") == "grok-imagine-image-2.0"
        assert billing_model_for("grok-3") == "grok-4.3"

    def test_active_slug_bills_as_itself(self):
        assert billing_model_for("grok-4.7") == "grok-4.7"

    def test_every_redirect_has_a_target(self):
        for slug, spec in REDIRECTS.items():
            assert spec.target_model
            assert spec.target_model != slug
