"""The Canopy bar, tiles and program table in a real browser (SITE-FRONT-R062, SITE-FRONT-R064)."""

from __future__ import annotations

import functools
import http.server
import os
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_canopy_pages as base

sync_api = pytest.importorskip("playwright.sync_api")

needs = base.needs_pipelines


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:  # pragma: no cover - silence
        pass


@pytest.fixture
def served(tmp_path: Path, monkeypatch):
    out = base._site(tmp_path, monkeypatch)
    srv = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(_Quiet, directory=str(out))
    )
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_api.sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get("CANOPY_CHROMIUM") or None
        )
        yield browser, f"http://127.0.0.1:{srv.server_address[1]}"
        browser.close()
    srv.shutdown()


def _open(browser, url: str, width: int):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.goto(url, wait_until="load")
    return page


@needs
@pytest.mark.spec("SITE-FRONT-R062")
@pytest.mark.parametrize(
    "path", ["/architecture/program/", "/architecture/tour/", "/architecture/open/"]
)
def test_the_bar_shows_all_seven_views_at_1280_and_scrolls_with_a_fade_on_a_phone(
    served, path: str
) -> None:
    browser, url = served
    for width in (1280, 1920):
        page = _open(browser, url + path, width)
        box = page.evaluate(
            "()=>{const u=document.querySelector('.canopy-bar ul');"
            "const last=[...u.querySelectorAll('a')].pop().getBoundingClientRect();"
            "return {n:u.querySelectorAll('a').length,sw:u.scrollWidth,cw:u.clientWidth,right:last.right,w:innerWidth}}"
        )
        assert box["n"] == 7
        assert box["sw"] <= box["cw"] + 1, box
        assert box["right"] <= box["w"], box
    phone = _open(browser, url + path, 390)
    state = phone.evaluate(
        "()=>{const u=document.querySelector('.canopy-bar ul');"
        "return {sw:u.scrollWidth,cw:u.clientWidth,mask:getComputedStyle(u).maskImage||getComputedStyle(u).webkitMaskImage,"
        "page:document.documentElement.scrollWidth}}"
    )
    assert state["sw"] > state["cw"]
    assert "gradient" in state["mask"]
    assert state["page"] <= 391


@needs
@pytest.mark.spec("SITE-FRONT-R064")
def test_the_four_tiles_share_a_row_from_1280_and_form_two_by_two_on_a_phone(
    served,
) -> None:
    browser, url = served
    wide = _open(browser, url + "/architecture/program/", 1280)
    tops = wide.evaluate(
        "()=>[...document.querySelectorAll('.canopy-tile')].map(t=>Math.round(t.getBoundingClientRect().top))"
    )
    assert len(tops) == 4 and len(set(tops)) == 1
    phone = _open(browser, url + "/architecture/program/", 390)
    tops = phone.evaluate(
        "()=>[...document.querySelectorAll('.canopy-tile')].map(t=>Math.round(t.getBoundingClientRect().top))"
    )
    assert len(set(tops)) == 2


@needs
@pytest.mark.spec("SITE-FRONT-R064")
def test_the_program_table_is_whole_without_scripts_then_sorts_filters_and_shortens_on_a_phone(
    served,
) -> None:
    browser, url = served
    plain = browser.new_context(java_script_enabled=False).new_page()
    plain.goto(url + "/architecture/program/")
    total = plain.locator("#program-table tbody tr").count()
    assert total == plain.locator("#program-table tbody tr:visible").count() > 0
    page = _open(browser, url + "/architecture/program/", 1280)
    page.fill(".canopy-tools input", "alpha")
    assert page.locator("#program-table tbody tr:visible").count() == 1
    page.fill(".canopy-tools input", "")
    page.select_option(".canopy-tools select", "connector")
    kinds = page.evaluate(
        "()=>[...document.querySelectorAll('#program-table tbody tr')].filter(r=>!r.hidden).map(r=>r.dataset.kind)"
    )
    assert kinds and set(kinds) == {"connector"}
    page.select_option(".canopy-tools select", "all")
    page.click("th:nth-child(3) .canopy-sort")
    page.click("th:nth-child(3) .canopy-sort")
    values = page.evaluate(
        "()=>[...document.querySelectorAll('#program-table tbody tr')].map(r=>+r.cells[2].dataset.v)"
    )
    assert values == sorted(values, reverse=True)
    phone = _open(browser, url + "/architecture/program/", 390)
    assert phone.locator(".canopy-tools button").is_visible()
    assert phone.locator("#program-table tbody tr:visible").count() <= total
