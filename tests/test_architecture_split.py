"""The Canopy parts table is split so that every page fits one fetch (SITE-FRONT-R019)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import architecture_split


def _page(count: int) -> str:
    rows = "".join(
        f'<tr><th scope="row">Part {i}</th><td>3</td><td><a href="https://example.test/specs/p{i}/spec.md">'
        f"{'spec ' * 30}</a></td></tr>"
        for i in range(count)
    )
    return (
        "<html><body><main>before</main><noscript>"
        '<section id="noscript-parts" aria-label="x"><h2>Parts and spec rows</h2><p>Long.</p>'
        '<table><thead><tr><th scope="col">Part</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></section></noscript><script>map();</script></body></html>"
    )


# spec: SITE-FRONT-R019
def test_the_parts_table_moves_to_numbered_pages_and_keeps_every_part():
    page, parts = architecture_split.split(_page(200))
    assert len(parts) > 1
    assert sum(len(rows) for _, rows, _ in parts) == 200
    assert "<tr><th scope" not in page and "<script>map();</script>" in page
    for number, (rel, rows, _) in enumerate(parts, 1):
        assert rel == f"parts/{number}"
        assert f'href="parts/{number}/"' in page
        assert architecture_split._text_len("".join(rows)) < 12000
