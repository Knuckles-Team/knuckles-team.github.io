"""The motion library: a small API, progressive enhancement and reduced motion (SITE-FRONT-R037)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site/assets/motion.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/assets/motion.css").read_text(encoding="utf-8")


def test_the_api_is_small_marks_are_progressive_and_reduced_motion_is_honoured():
    for name in ("reveal", "stagger", "draw", "count", "transition", "init"):
        assert re.search(rf"\b{name}: function", JS), name
    assert "prefers-reduced-motion: reduce" in JS
    assert len(JS.encode()) < 6000  # no dependency and nothing heavy
    # every hidden state exists only under html.mo, which is set only when motion is allowed
    for selector, body in re.findall(
        r"([^{}]+)\{([^{}]*)\}", re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    ):
        if (
            "opacity: 0;" in body
            or "stroke-dashoffset: 1;" in body
            or "translate3d" in body
        ):
            assert ".mo " in selector or "@keyframes" in selector, selector
    for selector in re.findall(r"^([^{\n]*\[data-motion[^{]*)\{", CSS, flags=re.M):
        assert ".mo " in selector, selector
    # only compositor-friendly or registered properties move
    for banned in ("width:", "height:", "top:", "left:", "margin"):
        for line in CSS.splitlines():
            if "transition:" in line:
                assert banned not in line.split("transition:")[1], line
    assert "@property --n" in CSS


def test_the_gate_sets_motion_only_when_allowed_and_clears_itself_without_the_script():
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import build_site

    gate = build_site.MOTION_GATE
    assert "prefers-reduced-motion: reduce" in gate and "classList.add('mo')" in gate
    assert "__moReady" in gate and "classList.remove('mo')" in gate
    assert "window.__moReady = true" in JS
