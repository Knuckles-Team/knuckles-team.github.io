"""Names, categories and the in-site pages of connectors and agents (SITE-FRONT-R022 to R031)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import catalog_pages
import connector_docs
import ecosystem_registry as reg
import site_numbers

PIPELINES = Path(os.environ.get("PIPELINES_ROOT", ROOT.parent / "generator"))
needs_pipelines = pytest.mark.usefixtures(
    "pipelines_checkout"
)  # fails, never skips, without the checkout
SHELL = {"groups": [{"id": "g", "title": "G"}], "projects": []}
REGISTRY = {
    "repositories": [
        {"name": "demo-mcp", "slug": "demo-mcp", "kind": "connector"},
        {"name": "lost-mcp", "slug": "lost-mcp", "kind": "connector"},
    ]
}


def _model(*repos: str) -> dict:
    members = [{"id": f"x.{r}", "repo": r} for r in repos]
    return {
        "id": "root",
        "children": [
            {
                "id": "connectors",
                "children": [
                    {
                        "id": "conn.media",
                        "label": "Media and entertainment",
                        "desc": "These read media. Each one depends on the SDK.",
                        "children": members,
                    },
                    {
                        "id": "conn.data",
                        "label": "Data platforms",
                        "desc": "These read data. Each one depends on the SDK.",
                        "children": [],
                    },
                ],
            }
        ],
    }


COPY = {
    "demo-mcp": {
        "repo": "demo-mcp",
        "system": "the Demo system",
        "sentence": "Browse demo items and change them after approval, in your own Demo system.",
        "questions": [
            "What items exist?",
            "Which item changed last?",
            "Add one more item.",
        ],
        "known": 2,
    },
    "lost-mcp": {
        "repo": "lost-mcp",
        "system": "the Lost system",
        "sentence": "Finds things that were mislaid in your own Lost system and says where they were last seen.",
        "questions": [
            "What is missing?",
            "Where was it last seen?",
            "Mark this item as found.",
        ],
        "known": 2,
    },
}
TOOL_FACTS = {
    "demo-mcp": {
        "tools_released": ["demo_list_items", "demo_add_item"],
        "tools_main": ["demo_list_items", "demo_add_item"],
        "effects": {"demo_list_items": "read", "demo_add_item": "write_safe"},
    }
}


def _registry() -> dict:
    return reg.build_registry(
        SHELL,
        REGISTRY,
        _model("demo-mcp", "lost-mcp"),
        copy=COPY,
        origin="https://o.test",
    )


def _agent(owner: str, stem: str, name: str, builtin: bool = False) -> dict:
    return {
        "ref": f"{owner}/prompts/{stem}",
        "id": f"{owner}/{stem}",
        "owner": owner,
        "ownerName": owner,
        "builtin": builtin,
        "name": name,
        "tagline": "",
        "role_line": f"{name} does its job.",
        "who": [],
        "avail": "works_today",
        "usecases": [{"id": "uc-one", "title": "A use case", "steps": [1]}],
    }


def _catalog(
    agents: list[dict] | None = None, facts: dict | None = None
) -> catalog_pages.Catalog:
    cases = {
        "use_cases": [
            {
                "id": "uc-one",
                "title": "A use case",
                "summary": "Does a thing.",
                "steps": [{"connector": "demo-mcp"}],
            }
        ]
    }
    details = {
        "demo-mcp": {
            "operator": {
                "goal": "Keep demo items tidy.",
                "directive": "You tidy items.",
                "workflow": ["Look", "Fix"],
                "approval": ["demo_add_item"],
                "rules": [{"polarity": "must_not", "text": "Never delete."}],
                "source_url": "https://github.com/Knuckles-Team/demo-mcp/blob/main/p.json",
            }
        }
    }
    return catalog_pages.Catalog(
        _registry(),
        copy=COPY,
        usecases=cases,
        agents=agents if agents is not None else [],
        details=details,
        facts=facts or {},
    )


@pytest.mark.spec("SITE-FRONT-R022")
def test_every_connector_name_is_its_package_name_and_the_system_is_a_separate_field() -> (
    None
):
    doc = _registry()
    demo = next(c for c in doc["connectors"] if c["id"] == "demo-mcp")
    assert (
        demo["name"] == "demo-mcp"
        and demo["system"] == "the Demo system"
        and doc["schema"] == 2
    )
    assert reg.validate(doc) == []
    demo["name"] = "Demo"
    assert any(line.startswith("NAME_NOT_GIVEN") for line in reg.validate(doc))
    page = _catalog().connector_page(_registry()["connectors"][0])
    assert "<h1>demo-mcp</h1>" in page and "Connects the Demo system" in page


@pytest.mark.spec("ORG-CATALOGUE-R046")
def test_an_agent_page_lists_what_it_can_be_asked() -> None:
    agent = _agent("demo-mcp", "operator", "Demo operator")
    catalog = _catalog([agent])
    catalog.agent_cases = {
        agent["ref"]: [
            {
                "question": f"Show thing {n} in Demo.",
                "tools": [],
                "asks_first": ["x"] * (n == 0),
            }
            for n in range(14)
        ]
    }
    page = catalog.agent_page(agent)
    assert "Use cases <small>15</small>" in page and "A use case</a>" in page
    assert "Show thing 0 in Demo. <small>Asks you first.</small>" in page
    assert "<summary>2 more</summary>" in page and "not yet passed runs" in page
    assert "15 use cases" in catalog.agent_item(agent)


@pytest.mark.spec("SITE-FRONT-R022")
def test_a_title_that_repeats_a_package_name_is_reported_not_rewritten() -> None:
    agents = [
        _agent("demo-mcp", "operator", "Demo-Mcp Operator"),
        _agent("demo-mcp", "tidy", "Tidy planner"),
    ]
    catalog = _catalog(agents)
    assert catalog.machine_titles() == ["demo-mcp/operator"]
    assert "Demo-Mcp Operator" in catalog.agents_index()


@pytest.mark.spec("SITE-FRONT-R023")
def test_a_connector_the_model_does_not_place_fails_the_build() -> None:
    with pytest.raises(reg.RegistryError, match="CONNECTOR_UNPLACED"):
        reg.build_registry(
            SHELL, REGISTRY, _model("demo-mcp"), copy=COPY, origin="https://o.test"
        )
    doc = _registry()
    doc["connectors"][0]["id"] = "media"
    doc["connectors"][0]["name"] = "media"
    assert any(line.startswith("CATEGORY_KEY_CLASH") for line in reg.validate(doc))


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R023")
def test_categories_json_lists_the_nine_in_order_with_tokens() -> None:
    model = reg.load_json(PIPELINES / "scripts/architecture_explorer/model.json")
    cats = reg.categories(model)
    assert [c["key"] for c in cats] == [
        "media",
        "infra",
        "data",
        "security",
        "business",
        "knowledge",
        "home",
        "finance",
        "world",
    ]
    assert all(c["token"] == f"--cat-{c['key']}" and c["description"] for c in cats)
    placed = {
        r
        for c in model["children"]
        if c["id"] == "connectors"
        for d in c["children"]
        for r in [x.get("repo") for x in d["children"]]
        if r
    }
    assert placed >= {
        r["name"]
        for r in reg.load_json(
            PIPELINES / "scripts/architecture_explorer/registry.json"
        )["repositories"]
        if r["kind"] == "connector" and not r.get("archived")
    }


@pytest.mark.spec("SITE-FRONT-R024")
def test_every_connector_is_in_its_category_band_under_its_given_name() -> None:
    page = _catalog().connectors_index()
    assert (
        page.index('data-band="media"') < page.index("demo-mcp")
        and 'data-band="data"' not in page
    )  # an empty category has no band
    assert (
        page.count('<li class="cat-card lift"') == 2
        and 'href="/connectors/demo-mcp/"' in page
    )
    assert "Connects the Demo system" in page
    with_facts = _catalog(facts=TOOL_FACTS).connectors_index()
    assert "2 tools" in with_facts


@pytest.mark.spec("SITE-FRONT-R024")
def test_the_page_reads_without_a_script() -> None:
    page = _catalog().connectors_index()
    cards = re.findall(r'<li class="cat-card lift"[^>]*>', page)
    assert cards and not any("hidden" in c for c in cards)
    assert 'href="/connectors/media/"' in page


@pytest.mark.spec("SITE-FRONT-R025")
def test_the_page_carries_every_section_from_the_repository_data() -> None:
    facts = {
        "demo-mcp": {
            "version": "1.2.3",
            "archived": False,
            "tools_released": ["demo_list_items"],
            "tools_main": ["demo_list_items", "demo_add_item"],
            "effects": {"demo_list_items": "read", "demo_add_item": "write_safe"},
            "resources": ["items"],
            "spec_rows": 4,
        }
    }
    catalog = _catalog([_agent("demo-mcp", "operator", "Demo operator")], facts)
    page = catalog.connector_page(catalog.registry["connectors"][0])
    for anchor in (
        "what",
        "tools",
        "resources",
        "agents",
        "use-cases",
        "status",
        "specs",
        "install",
    ):
        assert f'id="{anchor}"' in page, anchor
    assert "next release" in page and "1.2.3" in page
    assert "git+https://github.com/Knuckles-Team/demo-mcp" in page
    assert (
        'href="/agents/demo-mcp/operator/"' in page
        and 'href="/use-cases/#uc-one"' in page
    )
    assert "4 requirement rows" in page and "1 of 2 on the default branch" in page


@pytest.mark.spec("SITE-FRONT-R025")
def test_only_the_source_link_leaves_the_site() -> None:
    catalog = _catalog([_agent("demo-mcp", "operator", "Demo operator")])
    page = catalog.connector_page(catalog.registry["connectors"][0])
    links = re.findall(r'<a [^>]*href="(https?://[^"]+)"[^>]*>', page)
    assert links == [
        "https://o.test/demo-mcp/",
        "https://github.com/Knuckles-Team/demo-mcp",
    ] or all(
        'target="_blank"'
        in re.search(rf'<a [^>]*href="{re.escape(h)}"[^>]*>', page).group(0)
        for h in links
        if "github.com" in h
    )
    source = re.search(r'<a [^>]*href="https://github.com[^"]+"[^>]*>', page).group(0)
    assert 'target="_blank"' in source and 'rel="noopener noreferrer"' in source
    docs = re.search(r'<a [^>]*href="https://o.test/demo-mcp/"[^>]*>', page).group(0)
    assert 'target="_self"' in docs


@pytest.mark.spec("SITE-FRONT-R025")
def test_a_section_without_data_is_omitted_and_listed() -> None:
    catalog = _catalog()
    page = catalog.connector_page(catalog.registry["connectors"][0])
    assert (
        'id="resources"' not in page
        and 'id="specs"' not in page
        and 'id="status"' not in page
    )
    assert any("resources" in line for line in catalog.unsourced) and any(
        "specs and rows" in line for line in catalog.unsourced
    )


@pytest.mark.spec("SITE-FRONT-R026")
def test_agents_are_grouped_by_category_then_by_connector_with_builtin_first() -> None:
    agents = [
        _agent("demo-mcp", "operator", "Demo operator"),
        _agent("arbora", "builtin-forge", "Forge", builtin=True),
        _agent("elsewhere", "x", "Stray"),
    ]
    page = _catalog(agents).agents_index()
    assert (
        page.index("Built into Arbora")
        < page.index("Media and entertainment")
        < page.index("Served elsewhere")
    )
    assert (
        'href="/connectors/demo-mcp/"' in page
        and 'href="/agents/demo-mcp/operator/"' in page
    )
    assert "3 agents" in page


@pytest.mark.spec("SITE-FRONT-R027")
def test_the_page_carries_every_section_from_the_prompt_document() -> None:
    agent = _agent("demo-mcp", "operator", "Demo operator")
    page = _catalog([agent]).agent_page(agent)
    for anchor in ("goal", "directive", "workflow", "approval", "never", "use-cases"):
        assert f'id="{anchor}"' in page, anchor
    assert (
        "Keep demo items tidy." in page
        and "Never delete." in page
        and "<code>demo_add_item</code>" in page
    )
    assert (
        'rel="noopener noreferrer">Prompt source' in page
        and 'href="/connectors/demo-mcp/"' in page
    )


@pytest.mark.spec("SITE-FRONT-R027")
def test_the_old_agent_address_opens_the_new_page() -> None:
    js = (ROOT / "use-cases/site/app.js").read_text(encoding="utf-8")
    assert 'location.replace("/agents/" + ag.id + "/")' in js


@pytest.mark.spec("SITE-FRONT-R028")
def test_every_breadcrumb_step_is_a_site_page_and_every_external_link_opens_a_new_tab() -> (
    None
):
    agent = _agent("demo-mcp", "operator", "Demo operator")
    catalog = _catalog([agent])
    for page in (
        catalog.connector_page(catalog.registry["connectors"][0]),
        catalog.agent_page(agent),
    ):
        crumbs = re.search(r'<nav class="cat-crumbs".*?</nav>', page, re.DOTALL).group(
            0
        )
        hrefs = re.findall(r'href="([^"]+)"', crumbs)
        assert hrefs and all(h.startswith("/") for h in hrefs)
        for tag in re.findall(r'<a [^>]*href="https?://[^"]+"[^>]*>', page):
            if "o.test" not in tag:
                assert 'target="_blank"' in tag and "noopener" in tag, tag


@pytest.mark.spec("SITE-FRONT-R028")
def test_back_keeps_the_filter() -> None:
    page = _catalog().connectors_index()
    assert (
        "history.replaceState" in page
        and "URLSearchParams" in page
        and "location.hash" in page
    )


@pytest.mark.spec("SITE-FRONT-R029")
def test_the_index_lists_every_connector_agent_use_case_and_project_by_given_name() -> (
    None
):
    agents = [_agent("demo-mcp", "operator", "Demo operator")]
    entries = _catalog(agents).search_index()["entries"]
    kinds = {(e["kind"], e["name"]) for e in entries}
    assert {
        ("connector", "demo-mcp"),
        ("connector", "lost-mcp"),
        ("agent", "Demo operator"),
        ("use case", "A use case"),
    } <= kinds
    assert all(e["url"] for e in entries)
    assert (
        next(e for e in entries if e["name"] == "demo-mcp")["url"]
        == "/connectors/demo-mcp/"
    )


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R030")
def test_the_manifest_hashes_match_and_every_category_has_a_token_in_light_and_dark(
    tmp_path: Path,
) -> None:
    manifest = catalog_pages.write_hub_assets(
        tmp_path, PIPELINES, ':root{--chart-1:x}\n:root[data-theme="dark"]{--chart-1:y}'
    )
    target = tmp_path / "assets/hub/v1"
    assert manifest["major"] == 1 and set(manifest["files"]) >= {
        "connector.css",
        "shell.js",
        "categories.json",
        "tokens.css",
    }
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((target / name).read_bytes()).hexdigest() == digest
    bundle = (target / "connector.css").read_text(encoding="utf-8")
    cats = json.loads((target / "categories.json").read_text(encoding="utf-8"))[
        "categories"
    ]
    assert all(f"{c['token']}:" in bundle for c in cats) and bundle.index(
        "--chart-1:x"
    ) < bundle.index(".cx-bar")


@pytest.mark.spec("SITE-FRONT-R031")
def test_the_tabs_move_only_through_the_shared_motion_library() -> None:
    css = (ROOT / "site/assets/catalog.css").read_text(encoding="utf-8")
    assert not re.search(
        r"@keyframes|animation\s*:|transition\s*:|cubic-bezier", css
    ), "no private easing or animation"
    catalog = _catalog([_agent("demo-mcp", "operator", "Demo operator")])
    page = catalog.connectors_index()
    assert (
        'data-motion="reveal"' in page
        and 'data-motion="stagger"' in page
        and "window.motion.transition" in page
    )
    detail = catalog.connector_page(catalog.registry["connectors"][0])
    assert detail.count('data-motion="reveal"') >= 4 and "press" in detail


@pytest.mark.spec("SITE-FRONT-R031")
def test_every_category_takes_one_hue_family_through_tokens_only() -> None:
    css = (ROOT / "site/assets/catalog.css").read_text(encoding="utf-8")
    tokens = (ROOT / "site/assets/tokens-v2.css").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", css), (
        "no raw colour in the page CSS"
    )
    for key in (
        "media",
        "infra",
        "data",
        "security",
        "business",
        "knowledge",
        "home",
        "finance",
        "world",
    ):
        assert f'[data-cat="{key}"]' in css and f"--cat-{key}:" in css
    for name in sorted(set(re.findall(r"var\((--cat-[a-z]+-[a-z-]+)\)", css))):
        assert f"{name}:" in tokens, f"{name} is not a design token"


@pytest.mark.spec("SITE-FRONT-R006")
def test_a_count_equal_to_the_fetch_page_size_is_refused_and_counts_come_from_facts() -> (
    None
):
    size = catalog_pages.TOOL_PAGE_SIZE
    assert size == 60
    names = [f"t{i}" for i in range(size)]
    catalog = _catalog(facts={"demo-mcp": {"tools_released": names}})
    with pytest.raises(ValueError, match="TOOL_COUNT_AT_PAGE_SIZE"):
        catalog.connectors_index()
    ok = _catalog(facts={"demo-mcp": {"tools_released": names[:-1]}}).connectors_index()
    assert "59 tools" in ok
    # a connector text carries no list that a count could be taken from
    copy_file = Path(__file__).parents[1] / "site/data/connector-copy.json"
    for entry in json.loads(copy_file.read_text(encoding="utf-8")):
        assert not any(isinstance(v, list) and len(v) == size for v in entry.values())
        assert "uses_tools" not in entry and "changes_data" not in entry
    # released tools win over the default branch, and the card says the same number as the page
    both = _catalog(
        facts={"demo-mcp": {"tools_released": ["a"], "tools_main": ["a", "b"]}}
    )
    assert "1 tool" in both.connectors_index()


@pytest.mark.spec("SITE-FRONT-R026")
def test_the_connector_count_is_the_numbers_document_and_a_disagreement_fails_the_build(
    tmp_path: Path,
) -> None:
    doc = {"repositories": {"connectors": 2}}
    ok = catalog_pages.Catalog(
        _registry(),
        copy=COPY,
        usecases=None,
        agents=[],
        details={},
        facts={},
        numbers=doc,
    )
    assert "Search 2 connectors" in ok.connectors_index()
    with pytest.raises(site_numbers.NumbersDisagree, match="NUMBERS_DISAGREE"):
        site_numbers.check({"repositories": {"connectors": 114}}, _registry())
    with pytest.raises(site_numbers.NumbersDisagree, match="NUMBERS_DISAGREE"):
        site_numbers.load(tmp_path)
    assert site_numbers.load(None) is None


@pytest.mark.spec("SITE-FRONT-R024")
def test_a_connector_without_a_released_tool_list_shows_no_count_never_a_scan_of_main() -> (
    None
):
    page = _catalog(
        facts={"demo-mcp": {"tools_main": ["only_native_tool"]}}
    ).connectors_index()
    assert (
        " tool"
        not in re.search(r'<li class="cat-card lift"[^>]*>.*?</li>', page, re.DOTALL)
        .group(0)
        .split("</p>")[-1]
    )
    assert "1 tool" not in page


def test_only_a_name_that_is_our_release_is_installed_from_the_package_index():
    indexed = json.loads(connector_docs.INDEXED.read_text(encoding="utf-8"))["packages"]
    assert "gitlab-api" in indexed
    assert connector_docs.install_command("gitlab-api") == "pip install gitlab-api"
    for name in ("lean-mcp", "trino-connector", "a-connector-nobody-listed"):
        assert name not in indexed
        assert connector_docs.install_command(name) == (
            f'pip install "{name} @ git+https://github.com/Knuckles-Team/{name}"'
        )


def test_the_documentation_of_an_unpublished_connector_names_its_repository():
    text = (
        "pip install lean-mcp\n"
        '| `mcp` | `pip install "lean-mcp[mcp]"` |\n'
        '"args": ["--from", "lean-mcp[mcp]", "lean-mcp"]\n'
        'pip install "lean-mcp @ git+https://github.com/Knuckles-Team/lean-mcp"\n'
        "pip install lean-mcp-extra\n"
    )
    source = "@ git+https://github.com/Knuckles-Team/lean-mcp"
    shown = connector_docs.own_source(text, "lean-mcp").splitlines()
    assert shown == [
        f'pip install "lean-mcp {source}"',
        f'| `mcp` | `pip install "lean-mcp[mcp] {source}"` |',
        f'"args": ["--from", "lean-mcp[mcp] {source}", "lean-mcp"]',
        f'pip install "lean-mcp {source}"',
        "pip install lean-mcp-extra",
    ]
    assert connector_docs.own_source("pip install gitlab-api", "gitlab-api") == (
        "pip install gitlab-api"
    )


def test_the_rendered_page_names_the_repository_and_a_project_keeps_its_own_words(
    tmp_path,
):
    (tmp_path / "README.md").write_text("# X\n\n    pip install lean-mcp\n")
    shown = connector_docs.render(tmp_path, "lean-mcp", connectors={"lean-mcp"})
    assert "pip install lean-mcp" not in shown["html"]
    assert "git+https://github.com/Knuckles-Team/lean-mcp" in shown["html"]
    (tmp_path / "README.md").write_text("# X\n\n    pip install medulla\n")
    shown = connector_docs.render(tmp_path, "medulla", connectors={"lean-mcp"})
    assert "pip install medulla" in shown["html"]
