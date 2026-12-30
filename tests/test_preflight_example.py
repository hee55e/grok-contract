"""Keep the offline transcript in sync with the documented command."""

import subprocess
import sys
from pathlib import Path


def test_preflight_transcript():
    root = Path(__file__).resolve().parents[1]
    output = subprocess.check_output(
        [sys.executable, "-m", "examples.preflight"], cwd=root, text=True
    )
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert f"```text\n{output}```" in readme
    assert output.count("blocked: presence_penalty") == 2
