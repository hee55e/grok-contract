"""Tests for the reasoning and sampling contract.

Each test states the failure it prevents: a request that would have been
rejected by xAI with an opaque 400, or a constraint that would have been
silently dropped while the caller believed it was enforced.
"""

from __future__ import annotations

import pytest

from grok_contract import (
    GrokContractError,
    drop_unsupported_reasoning_effort,
    is_noop_sampling_value,
    supports_reasoning_effort,
    validate_reasoning_request,
)


class TestNoopSamplingValues:
    def test_zero_penalty_is_a_noop_default(self):
        # A portable config persists 0 for both penalties. Sending it fails a
        # request that never asked for a penalty.
        assert is_noop_sampling_value("presence_penalty", 0) is True
        assert is_noop_sampling_value("frequency_penalty", 0.0) is True

    def test_nonzero_penalty_is_a_real_request(self):
        assert is_noop_sampling_value("presence_penalty", 0.5) is False
        assert is_noop_sampling_value("frequency_penalty", -0.1) is False

    def test_bool_is_not_a_number_here(self):
        # bool is an int subclass; treating False as 0.0 would silently drop a
        # value the caller set deliberately.
        assert is_noop_sampling_value("presence_penalty", False) is False

    def test_empty_stop_variants_are_noops(self):
        assert is_noop_sampling_value("stop", None) is True
        assert is_noop_sampling_value("stop", "") is True
        assert is_noop_sampling_value("stop", "   ") is True
        assert is_noop_sampling_value("stop", []) is True
        assert is_noop_sampling_value("stop", ["", " "]) is True

    def test_real_stop_sequence_is_not_a_noop(self):
        assert is_noop_sampling_value("stop", "END") is False
        assert is_noop_sampling_value("stop", ["END"]) is False


class TestReasoningEffortSupport:
    def test_effort_supported_models(self):
        for model in ("grok-4.7", "grok-4.6", "grok-4.5", "grok-4.3", "grok-4.20-multi-agent-0309"):
            assert supports_reasoning_effort(model) is True

    def test_effort_unsupported_on_plain_reasoning_model(self):
        # grok-4.20-0309-reasoning is a reasoning model that does NOT take effort.
        assert supports_reasoning_effort("grok-4.20-0309-reasoning") is False


class TestValidateReasoningRequest:
    def test_drops_noop_penalties_on_reasoning_model(self):
        payload = {"model": "grok-4.7", "presence_penalty": 0, "frequency_penalty": 0.0}
        result = validate_reasoning_request("grok-4.7", payload)
        assert "presence_penalty" not in result
        assert "frequency_penalty" not in result

    def test_raises_on_real_penalty(self):
        payload = {"model": "grok-4.7", "presence_penalty": 0.7}
        with pytest.raises(GrokContractError, match="presence_penalty"):
            validate_reasoning_request("grok-4.7", payload)

    def test_raises_on_real_stop(self):
        payload = {"model": "grok-4.7", "stop": ["DONE"]}
        with pytest.raises(GrokContractError, match="stop"):
            validate_reasoning_request("grok-4.7", payload)

    def test_raises_on_effort_for_unsupported_reasoning_model(self):
        payload = {"model": "grok-4.20-0309-reasoning", "reasoning": {"effort": "high"}}
        with pytest.raises(GrokContractError, match="reasoning.effort"):
            validate_reasoning_request("grok-4.20-0309-reasoning", payload)

    def test_raises_on_reasoning_effort_alias(self):
        payload = {"model": "grok-4.20-0309-reasoning", "reasoning_effort": "high"}
        with pytest.raises(GrokContractError, match="reasoning_effort"):
            validate_reasoning_request("grok-4.20-0309-reasoning", payload)

    def test_non_reasoning_model_is_untouched(self):
        # The contract must not police a model that has no such restriction.
        payload = {"model": "some-chat-model", "presence_penalty": 0.5, "stop": ["X"]}
        result = validate_reasoning_request("some-chat-model", payload)
        assert result["presence_penalty"] == 0.5
        assert result["stop"] == ["X"]


class TestDropEffort:
    def test_removes_effort_and_keeps_other_reasoning_keys(self):
        payload = {"reasoning": {"effort": "high", "summary": "auto"}}
        assert drop_unsupported_reasoning_effort(payload) is True
        assert payload["reasoning"] == {"summary": "auto"}

    def test_removes_empty_reasoning_block(self):
        payload = {"reasoning": {"effort": "high"}}
        assert drop_unsupported_reasoning_effort(payload) is True
        assert "reasoning" not in payload

    def test_removes_flat_alias(self):
        payload = {"reasoning_effort": "low"}
        assert drop_unsupported_reasoning_effort(payload) is True
        assert "reasoning_effort" not in payload

    def test_reports_nothing_removed(self):
        payload = {"reasoning": {"summary": "auto"}}
        assert drop_unsupported_reasoning_effort(payload) is False
