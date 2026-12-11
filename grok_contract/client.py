"""A dependency-free xAI Grok client that applies the contract before sending.

The point of this module is not to wrap HTTP. It is to make the difference
between "the request xAI accepts" and "the request a portable config produces"
explicit and testable, so a caller cannot accidentally send an OpenAI-shaped
body to an xAI endpoint.

Standard library only: ``urllib`` for transport, so the package runs after a
plain ``git clone`` with no install step.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Iterator

from .capabilities import supports_reasoning_effort
from .compaction import is_compaction_item, validate_compaction_item
from .continuation import is_stale_response_error, recovery_payload
from .errors import GrokAPIError, GrokContractError
from .image import build_image_payload, endpoint_for
from .include import normalize_include_values
from .models import XAI_BASE_URL, XAI_DEFAULT_TIMEOUT_SECONDS
from .reasoning import (
    drop_unsupported_reasoning_effort,
    should_request_encrypted_reasoning,
    validate_reasoning_request,
)
from .schema import prepare_schema, supports_structured_output_with_tools, validate_supported
from .service_tier import apply_service_tier

__all__ = ["GrokAPIError", "GrokClient", "build_responses_payload"]


def build_responses_payload(
    model: str,
    input_items: str | list[dict[str, Any]],
    *,
    instructions: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    schema: dict[str, Any] | None = None,
    reasoning_effort: str | None = None,
    include: Any = None,
    store: bool | None = None,
    service_tier: str | None = None,
    max_turns: int | None = None,
    prompt_cache_key: str | None = None,
    encrypted_reasoning: bool = False,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a Responses API body that xAI will accept for this model.

    Applies, in order: schema normalization, include alias translation,
    reasoning-effort removal where unsupported, and sampling validation.
    """
    payload: dict[str, Any] = {"model": model, "input": input_items}

    # A compaction item is opaque and is passed through, but a malformed one is
    # rejected here rather than at the provider: encrypted_content is required
    # and must never be reconstructed.
    if isinstance(input_items, list):
        for item in input_items:
            if is_compaction_item(item):
                validate_compaction_item(item)

    if instructions:
        payload["instructions"] = instructions

    if tools:
        payload["tools"] = tools

    if schema is not None:
        prepared = prepare_schema(schema)
        validate_supported(prepared)
        if tools and not supports_structured_output_with_tools(model):
            raise GrokContractError(
                f"{model} does not accept structured output together with tools. "
                "Use a model in STRUCTURED_OUTPUT_TOOL_MODELS or drop one of them."
            )
        payload["text"] = {"format": {"type": "json_schema", "schema": prepared}}

    if reasoning_effort is not None:
        payload["reasoning"] = {"effort": reasoning_effort}

    normalized_include = normalize_include_values(include)
    # grok-4.7 returns encrypted reasoning unconditionally, so an include entry
    # for it would be a no-op; the other Grok 4 reasoning models need it.
    if should_request_encrypted_reasoning(model, encrypted_reasoning):
        if "reasoning.encrypted_content" not in normalized_include:
            normalized_include.append("reasoning.encrypted_content")
    if normalized_include:
        payload["include"] = normalized_include

    if store is not None:
        payload["store"] = bool(store)
    if max_turns is not None:
        payload["max_turns"] = int(max_turns)
    if prompt_cache_key:
        payload["prompt_cache_key"] = prompt_cache_key

    # xAI Priority Processing: "default" is identical to omitting the field, so
    # only "priority" is ever sent. Sending "default" is noise, not a request.
    apply_service_tier(payload, service_tier)

    if extra:
        payload.update(extra)

    # Remove effort on models that reject it before validating the rest, so a
    # caller passing a global default does not fail on an unrelated model.
    if not supports_reasoning_effort(model):
        drop_unsupported_reasoning_effort(payload)

    return validate_reasoning_request(model, payload)


class GrokClient:
    """Minimal synchronous xAI client with contract enforcement."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = XAI_BASE_URL,
        timeout: float = XAI_DEFAULT_TIMEOUT_SECONDS,
    ):
        resolved = api_key or os.environ.get("XAI_API_KEY")
        if not resolved:
            raise GrokContractError("xAI API key is required (pass api_key or set XAI_API_KEY)")
        self.api_key = resolved
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    # -- transport -----------------------------------------------------
    def _request(self, method: str, path: str, body: dict[str, Any] | None) -> Any:
        url = f"{self.base_url}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Authorization", f"Bearer {self.api_key}")
        request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise GrokAPIError(exc.code, exc.read().decode("utf-8", "replace"), url) from exc
        return json.loads(raw) if raw else {}

    def _stream(self, path: str, body: dict[str, Any]) -> Iterator[dict[str, Any]]:
        url = f"{self.base_url}{path}"
        data = json.dumps(body).encode("utf-8")
        request = urllib.request.Request(url, data=data, method="POST")
        request.add_header("Authorization", f"Bearer {self.api_key}")
        request.add_header("Content-Type", "application/json")
        request.add_header("Accept", "text/event-stream")
        try:
            response = urllib.request.urlopen(request, timeout=self.timeout)
        except urllib.error.HTTPError as exc:
            raise GrokAPIError(exc.code, exc.read().decode("utf-8", "replace"), url) from exc

        with response:
            for raw_line in response:
                line = raw_line.decode("utf-8", "replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                chunk = line[len("data:") :].strip()
                if not chunk or chunk == "[DONE]":
                    continue
                yield json.loads(chunk)

    # -- public surface ------------------------------------------------
    def create_response(
        self,
        *,
        previous_response_id: str | None = None,
        full_history: list[dict[str, Any]] | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Send a Responses request. Accepts the same kwargs as the payload builder.

        When ``previous_response_id`` is given and xAI reports it stale
        (``previous_response_not_found``), the request is retried once with the
        full history and no id. That is the only retry that can succeed: the
        referenced response is gone, so repeating the id fails identically.
        ``full_history`` is required for that recovery to be possible.
        """
        model = kwargs.pop("model")
        payload = build_responses_payload(model, **kwargs)
        if previous_response_id:
            payload["previous_response_id"] = previous_response_id

        try:
            return self._request("POST", "/responses", payload)
        except GrokAPIError as exc:
            if not previous_response_id or full_history is None:
                raise
            if not is_stale_response_error(exc, exc.status):
                raise
            return self._request(
                "POST", "/responses", recovery_payload(payload, full_history)
            )

    def stream_response(self, **kwargs: Any) -> Iterator[dict[str, Any]]:
        """Stream a Responses request as parsed SSE events."""
        model = kwargs.pop("model")
        payload = build_responses_payload(model, **kwargs)
        payload["stream"] = True
        return self._stream("/responses", payload)

    def generate_image(self, model: str, prompt: str, **kwargs: Any) -> dict[str, Any]:
        """Generate or edit images through the xAI image endpoint."""
        payload = build_image_payload(model, prompt, **kwargs)
        return self._request("POST", endpoint_for(payload), payload)
