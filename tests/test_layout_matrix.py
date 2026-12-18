"""The two tabs hold their layout on every screen shape (SITE-FRONT-R024, R026)."""

from __future__ import annotations

import functools
import http.server
import json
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
    (2560, 1440),
    (3440, 1440),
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
  if (innerWidth >= 1920) {
    for (const list of document.querySelectorAll('.cat-cards, .hub-agents')) {
      const lefts = new Set([...list.children].filter(c => !c.hidden).map(c => Math.round(c.getBoundingClientRect().left)));
      const n = list.children.length;
      if (n >= 6 && lefts.size < 3) bad.push('narrow list: ' + lefts.size + ' column(s) of ' + n + ' at ' + innerWidth);
    }
  }
  const h = document.querySelector('main h1, h1'), card = document.querySelector('.cat-card:not([hidden]), .hub-agent');
  const first = card ? card.getBoundingClientRect() : null;
  if (!h || (first && first.top > innerHeight)) bad.push('first heading and row not in the first screen');
  return bad;
}"""


OWNERS = (
    "arr-mcp",
    "github-agent",
    "sql-mcp",
    "webarchiver",
    "mealie-mcp",
    "okta-agent",
)
LONG = "Weekly reconciliation steward for every shared household and community library lending record across all branches"


def _agents() -> list[dict]:
    """A populated Agents tab: several owners across categories, built-in agents and a very long title."""
    found = []
    for n, owner in enumerate(OWNERS):
        for k in range(1, 6):
            name = (
                LONG
                if (n, k) == (1, 2)
                else f"{owner.split('-')[0].title()} helper {k}"
            )
            found.append(
                {
                    "ref": f"{owner}/prompts/agent-{k}",
                    "id": f"{owner}/agent-{k}",
                    "owner": owner,
                    "ownerName": owner,
                    "builtin": False,
                    "name": name,
                    "tagline": "",
                    "role_line": f"Does job {k} for {owner}, and explains what it changed.",
                    "who": [],
                    "avail": "works_today" if k % 2 else "next_release",
                    "usecases": [{"id": "uc-a", "title": "A use case", "steps": [1]}]
                    if k == 1
                    else [],
                }
            )
    for k, name in enumerate(
        (
            "Forge",
            "Planner with a considerably longer built-in name than most",
            "Reviewer",
        ),
        1,
    ):
        found.append(
            {
                "ref": f"arbora/prompts/b{k}",
                "id": f"arbora/b{k}",
                "owner": "arbora",
                "ownerName": "arbora",
                "builtin": True,
                "name": name,
                "tagline": "",
                "role_line": "Built into Arbora.",
                "who": [],
                "avail": "works_today",
                "usecases": [],
            }
        )
    return found


@pytest.mark.spec("SITE-FRONT-R024")
@pytest.mark.spec("SITE-FRONT-R026")
def test_both_tabs_have_no_overflow_clip_or_small_target_in_the_viewport_matrix(
    tmp_path: Path, monkeypatch
) -> None:
    # The browser test dependency is part of the locked environment; its absence fails the run, it never skips.
    from playwright import sync_api

    assert (PIPELINES / "scripts/site_shell.py").is_file(), (
        "PIPELINES_ROOT is not a pipelines checkout"
    )
    monkeypatch.setattr(
        build_site,
        "_tokens",
        lambda pipelines: (
            ":root{--background:#fff;--foreground:#111;--card:#fff;--border:#ccc;--primary:#123;--primary-foreground:#fff}"
        ),
    )
    uc = tmp_path / "uc"
    uc.mkdir()
    (uc / "index.html").write_text(
        "<!doctype html><html><head><title>t</title></head><body><main>Cases</main></body></html>",
        encoding="utf-8",
    )
    (uc / "agents-list.json").write_text(
        json.dumps({"schema": "agents-list/1", "agents": _agents()}), encoding="utf-8"
    )
    out = tmp_path / "site"
    build_site.build(
        PIPELINES,
        out,
        base="http://localhost:9",
        offline=True,
        status=None,
        usecases=uc,
        videos=None,
    )

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args) -> None:
            pass

    handler = functools.partial(Quiet, directory=str(out))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    problems: list[str] = []
    try:
        with sync_api.sync_playwright() as p:
            browser = p.chromium.launch()
            for w, h in MATRIX:
                page = browser.new_page(viewport={"width": w, "height": h})
                for path in ("/connectors/", "/agents/"):
                    page.goto(base + path)
                    problems += [f"{path} {w}x{h}: {b}" for b in page.evaluate(CHECK)]
                page.close()
            browser.close()
    finally:
        server.shutdown()
    index = (out / "agents/index.html").read_text(encoding="utf-8")
    assert index.count("data-agent ") >= len(_agents()) and LONG in index, (
        "the Agents tab must be populated"
    )
    assert sorted(set(problems)) == []
