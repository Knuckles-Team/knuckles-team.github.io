"""The Canopy views beside the map: Tour, Program, Constitution, Metrics, Releases and Open work (SITE-FRONT-R062 to R067).

Every page is built from the documents the Canopy build writes next to the map (``export/numbers.json``,
``program.json``, ``constitution.json``, ``metrics.json``, ``rows.json``) and from the release and delivery blocks
of the map's own payload. A number is never typed into a page here. Standard library only.
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path

import canopy_palette

ROOT = Path(__file__).resolve().parents[1]
NAV = ROOT / "site/data/canopy-nav.json"
TOUR = ROOT / "site/data/canopy-tour.json"
FORGE = "https://github.com/Knuckles-Team"
MAP = "/architecture/"
STATES = ("VERIFIED", "LANDED", "SPECIFIED", "RETIRED")


class CanopyViewRefused(Exception):
    """A view cannot be built from the documents at hand (``TOUR_STEP_UNRESOLVED`` or ``CANOPY_DOCUMENT_MISSING``)."""


def _e(value) -> str:
    return html.escape(str(value), quote=True)


def views() -> list[dict]:
    return json.loads(NAV.read_text(encoding="utf-8"))["views"]


def bar(active: str) -> str:
    """The secondary bar that every Canopy view carries; the map keeps its own URL and deep links."""
    items = "".join(
        f'<li><a href="{_e(v["href"])}" title="{_e(v["question"])}"'
        + (' aria-current="page"' if v["id"] == active else "")
        + f">{_e(v['title'])}</a></li>"
        for v in views()
    )
    return (
        '<link rel="stylesheet" href="/assets/canopy-views.css">'
        f'<nav class="canopy-bar" aria-label="Canopy views"><ul>{items}</ul></nav>'
    )


FULL_HEADER = re.compile(r"<header\b[^>]*data-sx-header[^>]*>.*?</header>", re.DOTALL)


def use_shared_header(page: str, header: str) -> str:
    """Replace the explorer's header by the site's own, so the tabs and the width match every other page."""
    return FULL_HEADER.sub(lambda _m: header.replace(" sx-wide", ""), page, count=1)


def inject_bar(page: str) -> str:
    """Put the bar above the map's application frame, once."""
    if 'class="canopy-bar"' in page:
        return page
    marker = '<div class="app">'
    if marker not in page:
        raise CanopyViewRefused(
            "CANOPY_DOCUMENT_MISSING: the map page has no application frame to carry the bar"
        )
    # The map fills the window under its own header; the bar takes its height from the map, and the page change is a view transition.
    fit = (
        "<style>@view-transition{navigation:auto}:root{--canopy-bar-h:60px}"
        ".canopy-bar{padding-inline:8px}"
        ".app{height:calc(100vh - var(--sx-height,56px) - var(--canopy-bar-h));"
        "height:calc(100dvh - var(--sx-height,56px) - var(--canopy-bar-h))}</style>"
    )
    page = page.replace(marker, fit + canopy_palette.css() + bar("map") + marker, 1)
    if (
        'rel="icon"' not in page and "</head>" in page
    ):  # a page without an icon makes the browser ask for /favicon.ico
        page = page.replace(
            "</head>",
            '<link rel="icon" href="/assets/shell/icons/arbora.png" type="image/png"></head>',
            1,
        )
    return page


def _read(canopy: Path, name: str) -> dict:
    path = canopy / "export" / f"{name}.json"
    if not path.is_file():
        raise CanopyViewRefused(f"CANOPY_DOCUMENT_MISSING: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def payload(index: Path) -> dict:
    """The map's own data: its release and delivery blocks, and the repository slugs."""
    text = index.read_text(encoding="utf-8")
    start = text.index("const PAYLOAD = ") + len("const PAYLOAD = ")
    doc, _ = json.JSONDecoder().raw_decode(text[start:])
    return doc


def _page(active: str, title: str, lede: str, body: str) -> str:
    return (
        f"{bar(active)}"
        f'<div class="hub-page-head"><h1>{_e(title)}</h1><p class="hub-lede">{lede}</p></div>'
        f'<div class="canopy-view">{body}</div>'
    )


def _table(head: list[str], rows: list[list[str]], caption: str = "") -> str:
    cap = f"<caption>{_e(caption)}</caption>" if caption else ""
    th = "".join(f'<th scope="col">{h}</th>' for h in head)
    tr = "".join("<tr>" + "".join(cell for cell in r) + "</tr>" for r in rows)
    return f'<div class="canopy-table"><table>{cap}<thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def chip(kind: str, text) -> str:
    """A status word on a soft tint; the word carries the meaning, never the colour alone."""
    return f'<span class="chip chip-{kind}">{_e(text)}</span>'


def tiles(items: list[tuple[int | float | str, str]]) -> str:
    """Headline figures; a whole number counts up when the visitor allows motion."""
    out = []
    for value, label in items:
        if isinstance(value, int):
            num = f'<strong data-motion="count" data-to="{value}">{value:,}</strong>'
        else:
            num = f"<strong>{_e(value)}</strong>"
        out.append(f'<li class="canopy-tile">{num}<span>{_e(label)}</span></li>')
    return f'<ul class="canopy-tiles" style="--n:{len(out)}" data-motion="stagger">{"".join(out)}</ul>'


_STATE_KIND = {
    "behind": "warn",
    "current": "ok",
    "unreadable": "danger",
    "not run": "quiet",
    "passed": "ok",
    "failed": "danger",
}


PHONE_TOP = 20


def _n(value) -> str:
    return f"<td>{value:,}</td>" if isinstance(value, int) else f"<td>{_e(value)}</td>"


def _t(value) -> str:
    return f"<td>{value}</td>"


def _th(value) -> str:
    return f'<th scope="row">{value}</th>'


# --- Tour -------------------------------------------------------------------------------------------------------
def _counts(rows: list[dict], nodes: list[str]) -> Counter:
    out: Counter = Counter()
    for r in rows:
        part = r.get("part", "")
        if any(part == n or part.startswith(n + ".") for n in nodes):
            out[r["state"]] += 1
    return out


def _ids(node: dict) -> set[str]:
    out = {node["id"]}
    for child in node.get("children", []):
        out |= _ids(child)
    return out


def tour(canopy: Path, numbers: dict, data: dict) -> str:
    rows = _read(canopy, "rows")["rows"]
    steps = json.loads(TOUR.read_text(encoding="utf-8"))["steps"]
    known = _ids(data["tree"])
    cards = []
    for i, step in enumerate(steps, 1):
        if step["node"] not in known:
            raise CanopyViewRefused(
                f"TOUR_STEP_UNRESOLVED: step {step['id']} names node {step['node']}"
            )
        if step["nodes"]:
            c = _counts(rows, step["nodes"])
            missing = [n for n in step["nodes"] if n not in known]
            if missing:
                raise CanopyViewRefused(
                    f"TOUR_STEP_UNRESOLVED: step {step['id']} names {', '.join(missing)}"
                )
            count = (
                f'<p class="tour-count">{sum(c.values()):,} requirement rows: {c["VERIFIED"]:,} verified, '
                f"{c['LANDED']:,} landed, {c['SPECIFIED']:,} specified.</p>"
            )
        else:
            r = numbers["rows"]
            count = f'<p class="tour-count">{r["total"]:,} requirement rows in {numbers["repositories"]["scanned"]:,} repositories.</p>'
        never = (
            f"<p><strong>Never owns:</strong> {_e(step['never'])}</p>"
            if step.get("never")
            else ""
        )
        link = f"{MAP}#node={step['node']}" if step["node"] != "root" else MAP
        cards.append(
            f'<section class="tour-step" data-motion="reveal" id="{_e(step["id"])}"><h2><span class="tour-n">{i}</span> {_e(step["title"])}</h2>'
            f"<p>{_e(step['text'])}</p><p><strong>Owns:</strong> {_e(step['owns'])}</p>{never}{count}"
            f'<p><a class="btn-quiet" href="{_e(link)}">Show it on the map</a></p></section>'
        )
    flows = (
        '<section class="tour-step" data-motion="reveal" id="flows"><h2>Follow one request</h2>'
        f'<p>On the <a href="{MAP}">map</a>, the Flows menu plays four paths step by step: a request through the door to the engine, '
        "an agent run, a connector joining the graph and a change shipping.</p></section>"
    )
    return _page(
        "tour",
        "Canopy tour",
        "Seven steps from what the ecosystem is to how a change ships. Each step opens the map at the right part.",
        "".join(cards) + flows,
    )


# --- Program ----------------------------------------------------------------------------------------------------
def program_index(canopy: Path, numbers: dict) -> str:
    prog = _read(canopy, "program")["families"]
    kinds = {r: v.get("kind", "") for r, v in numbers.get("by_repo", {}).items()}
    totals = {r: sum(f["rows"] for f in fams.values()) for r, fams in prog.items()}
    ranked = sorted(prog, key=lambda r: (-totals[r], r))
    top = set(ranked[:PHONE_TOP])
    lines = []
    for repo in ranked:
        f = list(prog[repo].values())
        cells = [
            len(f),
            totals[repo],
            sum(x["verified"] for x in f),
            sum(x["specified"] for x in f),
            sum(x["tests_bound"] for x in f),
            sum(x["tasks_done"] for x in f),
            sum(1 for x in f if x["task_drift"]),
        ]
        done, all_tasks = cells[5], sum(x["tasks_done"] + x["tasks_open"] for x in f)
        kind = kinds.get(repo, "")
        first = "1" if kind == "core" or repo in top else "0"
        lines.append(
            f'<tr data-kind="{_e(kind or "other")}" data-first="{first}" data-name="{_e(repo)}">'
            + _th(f'<a href="/architecture/program/{_slug(repo)}/">{_e(repo)}</a>')
            + "".join(f'<td data-v="{v}">{v:,}</td>' for v in cells[:5])
            + f'<td data-v="{done}">{done:,} of {all_tasks:,}</td>'
            + f'<td data-v="{cells[6]}">{cells[6]:,}</td></tr>'
        )
    rule = (
        '<section class="canopy-rule" data-motion="reveal"><h2>How a row gets its status</h2>'
        "<p>Status is computed, never written. A row is <strong>specified</strong> when it is written and not landed. "
        "It is <strong>landed</strong> when its implementing commit is on the default branch. It is <strong>verified</strong> when tests are bound to it. "
        "Each status is computed from the default branch at build time. A retired row leaves the percentage.</p>"
        f"<p>{_e(_scope(numbers))}</p></section>"
    )
    heads = [
        "Repository",
        "Families",
        "Rows",
        "Verified",
        "Specified",
        "Rows with a bound test",
        "Tasks checked",
        "Families where tasks disagree",
    ]
    th = "".join(f'<th scope="col">{h}</th>' for h in heads)
    table = (
        f'<div class="canopy-table" data-program="1" data-total="{len(lines)}"><table id="program-table">'
        f"<thead><tr>{th}</tr></thead><tbody>{''.join(lines)}</tbody></table></div>"
        '<script src="/assets/canopy-program.js" defer></script>'
    )
    drift = (
        '<p class="canopy-note">Task checkboxes are kept by hand in each family\'s task file. Where the share of tasks checked is far below the share of rows '
        "proven, the family is counted in the last column. The row status is the one that is computed.</p>"
    )
    return _page(
        "program",
        "Program: requirements, tasks, tests and status",
        "For every repository: how much is written, planned, tested and proven. Open a repository for its spec families.",
        tiles(
            [
                (numbers["repositories"]["scanned"], "repositories read"),
                (numbers["rows"]["total"], "requirement rows"),
                (numbers["rows"]["VERIFIED"], "verified rows"),
                (numbers["rows"]["SPECIFIED"], "specified rows, still open"),
            ]
        )
        + rule
        + table
        + drift,
    )


def _scope(numbers: dict) -> str:
    r, rows = numbers["repositories"], numbers["rows"]
    return f"Counted from {r['scanned']:,} repositories and {rows['total']:,} requirement rows, as of {numbers['built_at']}."


def _slug(repo: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", repo.lower()).strip("-")


def program_repo(repo: str, fams: dict, slugs: dict) -> str:
    slug = slugs.get(repo, repo)
    lines = []
    for family, f in sorted(fams.items()):
        link = f"{FORGE}/{_e(slug)}/tree/HEAD/specs/{_e(family)}"
        title = _e(f["title"])
        lines.append(
            [
                _th(f'<a href="{link}">{title}</a>'),
                _n(f["phase"] or "none"),
                _n(f["rows"]),
                _n(f["verified"]),
                _n(f["landed"]),
                _n(f["specified"]),
                _n(f["tests_bound"]),
                _t(f"{f['tasks_done']:,} of {f['tasks_done'] + f['tasks_open']:,}"),
                _t(_e(", ".join(f["documents"]) or "none")),
                _t("tasks disagree" if f["task_drift"] else ""),
            ]
        )
    return _page(
        "program",
        f"Program: {repo}",
        f'The spec families of {_e(repo)}. <a href="/architecture/program/">All repositories</a>. <a href="{MAP}#q={_e(repo)}">Open it on the map</a>.',
        _table(
            [
                "Spec family",
                "Phase",
                "Rows",
                "Verified",
                "Landed",
                "Specified",
                "Tests bound",
                "Tasks checked",
                "Documents",
                "Note",
            ],
            lines,
        ),
    )


# --- Constitution -----------------------------------------------------------------------------------------------
def constitution(canopy: Path) -> str:
    doc = _read(canopy, "constitution")
    if not doc["articles"]:
        raise CanopyViewRefused(
            "CANOPY_DOCUMENT_MISSING: constitution.json lists no article"
        )
    arts = [
        [
            _th(_e(a["number"])),
            _t(f"<strong>{_e(a['title'])}</strong>"),
            _t(_e(a["rule"])),
            _t(
                ", ".join(f"<code>{_e(g)}</code>" for g in a["gates"])
                or "a standard or a test"
            ),
        ]
        for a in doc["articles"]
    ]
    repos = [
        [
            _th(_e(r["repo"])),
            _n(r["version"] or "none"),
            _n(r["inherits"] or "not stated"),
            _t(chip(_STATE_KIND.get(r["status"], "quiet"), r["status"])),
        ]
        for r in doc["repositories"]
    ]
    counts = doc["counts"]
    summary = (
        f"<p>The organization constitution is at version <strong>{_e(doc['version'] or 'unknown')}</strong>. "
        f"{counts.get('behind', 0):,} repositories inherit an older version, {counts.get('current', 0):,} are current and "
        f"{counts.get('unreadable', 0):,} name no version.</p>"
    )
    return _page(
        "constitution",
        "Constitution",
        "The rules that every repository is held to, and the gates that enforce each one. "
        '<a href="https://github.com/Knuckles-Team/pipelines/blob/main/.specify/memory/constitution.md">Read it in full</a>.',
        summary
        + "<h2>Articles</h2>"
        + _table(["Article", "Title", "Rule", "Enforced by"], arts)
        + "<h2>Each repository's own constitution</h2>"
        + _table(
            ["Repository", "Its version", "Organization version it inherits", "Status"],
            repos,
        ),
    )


# --- Metrics ----------------------------------------------------------------------------------------------------
def _value(m: dict) -> str:
    if m["value"] is None:
        return "not measured"
    v = m["value"]
    text = f"{v:,}" if isinstance(v, int) else f"{v:g}"
    return f"{text} {m['unit']}".strip() if m["unit"] != "%" else f"{text}%"


def metrics(canopy: Path) -> str:
    doc = _read(canopy, "metrics")
    measured = [m for m in doc["metrics"] if m["status"] == "measured"]
    missing = [m for m in doc["metrics"] if m["status"] != "measured"]
    row = lambda m: [
        _th(_e(m["label"])),
        _t(
            (
                chip("warn", "not measured")
                if m["value"] is None
                else f"<strong>{_e(_value(m))}</strong>"
            )
            + (f"<br><small>{_e(m['detail'])}</small>" if m["detail"] else "")
        ),
        _t(_e(m["source"])),
        _t(_e(m["as_of"] or "no record")),
    ]
    head = ["Metric", "Value", "Source of truth", "As of"]
    return _page(
        "metrics",
        "Metrics",
        "A figure appears only when a record backs it. A metric with no record reads not measured and names the source that would supply it.",
        "<h2>Measured</h2>"
        + _table(head, [row(m) for m in measured])
        + "<h2>Not measured yet</h2>"
        + _table(head, [row(m) for m in missing]),
    )


# --- Releases and open work -------------------------------------------------------------------------------------
def releases(data: dict, mets: dict) -> str:
    rel = data["tree"]["releases"]
    cards = []
    for r in rel["releases"]:
        repos = ", ".join(
            f"{_e(x['repo'])} {x['verified']}/{x['rows']}" for x in r["repos"]
        )
        cards.append(
            [
                _th(f"{_e(r['phase'])}: {_e(r['name'])}"),
                _t(_e(r["scenario"])),
                _t(
                    chip(
                        _STATE_KIND.get(r["scenario_state"], "quiet"),
                        r["scenario_state"],
                    )
                ),
                _t(f"{r['verified']:,} of {r['rows']:,} ({r['share']}%)"),
                _t(repos),
            ]
        )
    engine = [
        m
        for m in mets["metrics"]
        if m["id"]
        in ("provenance_coverage", "conflict_rate", "contradictions", "decay_events")
    ]
    tiles = _table(
        ["Engine metric", "Value", "Source"],
        [[_th(_e(m["label"])), _t(_e(_value(m))), _t(_e(m["source"]))] for m in engine],
    )
    return _page(
        "releases",
        "Releases and phases",
        f"Five phases, each ending in a scenario that proves it. {rel['unscheduled']:,} rows are not scheduled into a phase yet.",
        _table(
            [
                "Phase",
                "Scenario row",
                "Scenario state",
                "Rows verified",
                "By repository (verified/rows)",
            ],
            cards,
        )
        + "<h2>Engine metrics from the latest scenario runs</h2>"
        + tiles,
    )


def open_work(data: dict) -> str:
    delivery = data["tree"]["delivery"]
    counts = delivery["counts"]
    summary = (
        f"<p><strong>{counts['open']:,}</strong> rows are open. <strong>{counts['frontier']:,}</strong> are ready to start because every row they depend on is done. "
        f"<strong>{counts['unserved']:,}</strong> serve no competency question yet.</p>"
    )
    bundles = []
    for b in delivery["bundles"][:30]:
        steps = []
        for step in b["steps"]:
            rows = "".join(
                f'<li><a href="{MAP}#row={_e(r["id"])}">{_e(r["id"])}</a> {_e(r["title"])}'
                + (
                    f" <small>unblocks {len(r['unblocks'])}</small>"
                    if r["unblocks"]
                    else ""
                )
                + "</li>"
                for r in step["rows"]
            )
            steps.append(f"<li><strong>{_e(step['repo'])}</strong><ul>{rows}</ul></li>")
        bundles.append(
            f'<section class="open-bundle" data-motion="reveal"><h3>{_e(b["id"].replace("bundle-", ""))} <small>priority {_e(b["priority"])}, {b["rows"]} rows</small></h3><ol>{"".join(steps)}</ol></section>'
        )
    return _page(
        "open",
        "Open work",
        "Where a contributor can start. Each bundle lists rows in the order that unblocks the most work. Pick a row, then follow the contribution path.",
        summary
        + "".join(bundles)
        + '<p><a href="https://knuckles-team.github.io/contribute/">How to contribute</a>.</p>',
    )


# --- The whole set ----------------------------------------------------------------------------------------------
def write_all(site, canopy: Path, numbers: dict) -> list[str]:
    """Write every view under ``architecture/`` and put the bar on the map page. ``site`` is the build's ``Site``."""
    index = canopy / "index.html"
    data = payload(index)
    slugs = data["meta"]["slugs"]
    mets = _read(canopy, "metrics")
    written = []

    def put(rel: str, title: str, body: str, desc: str) -> None:
        site.write(
            rel,
            site.wrap(
                body,
                title=f"{title} | Canopy | Arbora ecosystem",
                section="canopy",
                description=desc,
            ),
        )
        written.append(rel)

    put(
        "architecture/tour/index.html",
        "Tour",
        tour(canopy, numbers, data),
        "A seven-step tour of the ecosystem.",
    )
    put(
        "architecture/program/index.html",
        "Program",
        program_index(canopy, numbers),
        "Requirements, tasks, tests and status for every repository.",
    )
    for repo, fams in _read(canopy, "program")["families"].items():
        put(
            f"architecture/program/{_slug(repo)}/index.html",
            f"Program: {repo}",
            program_repo(repo, fams, slugs),
            f"The spec families of {repo}.",
        )
    put(
        "architecture/constitution/index.html",
        "Constitution",
        constitution(canopy),
        "The constitution, article by article, with its gates.",
    )
    put(
        "architecture/metrics/index.html",
        "Metrics",
        metrics(canopy),
        "Every metric with its source of truth.",
    )
    put(
        "architecture/releases/index.html",
        "Releases",
        releases(data, mets),
        "Release phases and their scenarios.",
    )
    put(
        "architecture/open/index.html",
        "Open work",
        open_work(data),
        "Where a contributor can start.",
    )
    return written
