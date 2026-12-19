"""The connector page renders the connector's released documentation (SITE-FRONT-R044)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import connector_docs
import test_catalog_pages as base

needs_markdown = pytest.mark.skipif(
    connector_docs.markdown is None,
    reason="the markdown package is installed by the Pages job",
)


def _tree(root: Path) -> Path:
    tree = root / "demo-mcp"
    (tree / "docs" / "usage").mkdir(parents=True)
    (tree / "README.md").write_text(
        "# Demo\n\nSee [install](docs/usage/install.md). <script>steal()</script>\n\n## Tools\n",
        encoding="utf-8",
    )
    (tree / "docs" / "index.md").write_text(
        "# Home\n\n[install](usage/install.md) [site](https://example.org) [gone](missing.md)\n\n## Part\n",
        encoding="utf-8",
    )
    (tree / "docs" / "usage" / "install.md").write_text(
        '# Install\n\n<img src=x onerror="steal()">\n\n```bash\npip install x\n```\n',
        encoding="utf-8",
    )
    (tree / "mkdocs.yml").write_text(
        "site_name: demo-mcp\nnav:\n  - Setup:\n    - Install: usage/install.md\n  - Home: index.md\n",
        encoding="utf-8",
    )
    return tree


@pytest.mark.spec("SITE-FRONT-R044")
@needs_markdown
def test_pages_become_sections_in_nav_order_with_a_contents_list(
    tmp_path: Path,
) -> None:
    docs = connector_docs.render(_tree(tmp_path), "demo-mcp")
    assert docs and docs["pages"] == 3
    ids = [
        i
        for i in __import__("re").findall(
            r'<section class="doc-section" id="([^"]+)"', docs["html"]
        )
    ]
    assert ids == ["doc-readme", "doc-usage-install", "doc-home"]
    assert (
        'href="#doc-usage-install"' in docs["toc"]
        and 'href="#doc-home--part"' in docs["toc"]
    )
    assert (
        connector_docs.slug("usage/index.md") == "usage"
        and connector_docs.slug("index.md") == "home"
    )


@pytest.mark.spec("SITE-FRONT-R044")
@needs_markdown
def test_links_between_pages_stay_on_the_page_and_other_sites_open_in_a_new_tab(
    tmp_path: Path,
) -> None:
    html = connector_docs.render(_tree(tmp_path), "demo-mcp")["html"]
    assert html.count('href="#doc-usage-install"') == 2
    assert (
        'href="https://example.org" target="_blank" rel="noopener noreferrer"' in html
    )
    assert 'href="#documentation"' in html


@pytest.mark.spec("SITE-FRONT-R044")
@needs_markdown
def test_scripts_and_handlers_in_a_connector_page_never_reach_the_hub(
    tmp_path: Path,
) -> None:
    html = connector_docs.render(_tree(tmp_path), "demo-mcp")["html"]
    assert (
        "<script" not in html
        and "steal()" not in html.replace("pip install x", "")
        and "onerror" not in html
    )


@pytest.mark.spec("SITE-FRONT-R044")
def test_the_slug_matches_the_redirect_the_connector_repository_publishes() -> None:
    import importlib.util
    import os

    expected = {
        "index.md": "home",
        "usage/index.md": "usage",
        "usage/install.md": "usage-install",
        "Release_Notes.md": "release-notes",
    }
    assert {k: connector_docs.slug(k) for k in expected} == expected

    path = (
        Path(os.environ.get("PIPELINES_ROOT", ""))
        / "pipelines_hooks/connector/redirects.py"
    )
    if not path.is_file():
        return
    spec = importlib.util.spec_from_file_location("redirects_under_test", path)
    redirects = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(redirects)
    for name in (
        "index.md",
        "usage/index.md",
        "usage/install.md",
        "Release_Notes.md",
        "a/B c.md",
    ):
        assert connector_docs.slug(name) == redirects.doc_slug(name)


@pytest.mark.spec("SITE-FRONT-R044")
@needs_markdown
def test_the_connector_page_shows_the_documentation_block_and_its_action(
    tmp_path: Path,
) -> None:
    catalog = base._catalog()
    catalog.docs = {"demo-mcp": connector_docs.render(_tree(tmp_path), "demo-mcp")}
    demo = catalog.by_id["demo-mcp"]
    page = catalog.connector_page(demo)
    assert (
        'id="documentation"' in page
        and 'class="doc-toc"' in page
        and 'href="#documentation"' in page
    )
    bare = base._catalog().connector_page(demo)
    assert 'id="documentation"' not in bare


@pytest.mark.spec("SITE-FRONT-R044")
@needs_markdown
def test_a_heading_link_that_misses_and_an_old_site_link_never_leave_a_broken_address(
    tmp_path: Path,
) -> None:
    tree = _tree(tmp_path)
    (tree / "README.md").write_text(
        "# Demo\n\n[a](#security--governance) [b](#tools)\n\n## Tools\n\n"
        "[old](https://knuckles-team.github.io/gone-project/deployment/) "
        "[mine](https://knuckles-team.github.io/demo-mcp/usage/) "
        "[tab](https://knuckles-team.github.io/agents/)\n",
        encoding="utf-8",
    )
    html = connector_docs.render(tree, "demo-mcp", {"demo-mcp"})["html"]
    assert 'href="#doc-readme"' in html and 'href="#doc-readme--tools"' in html
    assert "gone-project" not in html and ">old<" not in html.replace("old</", "old<")
    assert 'href="/connectors/demo-mcp/"' in html and 'href="/agents/"' in html


@needs_markdown
@pytest.mark.spec("SITE-FRONT-R044")
def test_a_connector_with_no_documentation_stops_the_build_and_is_named(
    tmp_path: Path,
) -> None:
    import build_site

    _tree(tmp_path)
    registry = {"connectors": [{"id": "demo-mcp"}, {"id": "bare-mcp"}]}
    with pytest.raises(SystemExit, match=r"CONNECTOR_DOCS_MISSING: bare-mcp"):
        build_site.connector_documentation(registry, {}, tmp_path, False)
    docs = build_site.connector_documentation(
        {"connectors": [{"id": "demo-mcp"}]}, {}, tmp_path, False
    )
    assert list(docs) == ["demo-mcp"]


@pytest.mark.spec("SITE-FRONT-R049")
@needs_markdown
def test_a_project_page_renders_its_pages_folder_and_a_missing_one_stops_the_build(
    tmp_path: Path,
) -> None:
    import build_site

    tree = tmp_path / "core-one"
    (tree / "pages").mkdir(parents=True)
    (tree / "README.md").write_text(
        "# Core\n\n[old](https://knuckles-team.github.io/core-one/)\n\n![logo](docs/assets/logo.png)\n",
        encoding="utf-8",
    )
    (tree / "pages" / "index.md").write_text(
        "# Home\n\n## Part\n\n![shot](img/shot.png)\n", encoding="utf-8"
    )
    registry = {
        "connectors": [],
        "projects": [
            {"id": "core-one", "page_url": "u"},
            {"id": "bare", "page_url": "u"},
        ],
    }
    with pytest.raises(SystemExit, match=r"PROJECT_DOCS_MISSING: bare"):
        build_site.project_documentation(registry, {}, tmp_path, False)
    registry["projects"].pop()
    docs = build_site.project_documentation(registry, {}, tmp_path, False)
    assert docs["core-one"]["pages"] == 2
    assert 'href="/projects/core-one/"' in docs["core-one"]["html"]
    html = docs["core-one"]["html"]
    assert (
        'src="https://raw.githubusercontent.com/Knuckles-Team/core-one/HEAD/docs/assets/logo.png"'
        in html
    )
    assert (
        'src="https://raw.githubusercontent.com/Knuckles-Team/core-one/HEAD/pages/img/shot.png"'
        in html
    )
