"""Tests for the per-model capability matrix.

The failure these prevent: a single global ``effort`` value set sent to every
model. The field means different things across the family, the accepted values
differ, and one model has no dial at all — so a global value is either a 400 or,
worse, a silent change in cost.
"""

from __future__ import annotations

import pytest

from grok_contract import (
    EFFORT_UNSUPPORTED_MODELS,
    MODELS,
    MULTI_AGENT_COUNT,
    GrokContractError,
    agent_count_for_effort,
    canonical_model,
    effort_spec,
    effort_values_for,
    resolve_effort,
    resolve_effort_strict,
    supports_reasoning_effort,
)


class TestEffortValueSets:
    def test_47_and_46_accept_xhigh(self):
        # xhigh is real on 4.7/4.6 and absent on 4.5 — the one difference that
        # makes a shared value set wrong.
        assert effort_values_for("grok-4.7") == {"low", "medium", "high", "xhigh"}
        assert effort_values_for("grok-4.6") == {"low", "medium", "high", "xhigh"}

    def test_45_has_no_xhigh(self):
        assert effort_values_for("grok-4.5") == {"low", "medium", "high"}

    def test_43_alone_accepts_none(self):
        assert "none" in effort_values_for("grok-4.3")
        assert "none" not in effort_values_for("grok-4.7")
        assert "none" not in effort_values_for("grok-4.5")

    def test_multi_agent_takes_the_wide_set(self):
        assert effort_values_for("grok-4.20-multi-agent-0309") == {
            "low",
            "medium",
            "high",
            "xhigh",
        }


class TestEffortSupport:
    def test_models_without_an_effort_dial(self):
        for model in EFFORT_UNSUPPORTED_MODELS:
            assert supports_reasoning_effort(model) is False

    def test_plain_420_reasoning_model_rejects_effort(self):
        # It reasons, but has no effort parameter. This is the trap.
        assert supports_reasoning_effort("grok-4.20-0309-reasoning") is False

    def test_supported_models(self):
        for model in (
            "grok-4.7",
            "grok-4.6",
            "grok-4.5",
            "grok-4.3",
            "grok-4.20-multi-agent-0309",
        ):
            assert supports_reasoning_effort(model) is True

    def test_alias_resolves_to_its_target(self):
        assert supports_reasoning_effort("grok-4.20-multi-agent") is True
        assert supports_reasoning_effort("grok-4.3-latest") is True


class TestDefaults:
    def test_47_defaults_to_high(self):
        assert effort_spec("grok-4.7").default_effort == "high"

    def test_46_defaults_to_high(self):
        assert effort_spec("grok-4.6").default_effort == "high"

    def test_45_defaults_to_high(self):
        assert effort_spec("grok-4.5").default_effort == "high"

    def test_43_defaults_to_low(self):
        assert effort_spec("grok-4.3").default_effort == "low"

    def test_multi_agent_omits_effort_when_unset(self):
        # The API default is omission, not an invented agent count.
        assert effort_spec("grok-4.20-multi-agent-0309").default_effort is None


class TestNoneClamping:
    def test_none_clamps_to_low_on_47(self):
        # Reasoning cannot be disabled on 4.7, so the nearest intent is low.
        assert resolve_effort("grok-4.7", "none") == "low"

    def test_none_clamps_to_low_on_46(self):
        assert resolve_effort("grok-4.6", "none") == "low"

    def test_none_clamps_to_low_on_45(self):
        assert resolve_effort("grok-4.5", "none") == "low"

    def test_none_survives_on_43(self):
        # 4.3 genuinely supports disabling reasoning.
        assert resolve_effort("grok-4.3", "none") == "none"


class TestResolve:
    def test_valid_value_passes_through(self):
        assert resolve_effort("grok-4.7", "medium") == "medium"

    def test_case_and_whitespace_normalized(self):
        assert resolve_effort("grok-4.7", "  HIGH ") == "high"

    def test_invalid_value_falls_back_to_default(self):
        assert resolve_effort("grok-4.7", "ultra") == "high"
        assert resolve_effort("grok-4.3", "ultra") == "low"

    def test_unsupported_model_returns_none(self):
        assert resolve_effort("grok-4.20-0309-reasoning", "high") is None

    def test_empty_returns_default(self):
        assert resolve_effort("grok-4.7", None) == "high"


class TestResolveStrict:
    def test_strict_raises_on_invalid_value(self):
        with pytest.raises(GrokContractError, match="effort"):
            resolve_effort_strict("grok-4.7", "ultra")

    def test_strict_raises_on_unsupported_model(self):
        with pytest.raises(GrokContractError, match="does not implement"):
            resolve_effort_strict("grok-4.20-0309-reasoning", "high")

    def test_strict_allows_omission_on_unsupported_model(self):
        assert resolve_effort_strict("grok-4.20-0309-reasoning", None) is None

    def test_strict_still_clamps_none(self):
        assert resolve_effort_strict("grok-4.7", "none") == "low"


class TestMultiAgentCount:
    def test_low_and_medium_run_four_agents(self):
        assert MULTI_AGENT_COUNT["low"] == 4
        assert MULTI_AGENT_COUNT["medium"] == 4

    def test_high_and_xhigh_run_sixteen_agents(self):
        assert MULTI_AGENT_COUNT["high"] == 16
        assert MULTI_AGENT_COUNT["xhigh"] == 16

    def test_effort_selects_agent_count_not_depth(self):
        assert agent_count_for_effort("grok-4.20-multi-agent-0309", "low") == 4
        assert agent_count_for_effort("grok-4.20-multi-agent-0309", "high") == 16

    def test_other_models_have_no_agent_count(self):
        # On every other model effort is thinking depth, so there is no count.
        assert agent_count_for_effort("grok-4.7", "high") is None


class TestContextWindows:
    def test_47_and_46_hold_500k(self):
        assert MODELS["grok-4.7"].context_window == 500_000
        assert MODELS["grok-4.6"].context_window == 500_000

    def test_45_holds_500k(self):
        assert MODELS["grok-4.5"].context_window == 500_000

    def test_43_holds_1m(self):
        assert MODELS["grok-4.3"].context_window == 1_000_000

    def test_build_holds_256k(self):
        assert MODELS["grok-build-0.1"].context_window == 256_000

    def test_multi_agent_holds_2m(self):
        assert MODELS["grok-4.20-multi-agent-0309"].context_window == 2_000_000

    def test_output_limits(self):
        assert MODELS["grok-4.5"].max_output_tokens == 100_000
        assert MODELS["grok-4.3"].max_output_tokens == 100_000
        assert MODELS["grok-build-0.1"].max_output_tokens == 64_000

    def test_47_and_46_publish_no_output_limit(self):
        # None is a fact about the model, not a missing value.
        assert MODELS["grok-4.7"].max_output_tokens is None
        assert MODELS["grok-4.6"].max_output_tokens is None
        assert MODELS["grok-4.7"].has_published_output_limit is False

    def test_image_models_have_no_context_window(self):
        for model in ("grok-imagine-image-2.0", "grok-imagine-image"):
            assert MODELS[model].context_window is None


class TestCapabilityIsPerModel:
    def test_non_reasoning_sibling_lacks_reasoning_capability(self):
        # Same context window, different capability set.
        assert MODELS["grok-4.20-0309-non-reasoning"].is_reasoning is False
        assert MODELS["grok-4.20-0309-reasoning"].is_reasoning is True

    def test_knowledge_cutoffs(self):
        assert MODELS["grok-4.7"].knowledge_cutoff == "May 2026"
        assert MODELS["grok-4.6"].knowledge_cutoff == "February 1, 2026"


class TestCanonicalModel:
    def test_alias_resolves(self):
        assert canonical_model("grok-4.20-multi-agent") == "grok-4.20-multi-agent-0309"
        assert canonical_model("grok-code-fast") == "grok-build-0.1"

    def test_unknown_passes_through(self):
        assert canonical_model("grok-4.7") == "grok-4.7"
