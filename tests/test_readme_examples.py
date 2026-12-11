"""Tests that the published documentation is executable.

Each test states the failure it prevents: a README example that a visitor
copies as their first interaction with the library and that dies with
``TypeError`` before any xAI request is ever built.

The bug this file was written for: the Usage example passed
``presence_penalty`` / ``frequency_penalty`` / ``stop`` as direct keyword
arguments of ``build_responses_payload``. The real signature has no such
parameters -- provider-shaped leftovers travel through ``extra`` -- so the
first code block on the repository page raised ``TypeError``. The suite was
green because no test ever executed the documentation.
"""

from __future__ import annotations

import ast
import inspect
from pathlib import Path

import pytest

from grok_contract import build_responses_payload

README = Path(__file__).resolve().parents[1] / "README.md"


def _readme_text() -> str:
    return README.read_text(encoding="utf-8")


def _python_blocks(text: str) -> list[str]:
    """Return the bodies of fenced ```python blocks, in document order."""
    blocks: list[str] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].strip() == "```python":
            body: list[str] = []
            i += 1
            while i < len(lines) and lines[i].strip() != "```":
                body.append(lines[i])
                i += 1
            blocks.append("\n".join(body))
        i += 1
    return blocks


def _block_after_heading(text: str, heading: str) -> str:
    """Return the first python block following ``heading``."""
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == heading.strip():
            start = index
            break
    if start is None:
        pytest.fail(f"README no longer contains the heading {heading!r}")
    for index in range(start, len(lines)):
        if lines[index].strip() == "```python":
            body: list[str] = []
            cursor = index + 1
            while cursor < len(lines) and lines[cursor].strip() != "```":
                body.append(lines[cursor])
                cursor += 1
            return "\n".join(body)
    pytest.fail(f"no python block follows {heading!r}")


class TestUsageExampleRuns:
    def test_primary_usage_example_executes(self):
        # A visitor's first copy-paste must run. This is the exact block that
        # raised TypeError: unexpected keyword argument 'presence_penalty'.
        block = _block_after_heading(_readme_text(), "### Build a request that xAI accepts")
        namespace: dict[str, object] = {}
        exec(compile(block, "<README usage example>", "exec"), namespace)
        payload = namespace["payload"]
        assert payload["model"] == "grok-4.7"
        assert payload["reasoning"] == {"effort": "high"}
        # The no-op leftovers were dropped, not forwarded.
        for field in ("presence_penalty", "frequency_penalty", "stop"):
            assert field not in payload


class TestDocumentedKeywordArgumentsExist:
    """Every keyword the README passes must be a real parameter."""

    def test_all_readme_keywords_are_accepted(self):
        signature = inspect.signature(build_responses_payload)
        accepted = set(signature.parameters)
        offenders: list[str] = []

        for block in _python_blocks(_readme_text()):
            try:
                tree = ast.parse(block)
            except SyntaxError:
                # A block that is not valid Python is not a call example.
                continue
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                name = getattr(func, "id", None) or getattr(func, "attr", None)
                if name != "build_responses_payload":
                    continue
                for keyword in node.keywords:
                    if keyword.arg is None:  # **kwargs expansion
                        continue
                    if keyword.arg not in accepted:
                        offenders.append(
                            f"line {keyword.value.lineno}: unexpected keyword "
                            f"{keyword.arg!r}"
                        )

        assert not offenders, (
            "README passes keyword arguments that build_responses_payload does "
            "not accept, so the example raises TypeError: " + "; ".join(offenders)
        )

    def test_signature_has_no_sampling_parameters(self):
        # Guards the inverse mistake: re-adding presence_penalty as a real
        # parameter would silently change the documented contract, because a
        # real penalty must raise rather than be forwarded.
        accepted = set(inspect.signature(build_responses_payload).parameters)
        for field in ("presence_penalty", "frequency_penalty", "stop"):
            assert field not in accepted, (
                f"{field} must travel through extra=, not be a named parameter"
            )
