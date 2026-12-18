"""The status report is split so that every page fits one text fetch (SITE-FRONT-R018)."""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import status_split

FETCH = 20000


def _report(repos: dict[str, int]) -> str:
    rows = "".join(
        f'<tr data-repo="{repo}" data-delivery="LANDED" data-acceptance="ACCEPTED" data-open="{i % 2}">'
        f"<td>{repo}-spec-{i}</td><td>{repo}</td><td>{'requirement text ' * 20}</td></tr>"
        for repo, n in repos.items()
        for i in range(n)
    )
    return (
        "<html><head><title>Report</title></head><body><main><h1>Status</h1><p>Totals.</p>"
        "<h2>Requirement delivery</h2><table><tbody><tr><td>x</td></tr></tbody></table>"
        "<h2>Specifications</h2><p>Open one.</p>"
        "<details><summary>State legend</summary><p>Legend.</p></details>"
        '<label>Search <input id="search"></label><p id="visible"></p>'
        f"<table><thead><tr><th>Specification</th></tr></thead><tbody>{rows}</tbody></table>"
        "<h2>Authority register</h2><p>None.</p></main><script>filter();</script></body></html>"
    )


def _text(page: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", page))


# spec: SITE-FRONT-R018
def test_every_status_page_fits_one_fetch_and_keeps_every_row():
    pages = status_split.split(_report({"big": 120, "small": 3}))
    assert "status/index.html" in pages and "status/small/index.html" in pages
    assert "status/big-2/index.html" in pages
    for path, page in pages.items():
        assert len(_text(page)) < FETCH, path
    rows = sum(
        page.count("<tr data-repo=")
        for path, page in pages.items()
        if path != "status/index.html"
    )
    assert rows == 123
    index = pages["status/index.html"]
    assert 'href="/status/big/"' in index and 'href="/status/small/"' in index
    assert "<tr data-repo=" not in index and "filter();" not in index
    assert "filter();" in pages["status/small/index.html"]
