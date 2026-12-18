"""One account of the numbers: every page prints what the Canopy build counted (SITE-FRONT-R060).

The Canopy build writes ``export/numbers.json``. The home page, the connector directory, the status page and
Canopy read that one document, so a term has one definition and one count. A page that would print a connector
count that differs from the document fails the build with ``NUMBERS_DISAGREE``.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

REQUIRED = ("repositories", "rows", "by_repo", "definitions", "built_at")


class NumbersDisagree(Exception):
    """A page count differs from the numbers document (``NUMBERS_DISAGREE``)."""


def load(canopy: Path | None) -> dict | None:
    """The numbers document of a built Canopy tree, or None when no Canopy tree is given."""
    if canopy is None:
        return None
    path = canopy / "export" / "numbers.json"
    if not path.is_file():
        raise NumbersDisagree(
            f"NUMBERS_DISAGREE: {path} is missing; Canopy must be built first"
        )
    doc = json.loads(path.read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if k not in doc]
    if missing:
        raise NumbersDisagree(
            f"NUMBERS_DISAGREE: numbers document lacks {', '.join(missing)}"
        )
    return doc


def check(numbers: dict | None, registry: dict) -> None:
    """The directory lists exactly the connectors that the numbers document counts."""
    if numbers is None:
        return
    listed, counted = len(registry["connectors"]), numbers["repositories"]["connectors"]
    if listed != counted:
        raise NumbersDisagree(
            f"NUMBERS_DISAGREE: the directory lists {listed} connectors and the numbers document counts {counted}"
        )


def _plural(n: int, one: str, many: str) -> str:
    return f"{n:,} {one if n == 1 else many}"


def scope(numbers: dict) -> str:
    """The sentence that states what a total covers."""
    r, rows = numbers["repositories"], numbers["rows"]
    return (
        f"Counted from {_plural(r['scanned'], 'repository', 'repositories')} and {_plural(rows['total'], 'requirement row', 'requirement rows')}, "
        f"as of {numbers['built_at']}."
    )


def connector_line(numbers: dict) -> str:
    r = numbers["repositories"]
    line = f"{_plural(r['connectors'], 'connector', 'connectors')} in the directory"
    if r["discovered"]:
        line += f"; {_plural(r['discovered'], 'more repository with specs is', 'more repositories with specs are')} not listed yet"
    return line + "."


def canopy_tile(numbers: dict) -> str:
    rows, r = numbers["rows"], numbers["repositories"]
    return f"A zoomable map of {r['scanned']:,} repositories and the state of {rows['total']:,} requirements."


def _share(row: dict) -> str:
    active = row["VERIFIED"] + row["LANDED"] + row["SPECIFIED"]
    return (
        f"{round(100 * (row['VERIFIED'] + row['LANDED']) / active)}%"
        if active
        else "none active"
    )


def status_block(numbers: dict) -> str:
    """The requirement-delivery section of the status page, from the numbers document."""
    by = numbers["by_repo"]
    cells = lambda r: "".join(
        f"<td>{r[k]:,}</td>" for k in ("SPECIFIED", "LANDED", "VERIFIED", "RETIRED")
    )
    lines = []
    fleet = {k: 0 for k in ("SPECIFIED", "LANDED", "VERIFIED", "RETIRED")}
    found = dict(fleet)
    counts = {"fleet": 0, "found": 0}
    registered = set(numbers.get("connector_repos", []))
    discovered = set(numbers.get("discovered_repos", []))
    for repo, r in by.items():
        if repo in registered:
            for k in fleet:
                fleet[k] += r[k]
            counts["fleet"] += 1
        elif repo in discovered:
            for k in found:
                found[k] += r[k]
            counts["found"] += 1
        else:
            lines.append(
                f'<tr><th scope="row">{html.escape(repo)}</th>{cells(r)}<td>{_share(r)}</td></tr>'
            )
    if counts["fleet"]:
        lines.append(
            f'<tr><th scope="row">Connectors in the directory ({counts["fleet"]})</th>{cells(fleet)}<td>{_share(fleet)}</td></tr>'
        )
    if counts["found"]:
        lines.append(
            f'<tr><th scope="row">Repositories not yet in the directory ({counts["found"]})</th>{cells(found)}<td>{_share(found)}</td></tr>'
        )
    rows = numbers["rows"]
    total = {k: rows[k] for k in ("SPECIFIED", "LANDED", "VERIFIED", "RETIRED")}
    lines.append(
        f'<tr><th scope="row">All repositories ({numbers["repositories"]["with_rows"]})</th>{cells(total)}<td>{_share(total)}</td></tr>'
    )
    d = numbers["delivered"]
    delivered = (
        f"Delivered by release scenario: {d['value']:,} rows ({d['scenarios_passed']} of {d['scenarios']} scenarios passed)."
        if d["status"] == "measured"
        else "Delivered by release scenario: not measured. No scenario run has passed yet, so no row counts as delivered in that sense."
    )
    defs = numbers["definitions"]
    return (
        '<script>if (location.hash === "#open-work") location.replace("/architecture/open/");</script>'
        "<h2>Requirement delivery</h2>"
        f"<p>{html.escape(scope(numbers))} {html.escape(connector_line(numbers))} "
        f'The same numbers are on the home page and in <a href="/architecture/">Canopy</a>.</p>'
        f"<p><strong>Verified</strong>: {html.escape(defs['verified'])} <strong>Landed</strong>: {html.escape(defs['landed'])} "
        f"<strong>Specified</strong>: {html.escape(defs['specified'])} The share is (verified + landed) of all rows except retired ones. "
        f"{html.escape(delivered)}</p>"
        "<table><thead><tr><th>Repository</th><th>Specified</th><th>Landed</th><th>Verified</th><th>Retired</th><th>Proven share</th></tr></thead>"
        f"<tbody>{''.join(lines)}</tbody></table>"
        "<p>The specification pages below list the repositories that this report reads in detail. "
        'Every repository has its program lines on the <a href="/architecture/program/">Program view</a>.</p>'
    )
