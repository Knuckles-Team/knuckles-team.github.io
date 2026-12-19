"""The Canopy map draws from the design language v2 tokens, not the pinned package palette (SITE-FRONT-R047)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import canopy_pages
import canopy_palette


@pytest.mark.spec("SITE-FRONT-R047")
def test_every_value_is_a_v2_token_or_a_mix_of_two_and_both_themes_differ() -> None:
    both = canopy_palette.blocks()
    light = canopy_palette.palette(both["light"], False)
    dark = canopy_palette.palette(both["dark"], True)
    assert set(light) == set(dark) and len(light) > 70
    assert (
        light["--bg"] == both["light"]["surf-0"]
        and dark["--bg"] == both["dark"]["surf-0"]
    )
    assert light["--accent"] == both["light"]["lagoon-ink"]
    assert (
        light["--l-entry"] == both["light"]["series-1"]
        and dark["--l-entry"] == both["dark"]["series-1"]
    )
    assert light["--bg"] != dark["--bg"] and light["--fg"] != dark["--fg"]


@pytest.mark.spec("SITE-FRONT-R047")
def test_the_page_carries_the_computed_palette_after_the_explorer_block() -> None:
    page = canopy_pages.inject_bar(
        '<html><head></head><body><style>:root{--bg:#6b7a5a}</style><div class="app"></div>'
    )
    assert (
        page.index(":root{--bg:#6b7a5a}")
        < page.index('id="canopy-palette"')
        < page.index('class="canopy-bar"')
    )
    style = re.search(
        r'<style id="canopy-palette">(.*?)</style>', page, re.DOTALL
    ).group(1)
    assert ':root[data-theme="dark"]' in style and "prefers-color-scheme:dark" in style
