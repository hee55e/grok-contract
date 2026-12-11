"""Tests for context compaction and conversation continuation.

The compaction failure: an opaque ``encrypted_content`` blob is parsed, cleaned
or re-encoded, and the continuation silently corrupts. The ordering failure: a
new turn is placed before the compaction item, putting it outside the compacted
history.

The continuation failures: a stale ``previous_response_id`` is retried with the
same id and fails identically, or the id optimization is attempted under
``store=false`` on an HTTP client that owns no connection cache.
"""

from __future__ import annotations

import pytest

from grok_contract import (
    COMPACTION_ITEM_TYPE,
    STALE_RESPONSE_ERROR,
    GrokAPIError,
    GrokContractError,
    build_compacted_input,
    compaction_position,
    continuation_policy,
    find_compaction_items,
    is_compaction_item,
    is_stale_response_error,
    items_before_compaction,
    passthrough_compaction_item,
    recovery_payload,
    validate_compaction_item,
)

OPAQUE = "gAAAAABopaque-encrypted-blob-do-not-parse"


def _item(**overrides):
    item = {
        "type": "compaction",
        "id": "cmp_123",
        "encrypted_content": OPAQUE,
    }
    item.update(overrides)
    return item


class TestCompactionItem:
    def test_recognizes_compaction_item(self):
        assert is_compaction_item(_item()) is True

    def test_other_items_are_not_compaction(self):
        assert is_compaction_item({"type": "message"}) is False
        assert is_compaction_item("text") is False
        assert is_compaction_item(None) is False

    def test_valid_item_passes(self):
        assert validate_compaction_item(_item())["id"] == "cmp_123"

    def test_requires_id(self):
        with pytest.raises(GrokContractError, match="id"):
            validate_compaction_item(_item(id=""))

    def test_requires_encrypted_content(self):
        with pytest.raises(GrokContractError, match="encrypted_content"):
            validate_compaction_item(_item(encrypted_content=""))

    def test_requires_correct_type(self):
        with pytest.raises(GrokContractError, match="type"):
            validate_compaction_item(_item(type="message"))

    def test_requires_mapping(self):
        with pytest.raises(GrokContractError, match="mapping"):
            validate_compaction_item(["not", "a", "dict"])


class TestPassthrough:
    def test_encrypted_content_is_byte_identical(self):
        # The core guarantee: the blob is never decoded or re-encoded.
        result = passthrough_compaction_item(_item())
        assert result["encrypted_content"] == OPAQUE

    def test_only_contract_keys_are_carried(self):
        result = passthrough_compaction_item(_item(extra_field="noise"))
        assert set(result) == {"type", "id", "encrypted_content"}

    def test_type_is_preserved(self):
        assert passthrough_compaction_item(_item())["type"] == COMPACTION_ITEM_TYPE

    def test_does_not_mutate_input(self):
        item = _item()
        passthrough_compaction_item(item)
        assert item["encrypted_content"] == OPAQUE


class TestCompactedInput:
    def test_compaction_item_comes_first(self):
        result = build_compacted_input(_item(), [{"role": "user", "content": "hi"}])
        assert result[0]["type"] == "compaction"
        assert result[1]["role"] == "user"

    def test_new_turns_follow_the_item(self):
        # Anything before the item is outside the compacted history.
        turns = [
            {"role": "user", "content": "a"},
            {"role": "assistant", "content": "b"},
        ]
        result = build_compacted_input(_item(), turns)
        assert [entry.get("role") for entry in result[1:]] == ["user", "assistant"]

    def test_no_new_turns(self):
        result = build_compacted_input(_item())
        assert len(result) == 1
        assert result[0]["type"] == "compaction"

    def test_new_turns_are_copied(self):
        turn = {"role": "user", "content": "hi"}
        result = build_compacted_input(_item(), [turn])
        result[1]["content"] = "changed"
        assert turn["content"] == "hi"


class TestCompactionOrdering:
    def test_position_of_last_item(self):
        items = [_item(id="a"), {"role": "user"}, _item(id="b")]
        assert compaction_position(items) == 2

    def test_no_item_returns_none(self):
        assert compaction_position([{"role": "user"}]) is None

    def test_items_before_compaction_are_reported(self):
        items = [{"role": "user", "content": "old"}, _item(), {"role": "user"}]
        assert items_before_compaction(items) == [{"role": "user", "content": "old"}]

    def test_find_all_items(self):
        items = [_item(id="a"), {"role": "user"}, _item(id="b")]
        assert len(find_compaction_items(items)) == 2


class TestStaleResponseError:
    def test_matches_documented_code(self):
        assert is_stale_response_error("previous_response_not_found") is True

    def test_matches_with_400(self):
        assert is_stale_response_error("previous_response_not_found", 400) is True

    def test_other_status_does_not_match(self):
        assert is_stale_response_error("previous_response_not_found", 500) is False

    def test_matches_message_text(self):
        assert is_stale_response_error("Previous response with id 'x' not found") is True

    def test_matches_exception_body(self):
        exc = GrokAPIError(400, '{"code": "previous_response_not_found"}', "https://x")
        assert is_stale_response_error(exc, exc.status) is True

    def test_unrelated_error_does_not_match(self):
        assert is_stale_response_error("rate limit exceeded", 429) is False

    def test_documented_code_constant(self):
        assert STALE_RESPONSE_ERROR == "previous_response_not_found"


class TestRecovery:
    def test_drops_previous_response_id(self):
        payload = {"model": "grok-4.7", "previous_response_id": "resp_1", "input": "hi"}
        recovered = recovery_payload(payload, [{"role": "user", "content": "full"}])
        assert "previous_response_id" not in recovered

    def test_carries_full_history(self):
        history = [{"role": "user", "content": "full"}]
        recovered = recovery_payload({"previous_response_id": "r"}, history)
        assert recovered["input"] == history

    def test_keeps_other_fields(self):
        recovered = recovery_payload(
            {"model": "grok-4.7", "previous_response_id": "r", "store": True}, []
        )
        assert recovered["model"] == "grok-4.7"
        assert recovered["store"] is True


class TestContinuationPolicy:
    def test_allowed_when_store_true(self):
        policy = continuation_policy(store=True, has_previous_response_id=True)
        assert policy.allowed is True

    def test_suppressed_when_store_false_on_http(self):
        # No socket means no connection-local cache to continue from.
        policy = continuation_policy(store=False, has_previous_response_id=True)
        assert policy.allowed is False
        assert "store=false" in policy.reason

    def test_allowed_when_store_false_but_socket_owned(self):
        policy = continuation_policy(
            store=False, has_previous_response_id=True, owns_websocket=True
        )
        assert policy.allowed is True

    def test_suppressed_without_an_id(self):
        policy = continuation_policy(store=True, has_previous_response_id=False)
        assert policy.allowed is False

    def test_suppressed_for_image_input(self):
        policy = continuation_policy(
            store=True, has_previous_response_id=True, has_image_input=True
        )
        assert policy.allowed is False
        assert "image" in policy.reason

    def test_suppressed_when_disabled(self):
        policy = continuation_policy(
            store=True, has_previous_response_id=True, enabled=False
        )
        assert policy.allowed is False
