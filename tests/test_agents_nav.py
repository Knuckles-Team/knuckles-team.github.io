"""Agents are a section of the navigation, and the index lists every agent page (SITE-FRONT-R021)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "use-cases/tests"))
import build_site
import catalog_pages
import cold_start_eval
from fixture import build_sources, doc_with, write_doc

PIPELINES = Path(os.environ.get("PIPELINES_ROOT", ROOT.parent / "generator"))
needs_pipelines = pytest.mark.usefixtures(
    "pipelines_checkout"
)  # fails, never skips, without the checkout
SHELL = {
    "nav": [
        {"id": "use", "label": "Use", "href": "/use/"},
        {"id": "use-cases", "label": "Use cases", "href": "/use-cases/"},
        {"id": "canopy", "label": "Canopy", "href": "/architecture/"},
    ],
    "footer": [
        {
            "title": "Explore",
            "links": [
                {"label": "Home", "href": "/"},
                {"label": "Use cases", "href": "/use-cases/"},
            ],
        }
    ],
}


def _agent(i: int, owner: str = "alpha", builtin: bool = False) -> dict:
    return {
        "ref": f"{owner}/prompts/agent-{i}",
        "id": f"{owner}/agent-{i}",
        "owner": owner,
        "ownerName": owner.title(),
        "builtin": builtin,
        "name": f"Agent number {i}",
        "role_line": f"Does job {i}.",
        "who": [],
        "avail": "works_today" if i % 2 else "next_release",
        "usecases": [],
    }


def _agent_ids(index: str) -> set[str]:
    """The ids of the agent pages an index links: ``/agents/<owner>/<stem>/`` (SITE-FRONT-R027)."""
    found = (re.fullmatch(r"/agents/([^/]+/[^/]+)/", h) for h in _hrefs(index))
    return {m.group(1) for m in found if m}


def _use_case_dir(path: Path, agents: list[dict]) -> Path:
    path.mkdir(parents=True)
    (path / "index.html").write_text(
        "<!doctype html><html><head><title>t</title></head><body><main>Cases</main></body></html>",
        encoding="utf-8",
    )
    (path / "agents-list.json").write_text(
        json.dumps({"schema": "agents-list/1", "agents": agents}), encoding="utf-8"
    )
    return path


def _build(tmp_path: Path, usecases: Path | None, monkeypatch) -> Path:
    monkeypatch.setattr(build_site, "_tokens", lambda pipelines: "")
    out = tmp_path / "site"
    build_site.build(
        PIPELINES,
        out,
        base="http://localhost:9",
        offline=True,
        status=None,
        usecases=usecases,
        videos=None,
    )
    return out


def _hrefs(html: str) -> list[str]:
    return re.findall(r'href="([^"]+)"', html)


# spec: SITE-FRONT-R021
@pytest.mark.spec("SITE-FRONT-R021")
def test_the_agents_entry_joins_the_menu_beside_use_cases_once() -> None:
    shell = build_site.with_agents_nav(SHELL)
    assert [n["id"] for n in shell["nav"]] == ["use", "use-cases", "agents", "canopy"]
    assert shell["nav"][2]["href"] == "/agents/"
    assert [link["href"] for link in shell["footer"][0]["links"]] == [
        "/",
        "/use-cases/",
        "/agents/",
    ]
    assert build_site.with_agents_nav(shell) == shell  # idempotent
    assert [n["id"] for n in SHELL["nav"]] == ["use", "use-cases", "canopy"]


# spec: SITE-FRONT-R021
@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R021")
def test_every_agent_page_is_reachable_from_the_navigation_and_the_index_lists_them_all(
    tmp_path: Path, monkeypatch
) -> None:
    agents = [_agent(i) for i in range(1, 31)] + [
        _agent(i, owner="builtin-owner", builtin=True) for i in range(1, 6)
    ]
    out = _build(tmp_path, _use_case_dir(tmp_path / "uc", agents), monkeypatch)
    # the menu: the header link and the phone drawer link, on a page that is not the index
    for page in ("index.html", "connectors/index.html", "use-cases/index.html"):
        html = (out / page).read_text(encoding="utf-8")
        nav = re.search(r"<nav class=\"sx-nav\".*?</nav>", html, re.DOTALL).group(0)
        drawer = re.search(r"data-sx-mobile.*?</div></div>", html, re.DOTALL).group(0)
        assert _hrefs(nav).count("/agents/") == 1, page
        assert _hrefs(drawer).count("/agents/") == 1, page
    # the index lists every agent, and each entry links its agent page
    index = (out / "agents/index.html").read_text(encoding="utf-8")
    listed = _agent_ids(index)
    assert listed == {a["id"] for a in agents}
    assert f"{len(agents)} agents" in index
    assert index.index("Built into Arbora") < index.index(
        "Served elsewhere"
    )  # built-in agents first
    assert "<loc>http://localhost:9/agents/</loc>" in (out / "sitemap.xml").read_text(
        encoding="utf-8"
    )
    assert 'aria-current="page"' in re.search(
        r'<a class="sx-link"[^>]*href="/agents/"[^>]*>', index
    ).group(0)


# spec: SITE-FRONT-R021
@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R021")
def test_the_index_is_the_agent_pages_own_data_and_every_link_opens_an_agent_page(
    tmp_path: Path, monkeypatch
) -> None:
    sources = build_sources(tmp_path / "src")
    data = write_doc(tmp_path / "data.json", doc_with())
    uc = tmp_path / "uc"
    run = subprocess.run(
        [
            sys.executable,
            str(ROOT / "use-cases/tools/build.py"),
            "--sources",
            str(sources),
            "--out",
            str(uc),
            "--data",
            str(data),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 0, run.stderr
    page = (uc / "index.html").read_text(encoding="utf-8")
    embedded = json.loads(
        re.search(r'id="uc-data">(.*?)</script>', page, re.DOTALL)
        .group(1)
        .replace("<\\/", "</")
    )
    listed = json.loads((uc / "agents-list.json").read_text(encoding="utf-8"))
    assert listed["agents"] == embedded["agents"] and listed["agents"]
    out = _build(tmp_path, uc, monkeypatch)
    index = (out / "agents/index.html").read_text(encoding="utf-8")
    opened = _agent_ids(index)
    # the page's own router opens #agent/<id> for exactly the ids it embeds
    assert opened == {a["id"] for a in embedded["agents"]}
    for agent in embedded["agents"]:
        assert (uc / "agents" / f"{agent['owner']}.json").is_file()


# spec: SITE-FRONT-R021
@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R021")
def test_the_index_works_on_a_phone_and_without_a_script(
    tmp_path: Path, monkeypatch
) -> None:
    out = _build(
        tmp_path, _use_case_dir(tmp_path / "uc", [_agent(1), _agent(2)]), monkeypatch
    )
    index = (out / "agents/index.html").read_text(encoding="utf-8")
    css = (ROOT / "site/assets/hub.css").read_text(encoding="utf-8")
    assert (
        '<meta name="viewport" content="width=device-width,initial-scale=1">' in index
    )
    assert (
        index.count("<li ") >= 2 and "data-agent" in index
    )  # a plain list, no script needed
    assert re.search(
        r"\.hub-agents\s*\{[^}]*grid-template-columns:\s*minmax\(0, 1fr\)", css
    )
    assert re.search(r"\.hub-agent__name\s*\{[^}]*min-height:\s*44px", css)
    # a build without the use-case page still writes the page the menu points at
    bare = _build(tmp_path / "bare", None, monkeypatch)
    assert "did not generate" in (bare / "agents/index.html").read_text(
        encoding="utf-8"
    )


# spec: SITE-FRONT-R021
@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R021")
def test_the_whole_index_fits_one_fetch_and_the_search_reaches_each_purpose(
    tmp_path: Path, monkeypatch
) -> None:
    agents = [_agent(i, owner=f"owner-{i % 12}") for i in range(1, 201)]
    out = _build(tmp_path, _use_case_dir(tmp_path / "uc", agents), monkeypatch)
    index = (out / "agents/index.html").read_text(encoding="utf-8")
    text = cold_start_eval.page_text(index)
    assert len(text) < cold_start_eval.MAX_CHARS
    assert 'data-role="Does job 7."' in index and 'title="Does job 7."' in index
    assert "data-role" in catalog_pages.AGENT_JS


# spec: SITE-FRONT-R021
@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R021")
def test_the_link_check_resolves_every_agent_link_and_fails_on_an_unknown_agent(
    tmp_path: Path, monkeypatch
) -> None:
    checker = PIPELINES / "scripts/site_links.py"
    if not checker.is_file():
        pytest.fail("the pipelines checkout has no link checker")
    sources = build_sources(tmp_path / "src")
    data = write_doc(tmp_path / "data.json", doc_with())
    uc = tmp_path / "uc"
    done = subprocess.run(
        [
            sys.executable,
            str(ROOT / "use-cases/tools/build.py"),
            "--sources",
            str(sources),
            "--out",
            str(uc),
            "--data",
            str(data),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    out = _build(tmp_path, uc, monkeypatch)

    def check() -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(checker), str(out), "--origin", "http://localhost:9"],
            capture_output=True,
            text=True,
            check=False,
        )

    first = check()
    assert not [
        l for l in first.stdout.splitlines() if "/agents/" in l or "#agent/" in l
    ], first.stdout
    index = out / "agents/index.html"
    html = index.read_text(encoding="utf-8")
    index.write_text(
        html.replace(
            "</ul>", '<li><a href="/use-cases/#agent/ghost/none">x</a></li></ul>', 1
        ),
        encoding="utf-8",
    )
    second = check()
    assert (
        second.returncode != 0 and "#agent/ghost/none" in second.stdout + second.stderr
    )


# spec: SITE-FRONT-R046
@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R046")
def test_agents_are_grouped_collapsed_and_filterable(
    tmp_path: Path, monkeypatch
) -> None:
    agents = [_agent(i, owner=f"owner-{i % 3}") for i in range(1, 31)]
    agents[1]["name"] = agents[0]["name"] = "Platform reliability engineer"
    out = _build(tmp_path, _use_case_dir(tmp_path / "uc", agents), monkeypatch)
    index = (out / "agents/index.html").read_text(encoding="utf-8")
    groups = re.findall(r"<details class=\"agent-group\"[^>]*>", index)
    assert groups and all(" open" not in g for g in groups)
    assert re.search(
        r"<summary><span class=\"agent-group__title\">[^<]+</span> <small data-total=\"\d+\">\d+</small>",
        index,
    )
    assert (
        'id="aq"' in index
        and 'data-agent-cat="' in index
        and 'data-agent-state="released"' in index
    )
    rows = re.findall(r'<li class="hub-agent"[^>]*data-owner="([^"]+)"', index)
    assert len(rows) == 30 and all(
        'class="hub-agent__owner"' in index for _ in rows[:1]
    )
    twins = [
        m
        for m in re.findall(
            r'hub-agent__name"[^>]*>([^<]+)</a><(?:a|span) class="hub-agent__owner"[^>]*>([^<]+)<',
            index,
        )
        if m[0] == "Platform reliability engineer"
    ]
    assert len({owner for _, owner in twins}) == len(twins) == 2
    css = (ROOT / "site/assets/catalog.css").read_text(encoding="utf-8")
    assert re.search(
        r"\.hub-agent[^{]*a[^{]*\{[^}]*text-decoration:\s*none", css.replace("\n", " ")
    )
