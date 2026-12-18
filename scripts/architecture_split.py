"""Split the parts table of the built Canopy page into pages that each fit one fetch (SITE-FRONT-R019).

Without scripts, Canopy lists every part with its rows and spec files in one table. The table
is too long for one text fetch, so the page keeps a short list of links and the table moves to
numbered pages next to it. The page, its map and its exports are not changed otherwise.
"""

from __future__ import annotations

import argparse
import html as htmllib
import re
import sys
from pathlib import Path

# One page of parts stays well under what a text fetch returns (20000 characters).
PAGE_TEXT_LIMIT = 9000

BLOCK = re.compile(
    r'<section id="noscript-parts"[^>]*>(?P<body>.*?)</section>', re.DOTALL
)
ROW = re.compile(r'<tr><th scope="row">(?P<name>.*?)</th>.*?</tr>', re.DOTALL)
HEAD = re.compile(r"<thead>.*?</thead>", re.DOTALL)


def _text_len(fragment: str) -> int:
    """The text a fetch returns: the words plus the address of every link."""
    addresses = sum(len(a) for a in re.findall(r'href="([^"]*)"', fragment))
    return addresses + len(htmllib.unescape(re.sub(r"<[^>]+>", "", fragment)))


def chunks(rows: list[str]) -> list[list[str]]:
    pages: list[list[str]] = [[]]
    size = 0
    for row in rows:
        n = _text_len(row)
        if pages[-1] and size + n > PAGE_TEXT_LIMIT:
            pages.append([])
            size = 0
        pages[-1].append(row)
        size += n
    return pages


def split(page: str) -> tuple[str, list[tuple[str, list[str], str]]]:
    """The page with its parts table replaced by links, and the parts pages as (name, rows, head)."""
    match = BLOCK.search(page)
    if not match:
        raise ValueError("the Canopy page has no parts table without scripts")
    body = match.group("body")
    head = HEAD.search(body).group(0)
    rows = [m.group(0) for m in ROW.finditer(body)]
    pieces = chunks(rows)
    links = []
    parts = []
    for number, piece in enumerate(pieces, 1):
        first = re.sub(r"<[^>]+>", "", ROW.search(piece[0]).group("name"))
        last = re.sub(r"<[^>]+>", "", ROW.search(piece[-1]).group("name"))
        links.append(
            f'<li><a href="parts/{number}/">{htmllib.escape(first)} to {htmllib.escape(last)}</a>'
            f" ({len(piece)} parts)</li>"
        )
        parts.append((f"parts/{number}", piece, head))
    heading = re.search(r"<h2>.*?</h2>", body, re.DOTALL).group(0)
    intro = (
        "<p>This page draws its map with scripts. Without them, the parts, their rows and their spec files "
        'are listed on the pages below, and every row is in <a href="export/rows.json">export/rows.json</a> '
        'and <a href="export/rows.md">export/rows.md</a>.</p>'
    )
    section = f'<section id="noscript-parts" aria-label="Parts and spec rows without scripts">{heading}{intro}<ul>{"".join(links)}</ul></section>'
    return page[: match.start()] + section + page[match.end() :], parts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("page", type=Path, help="the built architecture/index.html")
    parser.add_argument("--pipelines", type=Path, required=True)
    args = parser.parse_args(argv)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_site

    site = build_site.Site(
        args.pipelines, args.page.parent, {}, "https://knuckles-team.github.io"
    )
    page, parts = split(args.page.read_text(encoding="utf-8"))
    for rel, rows, head in parts:
        body = (
            '<p><a href="../../">Canopy</a></p><h1>Canopy parts and spec rows</h1>'
            f"<table>{head}<tbody>{''.join(rows)}</tbody></table>"
        )
        site.write(
            f"{rel}/index.html",
            site.wrap(body, title="Canopy parts and spec rows", section=None),
        )
    args.page.write_text(page, encoding="utf-8")
    print(f"architecture parts: {len(parts)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
