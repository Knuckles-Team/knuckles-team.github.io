"""One shell on every tab, tab transitions, no footer, design language v2 on every page (SITE-FRONT-R034 to R041)."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import architecture_shell
import build_site

PIPELINES = Path(os.environ.get("PIPELINES_ROOT", ROOT.parent / "generator"))
needs_pipelines = pytest.mark.skipif(
    not (PIPELINES / "scripts/site_shell.py").is_file(),
    reason="PIPELINES_ROOT is not a pipelines checkout",
)

EXPLORER_HEADER = (
    '<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="/assets/shell/shell.css"></head><body>'
    '<header class="sx-header sx-wide" data-sx-header><div class="sx-inner"><nav class="sx-nav">'
    '<a class="sx-link" href="/architecture/" aria-current="page">Canopy</a></nav></div></header><main>app</main></body></html>'
)
SHELL_CSS = (ROOT / "site/assets/shell-v2.css").read_text(encoding="utf-8")
MOTION_CSS = (ROOT / "site/assets/motion.css").read_text(encoding="utf-8")


@pytest.mark.spec("SITE-FRONT-R034")
def test_the_explorer_header_is_made_identical_to_the_hub_header():
    page = architecture_shell.apply(EXPLORER_HEADER)
    assert "sx-wide" not in page
    assert page.count("data-sx-header") == 1
    for name in build_site.V2_FILES:
        if name != "pages-v2.css":
            assert f"/assets/{name}" in page
    assert "hub.css" not in page
    assert architecture_shell.apply(page) == page  # idempotent
    with pytest.raises(architecture_shell.ShellDrift, match="SHELL_DRIFT"):
        architecture_shell.apply(
            "<html><head></head><body><main>no header</main></body></html>"
        )


def test_one_geometry_for_the_header_on_every_page():
    # the wide variant has the same box as the default, and the tools sit at a fixed size
    assert re.search(r"\.sx-header\.sx-wide \.sx-inner", SHELL_CSS)
    assert (
        "max-width: var(--sx-max)" in SHELL_CSS
        and "height: var(--sx-height)" in SHELL_CSS
    )
    assert "width: 232px" in SHELL_CSS  # the search box has one size


@pytest.mark.spec("SITE-FRONT-R035")
def test_tab_changes_use_a_view_transition_and_reduced_motion_removes_movement():
    assert "@view-transition { navigation: auto; }" in SHELL_CSS
    assert (
        "::view-transition-old(root)" in SHELL_CSS
        and "::view-transition-new(root)" in SHELL_CSS
    )
    assert (
        "view-transition-name: sx-header" in SHELL_CSS
        and "view-transition-name: sx-tab" in SHELL_CSS
    )
    reduced = SHELL_CSS[SHELL_CSS.index("@media (prefers-reduced-motion: reduce)") :]
    assert "::view-transition-new(*)" in reduced and "animation: none" in reduced


def test_the_shared_footer_is_not_rendered_and_no_bottom_area_is_added():
    assert ".sx-footer { display: none !important; }" in SHELL_CSS
    assert "footer_html" not in (ROOT / "scripts/build_site.py").read_text(
        encoding="utf-8"
    )


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R040")
def test_every_built_page_links_the_v2_files_in_order(tmp_path, monkeypatch):
    monkeypatch.setattr(
        build_site, "_tokens", lambda pipelines: ":root{--background:#eee}"
    )
    build_site.build(
        PIPELINES,
        tmp_path,
        base="https://example.test",
        offline=True,
        status=None,
        usecases=None,
        videos=None,
    )
    pages = [p for p in tmp_path.rglob("*.html")]
    assert pages
    order = ["tokens-v2.css", "shell-v2.css", "motion.css", "motion.js"]
    for page in pages:
        text = page.read_text(encoding="utf-8")
        positions = [text.find(f"/assets/{name}") for name in order]
        assert all(p > -1 for p in positions), page
        assert positions == sorted(positions), page
        assert "<footer" not in text, page
        assert text.count("data-sx-header") == 1, page
    for name in (
        "tokens-v2.css",
        "shell-v2.css",
        "pages-v2.css",
        "motion.css",
        "motion.js",
    ):
        assert (tmp_path / "assets" / name).is_file()


def test_no_page_style_declares_a_raw_colour():
    raw = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(")
    for name in ("shell-v2.css", "pages-v2.css", "motion.css", "hub.css"):
        text = re.sub(
            r"/\*.*?\*/",
            "",
            (ROOT / "site/assets" / name).read_text(encoding="utf-8"),
            flags=re.S,
        )
        # white sheen on a hover highlight is the one allowed literal
        text = text.replace("rgb(255 255 255 / 34%)", "")
        assert not raw.findall(text), (name, raw.findall(text)[:3])


@pytest.mark.spec("SITE-FRONT-R041")
def test_the_layout_check_is_a_manual_check_and_is_not_run_by_ci():
    script = ROOT / "scripts/check_layout.py"
    assert script.is_file()
    for workflow in (ROOT / ".github/workflows").glob("*.yml"):
        assert "check_layout" not in workflow.read_text(encoding="utf-8")
