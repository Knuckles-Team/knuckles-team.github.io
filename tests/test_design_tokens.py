"""Design language v2 tokens and their contrast (SITE-FRONT-R032, SITE-FRONT-R033)."""

from __future__ import annotations

import pytest

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_contrast

CSS = (ROOT / "site/assets/tokens-v2.css").read_text(encoding="utf-8")
HUES = ("glacier", "lagoon", "jungle", "mango", "dragon", "passion", "berry")


def _decls(body: str) -> dict[str, str]:
    return dict(re.findall(r"--([\w-]+):([^;]+);", body))


def _blocks() -> dict[str, dict[str, str]]:
    bare = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    light = re.search(r"(?m)^:root\{([^{}]*)\}", bare)
    dark = re.search(r'(?m)^:root\[data-theme="dark"\][^{]*\{([^{}]*)\}', bare)
    system = re.search(
        r"@media \(prefers-color-scheme:dark\)\{\s*:root:not\(\[data-theme=light\]\)\{([^{}]*)\}",
        bare,
    )
    assert light and dark and system
    return {
        "light": _decls(light.group(1)),
        "dark": _decls(dark.group(1)),
        "system": _decls(system.group(1)),
    }


@pytest.mark.spec("SITE-FRONT-R032")
def test_light_and_dark_declare_the_same_roles_and_the_system_block_matches_the_explicit_one():
    blocks = _blocks()
    assert set(blocks["light"]) == set(blocks["dark"])
    assert blocks["dark"] == blocks["system"]
    for hue in HUES:
        for part in ("solid", "on", "ink", "vivid", "soft", "soft-ink"):
            assert f"{hue}-{part}" in blocks["light"]
    for needed in (
        "surf-0",
        "ink-1",
        "series-7",
        "grad-ocean",
        "aurora",
        "elev-4",
        "ok-solid",
        "cat-media-ink",
        "grp-platform-soft",
    ):
        assert needed in blocks["light"], needed
    # the scales and motion tokens do not change with the theme
    for needed in (
        "r-lg",
        "s-10",
        "t-display",
        "w-content",
        "dur-draw",
        "ease-out",
        "stagger",
    ):
        assert re.search(rf"--{needed}:", CSS), needed
    assert len(HUES) >= 5


def test_green_is_one_biome_among_several():
    light = _blocks()["light"]
    assert light["primary"].startswith("var(--glacier")
    solids = {light[f"{h}-solid"] for h in HUES}
    assert len(solids) == len(HUES)


@pytest.mark.spec("SITE-FRONT-R033")
def test_every_declared_pair_meets_aa_in_light_and_dark():
    assert check_contrast.check() == []


def test_the_checker_refuses_a_failing_pair():
    bad = CSS.replace("--ink-3:#496468", "--ink-3:#9fb5b7", 1)
    problems = check_contrast.check(bad)
    assert problems and all(p.startswith("CONTRAST_UNSOUND") for p in problems)
    assert any("ink-3" in p and "light" in p for p in problems)


def test_the_design_document_names_every_token_family():
    text = (ROOT / "site/assets/DESIGN.md").read_text(encoding="utf-8")
    for word in (
        "glacier",
        "lagoon",
        "jungle",
        "mango",
        "dragonfruit",
        "passionfruit",
        "berry",
        "--elev-",
        "--dur-",
        "--series-",
        "--content",
    ):
        assert word in text, word
