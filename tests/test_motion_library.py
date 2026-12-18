"""The motion library: a small API, progressive enhancement and reduced motion (SITE-FRONT-R037)."""

from __future__ import annotations

import pytest

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site/assets/motion.js").read_text(encoding="utf-8")
CSS = (ROOT / "site/assets/motion.css").read_text(encoding="utf-8")


@pytest.mark.spec("SITE-FRONT-R037")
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


@pytest.mark.spec("SITE-FRONT-R043")
def test_the_signature_moments_hold_their_budgets():
    tokens = (ROOT / "site/assets/tokens-v2.css").read_text(encoding="utf-8")
    shell = (ROOT / "site/assets/shell-v2.css").read_text(encoding="utf-8")

    def token(name: str) -> int:
        return int(re.search(rf"--{name}:(\d+)ms", tokens).group(1))

    assert (
        token("dur-base") == 260
        and token("dur-slow") == 480
        and token("dur-draw") == 900
    )
    assert token("dur-fast") == 160 and token("stagger") == 50
    assert (
        "animation: sx-out var(--dur-base)" in shell
        and "animation: sx-in var(--dur-slow)" in shell
    )  # moment 2
    assert (
        "view-transition-group(sx-tab) { animation-duration: var(--dur-fast)" in shell
    )  # moment 6
    assert shell.count("300ms") >= 2  # moment 7
    assert "--dur-count, 600ms" in CSS  # moment 5
    assert "MAX_ANIMATED = 24" in JS  # moment 3
    assert "transition: opacity var(--dur-base)" in CSS  # moment 3: 260 ms per item
    assert "transition: stroke-dashoffset var(--dur-draw)" in CSS  # moment 4
