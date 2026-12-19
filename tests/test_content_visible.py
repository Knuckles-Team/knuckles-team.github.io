"""Content is never hidden by default: every tab shows its cards with scripts off and with scripts on, at three widths
and in both themes, on the built tree that the Pages job uploads (SITE-FRONT-R045)."""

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

PAGES = (
    "/",
    "/use/",
    "/build/",
    "/connectors/",
    "/agents/",
    "/architecture/program/",
    "/architecture/metrics/",
)
CHECK = """() => {
  const effective = (el) => { let o = 1; for (let e = el; e; e = e.parentElement) {
    const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden') return 0; o *= parseFloat(s.opacity); } return o; };
  const seen = new Set(), hidden = [];
  for (const root of document.querySelectorAll('main [data-motion], [data-motion]')) {
    for (const el of [root, ...root.children]) {
      if (seen.has(el) || el.hidden || el.closest('[hidden]')) continue;
      seen.add(el);
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if (effective(el) < 0.99) hidden.push((el.tagName + '.' + el.className).slice(0, 60));
    }
  }
  return {checked: seen.size, hidden: hidden.slice(0, 5), count: hidden.length};
}"""


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:  # pragma: no cover - silence
        pass


@pytest.fixture(scope="module")
def served(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("visible")
    mp = pytest.MonkeyPatch()
    try:
        out = base._site(tmp, mp)
    finally:
        mp.undo()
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


@base.needs_pipelines
@pytest.mark.browser
@pytest.mark.spec("SITE-FRONT-R045")
@pytest.mark.parametrize("scripts", [False, True], ids=["no-js", "js"])
@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("width", [390, 900, 1920])
def test_every_tab_shows_its_cards_with_and_without_scripts(
    served, width: int, theme: str, scripts: bool
) -> None:
    browser, url = served
    ctx = browser.new_context(
        viewport={"width": width, "height": 900},
        color_scheme=theme,
        java_script_enabled=scripts,
    )
    if scripts:
        ctx.add_init_script(
            f"try{{localStorage.setItem('sx-theme','{theme}')}}catch(e){{}}"
        )
    for path in PAGES:
        page = ctx.new_page()
        resp = page.goto(url + path, wait_until="load")
        assert resp.status == 200, path
        if scripts:
            page.wait_for_timeout(500)
            height = page.evaluate("document.documentElement.scrollHeight")
            for y in range(0, height, 600):
                page.evaluate(f"window.scrollTo(0,{y})")
                page.wait_for_timeout(40)
            page.wait_for_timeout(800)
        state = page.evaluate(CHECK)
        assert state["count"] == 0, (path, width, theme, scripts, state)
        page.close()
    ctx.close()


@base.needs_pipelines
@pytest.mark.browser
@pytest.mark.spec("SITE-FRONT-R045")
def test_a_tall_section_is_visible_at_load_though_it_can_never_be_a_tenth_on_screen(
    served,
) -> None:
    browser, url = served
    page = browser.new_page(viewport={"width": 900, "height": 700})
    page.goto(url + "/connectors/", wait_until="load")
    page.wait_for_timeout(700)
    shown = page.evaluate(
        "()=>{const s=document.querySelector('#search');const r=s.getBoundingClientRect();"
        "return {h:r.height,op:getComputedStyle(s).opacity,vh:innerHeight}}"
    )
    assert shown["h"] > shown["vh"] and float(shown["op"]) >= 0.99
