"""The catalogue of an Arbora version is published once, as a release asset (SITE-FRONT-R020)."""

from __future__ import annotations

import re
from pathlib import Path

WORKFLOW = (
    Path(__file__).resolve().parents[1] / ".github/workflows/catalogue-release.yml"
)


# spec: SITE-FRONT-R020
def test_the_release_catalogue_is_strict_immutable_and_takes_inputs_only_through_the_environment():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert re.search(r"(?m)^on:\n  workflow_dispatch:\n", text)
    assert "push:" not in text and "schedule:" not in text
    assert "arbora_version:" in text and "arbora_ref:" in text
    run_blocks = "".join(re.findall(r"(?s)run: \|\n(.*?)(?=\n      - name:|\Z)", text))
    assert "${{ inputs." not in run_blocks and "${{" not in run_blocks
    assert "--only-verified" not in text and "--catalogue-out" in text
    check = text.index("is already published and is never replaced")
    assert check < text.index("gh release create")
    assert "--clobber" not in text and "gh release edit" not in text
    assert "contents: write" in text
