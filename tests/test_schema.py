"""Tests for structured-output schema normalization.

The failure these prevent: a schema authored against standard JSON Schema is
sent to xAI, rejected with a 400 that names no field, and the caller has no
idea which keyword caused it. Or worse, the keyword is dropped and the caller
believes a length constraint was enforced.
"""

from __future__ import annotations

import pytest

from grok_contract import (
    GrokContractError,
    find_unsupported,
    prepare_schema,
    strip_json_schema_defaults,
    strip_unsupported,
    supports_structured_output_with_tools,
    validate_supported,
)


class TestStripDefaults:
    def test_removes_default_but_keeps_type(self):
        schema = {"type": "string", "default": "hello"}
        assert strip_json_schema_defaults(schema) == {"type": "string"}

    def test_removes_nested_defaults(self):
        schema = {
            "type": "object",
            "properties": {"name": {"type": "string", "default": "x"}},
        }
        result = strip_json_schema_defaults(schema)
        assert "default" not in result["properties"]["name"]

    def test_removes_defaults_inside_lists(self):
        schema = {"anyOf": [{"type": "string", "default": "a"}, {"type": "null"}]}
        result = strip_json_schema_defaults(schema)
        assert "default" not in result["anyOf"][0]

    def test_does_not_mutate_input(self):
        schema = {"type": "string", "default": "hello"}
        strip_json_schema_defaults(schema)
        assert schema["default"] == "hello"


class TestStripUnsupported:
    def test_removes_length_constraints(self):
        schema = {"type": "string", "minLength": 1, "maxLength": 10}
        assert strip_unsupported(schema) == {"type": "string"}

    def test_removes_array_constraints(self):
        schema = {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": 5}
        assert strip_unsupported(schema) == {"type": "array", "items": {"type": "string"}}

    def test_removes_allOf(self):
        schema = {"allOf": [{"type": "string"}]}
        assert strip_unsupported(schema) == {}

    def test_keeps_supported_keywords(self):
        schema = {
            "type": "object",
            "properties": {"a": {"type": "string", "enum": ["x", "y"]}},
            "required": ["a"],
            "additionalProperties": False,
        }
        assert strip_unsupported(schema) == schema

    def test_recurses_into_nested_properties(self):
        schema = {
            "type": "object",
            "properties": {"tags": {"type": "array", "minItems": 2}},
        }
        result = strip_unsupported(schema)
        assert "minItems" not in result["properties"]["tags"]


class TestFindUnsupported:
    def test_reports_path(self):
        schema = {"type": "object", "properties": {"a": {"type": "string", "maxLength": 3}}}
        found = find_unsupported(schema)
        assert any("maxLength" in path for path in found)

    def test_clean_schema_reports_nothing(self):
        assert find_unsupported({"type": "string"}) == []


class TestPrepareSchema:
    def test_none_becomes_open_object(self):
        # xAI requires a schema whenever structured output is requested, so an
        # absent schema must not be omitted from the body.
        assert prepare_schema(None) == {"type": "object", "properties": {}}

    def test_applies_both_normalizations(self):
        schema = {"type": "string", "minLength": 1, "default": "x"}
        assert prepare_schema(schema) == {"type": "string"}

    def test_does_not_mutate_input(self):
        schema = {"type": "string", "minLength": 1}
        prepare_schema(schema)
        assert schema["minLength"] == 1


class TestValidateSupported:
    def test_clean_schema_passes(self):
        validate_supported({"type": "object", "properties": {}})

    def test_dirty_schema_raises_with_keyword_name(self):
        with pytest.raises(GrokContractError, match="minLength"):
            validate_supported({"type": "string", "minLength": 1})


class TestStructuredOutputWithTools:
    def test_supported_models(self):
        for model in ("grok-4.7", "grok-4.6", "grok-4.5", "grok-4.3", "grok-build-0.1"):
            assert supports_structured_output_with_tools(model) is True

    def test_image_model_does_not_support_it(self):
        assert supports_structured_output_with_tools("grok-imagine-image-2.0") is False
