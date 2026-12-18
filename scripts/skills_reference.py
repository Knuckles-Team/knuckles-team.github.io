"""The skills reference: a plain, searchable list of the skills each project ships.

Generated at build time from checkouts of the repositories, so the names and the counts are never
typed by hand. A checkout directory holds one folder per project (``<root>/<slug>``). Every
``SKILL.md`` below it is read for its name and description. Connector skills are left out, because
a connector's own page lists them. Standard library only. See SITE-FRONT-R014.
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

SKIP_PARTS = {
    ".git",
    "node_modules",
    "tests",
    "test",
    "docs",
    "dist",
    "build",
    ".venv",
    "venv",
    "connectors",
    "agents",
}
LIBRARIES = ("universal-skills", "skill-graphs")
FRONTMATTER = re.compile(r"\A---\r?\n(.*?)\r?\n---", re.DOTALL)


def _e(text: str) -> str:
    return escape(text, quote=True)


def parse_frontmatter(text: str) -> dict[str, str]:
    """The ``name`` and ``description`` of a skill file; folded and literal blocks are joined."""
    match = FRONTMATTER.match(text)
    if not match:
        return {}
    out: dict[str, str] = {}
    key: str | None = None
    for line in match.group(1).splitlines():
        top = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if top and not line.startswith(" "):
            key = top.group(1)
            value = top.group(2).strip()
            out[key] = "" if value in (">", ">-", "|", "|-", "") else value.strip("'\"")
        elif key and line.startswith(" ") and key in ("name", "description"):
            out[key] = (out.get(key, "") + " " + line.strip()).strip()
    return {
        k: re.sub(r"\s+", " ", v).strip()
        for k, v in out.items()
        if k in ("name", "description")
    }


def project_skills(checkout: Path) -> list[dict[str, str]]:
    """Every skill below a project checkout, by name."""
    found: dict[str, dict[str, str]] = {}
    for path in sorted(checkout.rglob("SKILL.md")):
        parts = set(path.relative_to(checkout).parts[:-2])
        if parts & SKIP_PARTS:
            continue
        data = parse_frontmatter(path.read_text(encoding="utf-8", errors="ignore"))
        name = data.get("name") or path.parent.name
        text = path.read_text(encoding="utf-8", errors="ignore")
        found.setdefault(
            name,
            {
                "name": name,
                "description": data.get("description", ""),
                "legacy": "agent-packages" in text,
            },
        )
    return sorted(found.values(), key=lambda s: s["name"])


def collect(root: Path, projects: list[dict]) -> list[dict]:
    """The projects that have a checkout, each with its skills; empty projects are left out."""
    out = []
    for project in projects:
        folder = root / project["slug"]
        if not folder.is_dir():
            continue
        skills = project_skills(folder)
        if skills:
            out.append(
                {"slug": project["slug"], "name": project["name"], "skills": skills}
            )
    return out


SUMMARY_MAX = 160
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z`\"'(])")
_MACHINE_START = re.compile(
    r"^(use when|use this|triggers? on|trigger[:\s]|not for|only use|do not use|load (this|before))",
    re.IGNORECASE,
)


def summary(description: str) -> tuple[str, str]:
    """The first sentence, at most 160 characters, and the rest of the description (empty when nothing is left)."""
    text = " ".join(description.split())
    first, *rest = _SENTENCE.split(text, maxsplit=1)
    if len(first) > SUMMARY_MAX:
        cut = first[:SUMMARY_MAX].rsplit(" ", 1)[0].rstrip(",;:")
        rest = [first[len(cut) :].strip() + (" " + rest[0] if rest else "")]
        first = cut + "..."
    return first, (rest[0] if rest else "")


def says_what_it_does(description: str) -> bool:
    """A first sentence a person can read: not empty, not a trigger rule for machines, not a bare label."""
    first = summary(description)[0]
    return (
        len(first) >= 25
        and not _MACHINE_START.match(first)
        and "Triggers on" not in first
    )


def audit(groups: list[dict]) -> dict[str, list[str]]:
    """Skills a person cannot read at a glance, and skills that still name the old package."""
    weak = [
        f"{g['slug']}/{s['name']}: {summary(s['description'])[0][:90]}"
        for g in groups
        for s in g["skills"]
        if not says_what_it_does(s["description"])
    ]
    legacy = sorted({g["slug"] for g in groups for s in g["skills"] if s.get("legacy")})
    return {"first_sentence_unclear": weak, "still_say_agent_packages": legacy}


def _row(skill: dict) -> str:
    first, rest = summary(skill["description"])
    more = (
        f'<details class="sk-more"><summary>More</summary><p>{_e(rest)}</p></details>'
        if rest
        else ""
    )
    return (
        f'<tr data-text="{_e((skill["name"] + " " + skill["description"]).lower())}">'
        f'<td data-label="Skill"><code>{_e(skill["name"])}</code></td>'
        f'<td data-label="What it does">{_e(first)}{more}</td></tr>'
    )


def render(groups: list[dict]) -> str:
    """The index page: install steps first, then one link per project; the lists live at /skills/<project>/."""
    total = sum(len(g["skills"]) for g in groups)
    links = "".join(
        f'<li><a href="/skills/{_e(g["slug"])}/" target="_self">{_e(g["name"])}</a> <small>{len(g["skills"])} skills</small></li>'
        for g in groups
    )
    return (
        '<div class="hub-page-head"><p class="hub-eyebrow">Reference</p><h1>Skills</h1>'
        f'<p class="hub-lede">{total} skills across {len(groups)} projects, read from the repositories when this page is built. '
        "Your assistant finds most of them by itself; this page is for looking one up or installing it yourself.</p></div>"
        '<section class="hub-section guide"><h2>Install</h2><ol class="g-steps">'
        '<li class="g-step"><span class="g-n" aria-hidden="true">1</span><div><h3>The Arbora plugin first</h3>'
        "<p>It gives your assistant the small always-on set and finds the rest on demand. One command per assistant; see "
        '<a href="/use/#connect" target="_self">Use Arbora</a>.</p></div></li>'
        '<li class="g-step"><span class="g-n" aria-hidden="true">2</span><div><h3>A single project&rsquo;s skills</h3>'
        "<p>A skill is a folder with a <code>SKILL.md</code>. Copy the folder from the repository into your assistant&rsquo;s skills directory.</p></div></li>"
        '<li class="g-step"><span class="g-n" aria-hidden="true">3</span><div><h3>A whole library</h3>'
        "<p>The general skills and the documentation packs are libraries. <code>pip install universal-skills</code> installs the first; "
        "the installer is part of the next release of that package.</p></div></li></ol></section>"
        f'<section class="hub-section"><h2>Skills by project</h2><ul class="sk-projects">{links}</ul>'
        '<p>Which skill fits which stage of the work: <a href="/contribute/#skills" target="_self">the stage table</a>.</p></section>'
    )


def render_project(group: dict) -> str:
    """One project's searchable skill list."""
    n = len(group["skills"])
    rows = "".join(_row(s) for s in group["skills"])
    return (
        f'<div class="hub-page-head"><p class="hub-eyebrow"><a href="/skills/" target="_self">Skills</a></p><h1>{_e(group["name"])} skills</h1>'
        f'<p class="hub-lede">{n} skills, read from the repository when this page is built.</p></div>'
        '<section class="hub-section guide"><label class="sx-visually-hidden" for="sk-q">Search skills</label>'
        f'<input class="hub-search" id="sk-q" type="search" placeholder="Search {n} skills" autocomplete="off">'
        f'<p class="hub-status" id="sk-count" aria-live="polite">{n} skills</p>'
        f'<div class="sk-group" id="p-{_e(group["slug"])}"><table><thead><tr><th>Skill</th><th>What it does</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
        '<p class="hub-empty" id="sk-none" hidden>No skill matches. Try fewer words.</p></section>'
        f"<script>{SEARCH_JS}</script>"
    )


SEARCH_JS = """
(function(){var q=document.getElementById('sk-q'),n=document.getElementById('sk-count'),none=document.getElementById('sk-none');
var rows=[].slice.call(document.querySelectorAll('.sk-group tbody tr')),groups=[].slice.call(document.querySelectorAll('.sk-group'));
function go(){var t=q.value.trim().toLowerCase(),c=0;rows.forEach(function(r){var ok=!t||r.dataset.text.indexOf(t)>-1;r.hidden=!ok;if(ok)c++;});
groups.forEach(function(g){g.hidden=!g.querySelector('tbody tr:not([hidden])');});n.textContent=c+(c===1?' skill':' skills');none.hidden=c>0;
var p=new URLSearchParams();if(t)p.set('q',t);history.replaceState(null,'',location.pathname+(t?'?'+p:'')+location.hash);}
q.addEventListener('input',go);q.value=new URLSearchParams(location.search).get('q')||'';go();})();
"""
