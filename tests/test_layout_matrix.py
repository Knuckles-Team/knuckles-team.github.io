"""The two tabs hold their layout on every screen shape (SITE-FRONT-R024, R026)."""

from __future__ import annotations

import functools
import http.server
import os
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site

PIPELINES = Path(os.environ.get("PIPELINES_ROOT", ROOT.parent / "generator"))
MATRIX = [
    (1280, 800),
    (1366, 768),
    (1440, 900),
    (1920, 1080),
    (1024, 768),
    (768, 1024),
    (390, 844),
]
CHECK = """() => {
  const doc = document.documentElement, bad = [];
  if (doc.scrollWidth > innerWidth + 1) bad.push('horizontal scroll ' + doc.scrollWidth + '>' + innerWidth);
  for (const el of document.querySelectorAll('.cat-card, .hub-agent')) {
    const r = el.getBoundingClientRect();
    if (r.right > innerWidth + 1 || r.left < -1) bad.push('clipped ' + (el.textContent || '').slice(0, 30));
  }
  for (const el of document.querySelectorAll('.cat-card__name, .hub-agent__name, .hub-chip')) {
    const r = el.getBoundingClientRect();
    if (r.width && r.height < 43.5) bad.push('small target ' + (el.textContent || '').slice(0, 30) + ' ' + r.height);
  }
  const h = document.querySelector('main h1, h1'), card = document.querySelector('.cat-card:not([hidden]), .hub-agent');
  const first = card ? card.getBoundingClientRect() : null;
  if (!h || (first && first.top > innerHeight)) bad.push('first heading and row not in the first screen');
  return bad;
}"""


def _browser(p):
    for path in sorted(
        Path.home().glob(
            ".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
        )
    ):
        return p.chromium.launch(executable_path=str(path))
    return p.chromium.launch()


@pytest.mark.spec("SITE-FRONT-R024")
@pytest.mark.spec("SITE-FRONT-R026")
def test_both_tabs_have_no_overflow_clip_or_small_target_in_the_viewport_matrix(
    tmp_path: Path, monkeypatch
) -> None:
    sync_api = pytest.importorskip("playwright.sync_api")
    if not (PIPELINES / "scripts/site_shell.py").is_file():
        pytest.skip("PIPELINES_ROOT is not a pipelines checkout")
    css = PIPELINES / "scripts/pages_tokens.py"
    assert css.is_file()
    monkeypatch.setattr(
        build_site,
        "_tokens",
        lambda pipelines: (
            ":root{--background:#fff;--foreground:#111;--card:#fff;--border:#ccc;--primary:#123;--primary-foreground:#fff}"
        ),
    )
    build_site.build(
        PIPELINES,
        tmp_path,
        base="http://localhost:9",
        offline=True,
        status=None,
        usecases=None,
        videos=None,
    )

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args) -> None:
            pass

    handler = functools.partial(Quiet, directory=str(tmp_path))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    problems: list[str] = []
    try:
        with sync_api.sync_playwright() as p:
            try:
                browser = _browser(p)
            except sync_api.Error as err:  # no browser installed
                pytest.skip(f"no browser: {err}")
            for w, h in MATRIX:
                page = browser.new_page(viewport={"width": w, "height": h})
                for path in ("/connectors/", "/agents/"):
                    page.goto(base + path)
                    problems += [f"{path} {w}x{h}: {b}" for b in page.evaluate(CHECK)]
                page.close()
            browser.close()
    finally:
        server.shutdown()
    assert sorted(set(problems)) == []
