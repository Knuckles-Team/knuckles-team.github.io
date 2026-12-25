"""The front site build: registry, pages, shell, sitemap, redirect-free root (SITE-FRONT-R001 to R006)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ecosystem_registry as reg

PIPELINES = Path(os.environ.get("PIPELINES_ROOT", ROOT.parent / "generator"))
needs_pipelines = pytest.mark.usefixtures(
    "pipelines_checkout"
)  # fails, never skips, without the checkout

SHELL = {
    "groups": [{"id": "g", "title": "G"}],
    "projects": [
        {
            "slug": "alpha",
            "name": "Alpha",
            "group": "g",
            "purpose": "Does a.",
            "pages": True,
        },
        {
            "slug": "beta",
            "name": "Beta",
            "group": "g",
            "purpose": "Does b.",
            "pages": False,
        },
    ],
}
REGISTRY = {
    "repositories": [
        {"name": "c-one", "slug": "c-one", "kind": "connector"},
        {"name": "old", "slug": "old", "kind": "connector", "archived": True},
        {"name": "alpha", "slug": "alpha", "kind": "core"},
    ]
}
MODEL = {
    "id": "root",
    "children": [
        {
            "id": "connectors",
            "children": [
                {
                    "id": "conn.media",
                    "label": "Media",
                    "children": [{"id": "x", "repo": "c-one"}],
                }
            ],
        }
    ],
}


COPY = {
    "c-one": {
        "repo": "c-one",
        "system": "the One system",
        "sentence": "Reads the one system and lists what it holds, for anyone who needs the records.",
        "questions": [
            "What is in the one system?",
            "Which record changed last?",
            "List the newest records.",
        ],
        "known": 2,
    }
}


def _doc(**kw):
    kw.setdefault("copy", COPY)
    return reg.build_registry(SHELL, REGISTRY, MODEL, origin="https://o.test", **kw)


@pytest.mark.spec("SITE-FRONT-R002")
def test_registry_lists_projects_and_live_connectors_with_one_line_purposes() -> None:
    doc = _doc()
    assert [p["id"] for p in doc["projects"]] == ["alpha", "beta"]
    assert (
        doc["projects"][1]["page_url"] is None
        and doc["projects"][0]["page_url"] == "https://o.test/projects/alpha/"
    )
    assert [c["id"] for c in doc["connectors"]] == [
        "c-one"
    ]  # archived and core entries stay out
    connector = doc["connectors"][0]
    assert (
        connector["purpose"] == COPY["c-one"]["sentence"]
        and connector["domain"] == "media"
    )
    assert (
        connector["icon"].endswith("/connector-media.svg")
        and "video_url" not in connector
    )
    assert reg.validate(doc) == []


@pytest.mark.spec("SITE-FRONT-R002")
def test_a_video_address_appears_only_when_one_is_published() -> None:
    doc = _doc(videos={"c-one": "https://o.test/v/c-one.mp4"})
    assert doc["connectors"][0]["video_url"] == "https://o.test/v/c-one.mp4"
    assert all("video_url" not in p for p in doc["projects"])


@pytest.mark.spec("SITE-FRONT-R003")
def test_probe_drops_an_unpublished_page_and_fails_on_a_dead_repository() -> None:
    import urllib.error

    class Response:
        def __init__(self, status):
            self.status = status

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def opener(request, timeout):
        url = request.full_url
        if url.endswith("/c-one/"):
            raise urllib.error.HTTPError(url, 404, "nf", {}, None)
        if "github.com" in url and url.endswith("/beta"):
            raise urllib.error.HTTPError(url, 500, "err", {}, None)
        return Response(200)

    doc = _doc()
    failures, dropped = reg.probe_links(doc, opener=opener)
    assert (
        dropped == ["c-one: https://o.test/c-one/ is not published"]
        and doc["connectors"][0]["page_url"] is None
    )
    assert failures == [
        "beta: repo_url https://github.com/Knuckles-Team/beta answered 500"
    ]


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R001")
@pytest.mark.spec("SITE-FRONT-R004")
@pytest.mark.spec("SITE-FRONT-R036")
def test_the_build_writes_the_hub_directory_registry_and_sitemap(
    tmp_path: Path, monkeypatch
) -> None:
    import build_site

    monkeypatch.setattr(
        build_site, "_tokens", lambda pipelines: ":root{--background:#eee}"
    )
    site = build_site.build(
        PIPELINES,
        tmp_path,
        base="http://localhost:9",
        offline=True,
        status=None,
        usecases=None,
        videos=None,
    )
    home = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert home.count("data-sx-header") == 1 and home.count("<footer") == 0
    assert (
        "Agents that work with the systems you already run." in home
        and "Videos</h3>" not in home
    )
    directory = (tmp_path / "connectors/index.html").read_text(encoding="utf-8")
    assert (
        directory.count('<li class="cat-card lift" data-domain="') >= 90
        and 'id="cq"' in directory
        and "data-domain-filter" in directory
    )
    document = json.loads((tmp_path / "ecosystem.json").read_text(encoding="utf-8"))
    assert document["origin"] == "http://localhost:9" and document["connectors"]
    assert "<loc>http://localhost:9/connectors/</loc>" in (
        tmp_path / "sitemap.xml"
    ).read_text(encoding="utf-8")
    assert (tmp_path / "404.html").is_file() and (tmp_path / ".nojekyll").is_file()
    assert (tmp_path / "assets/shell/tokens.css").is_file() and (
        tmp_path / "assets/shell/icons/understory.png"
    ).is_file()
    assert "contribute/index.html" in site.pages and "No video is published yet" in (
        tmp_path / "videos/index.html"
    ).read_text(encoding="utf-8")


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R005")
def test_a_standalone_page_is_wrapped_once_and_keeps_its_content(
    tmp_path: Path, monkeypatch
) -> None:
    import build_site

    monkeypatch.setattr(build_site, "_tokens", lambda pipelines: "")
    source = tmp_path / "uc"
    source.mkdir()
    (source / "index.html").write_text(
        "<!doctype html><html><head><title>t</title></head><body><header class='uc-shell' id='uc-shell'><span>x</span></header><main id='m'>Mine</main></body></html>",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    build_site.build(
        PIPELINES,
        out,
        base="http://localhost:9",
        offline=True,
        status=None,
        usecases=source,
        videos=None,
    )
    page = (out / "use-cases/index.html").read_text(encoding="utf-8")
    assert (
        page.count("data-sx-header") == 1
        and "<main id='m'>Mine</main>" in page
        and page.count("shell.css") == 1
        and "uc-shell" not in page
    )
    site = build_site.Site(PIPELINES, out, {}, "http://localhost:9")
    assert site.wrap_existing(page, section=None) == page  # idempotent


@pytest.mark.spec("SITE-FRONT-R006")
def test_the_connector_texts_check_catches_a_tool_list_and_a_generic_sentence() -> None:
    import check_connector_copy as cc

    good = {
        "repo": "mealie-mcp",
        "system": "Mealie",
        "sentence": "Browse recipes, plan the week's meals and keep a shopping list in your self-hosted Mealie kitchen.",
        "questions": [
            "What is on this week's meal plan?",
            "Find a vegetarian dinner recipe.",
            "Add oat milk to the shopping list.",
        ],
        "known": 2,
    }
    assert cc.check([good]) == []
    bad = dict(
        good,
        sentence="Connects mealie-mcp to the Arbora ecosystem.",
        uses_tools=["nope"],
    )
    problems = cc.check([bad])
    assert any("sentence" in p for p in problems) and any(
        "come from the connector's own source" in p for p in problems
    )
    assert any("must not contain" in p for p in problems)


@pytest.mark.spec("SITE-FRONT-R011")
def test_the_pointer_for_agents_names_the_public_addresses() -> None:
    text = (Path(__file__).parents[1] / "site/llms.txt").read_text(encoding="utf-8")
    for part in (
        "/ecosystem.json",
        "/connectors/",
        "/use-cases/",
        "/architecture/",
        "export/rows.json",
    ):
        assert part in text


@pytest.mark.spec("SITE-FRONT-R006")
def test_no_connector_text_carries_a_tool_list_and_every_live_connector_has_its_text() -> (
    None
):
    data = json.loads(
        (Path(__file__).parents[1] / "site/data/connector-copy.json").read_text(
            encoding="utf-8"
        )
    )
    assert all(
        set(e) == {"repo", "system", "sentence", "questions", "known"} for e in data
    )
    assert all(e["system"].strip() and e["system"] != e["repo"] for e in data)
    assert len({e["repo"] for e in data}) == len(data)


@pytest.mark.spec("SITE-FRONT-R006")
def test_a_connector_without_its_text_fails_the_build_instead_of_getting_a_generic_sentence() -> (
    None
):
    with pytest.raises(reg.RegistryError, match="CONNECTOR_COPY_MISSING"):
        reg.build_registry(SHELL, REGISTRY, MODEL, copy={}, origin="https://o.test")


@pytest.mark.spec("ORG-CATALOGUE-R044")
def test_a_connector_without_a_case_is_listed_and_a_used_one_names_its_cases() -> None:
    document = _doc()
    reg.name_use_cases(document, [])
    assert reg.connectors_without_case(document) == [
        "CONNECTOR_WITHOUT_CASE: c-one is used by no case in use-cases/data"
    ]
    steps = [{"connector": "c-one"}, {"connector": "c-one"}, {"assistant": True}]
    reg.name_use_cases(document, [{"id": "ask-one", "steps": steps}])
    assert document["connectors"][0]["use_cases"] == ["ask-one"]
    assert reg.connectors_without_case(document) == []


@pytest.mark.spec("ORG-CATALOGUE-R044")
def test_the_cases_of_every_data_file_reach_the_connector_pages(tmp_path: Path) -> None:
    import build_site

    for name in ("a", "b"):
        (tmp_path / f"{name}.json").write_text(
            json.dumps({"use_cases": [{"id": name, "steps": []}]}), encoding="utf-8"
        )
    assert [c["id"] for c in build_site.written_cases(tmp_path)] == ["a", "b"]
    files = list(build_site.USE_CASES.glob("*.json"))
    assert len(files) > 1 and len(build_site.written_cases()) > len(files)
