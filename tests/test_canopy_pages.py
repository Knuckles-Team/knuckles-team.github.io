"""The Canopy views beside the map and the one account of the numbers (SITE-FRONT-R060 to R069)."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))
import canopy_fixture
import canopy_pages
import site_numbers
import status_split

PIPELINES = Path(os.environ.get("PIPELINES_ROOT", ROOT.parent / "generator"))
needs_pipelines = pytest.mark.skipif(
    not (PIPELINES / "scripts/site_shell.py").is_file(),
    reason="PIPELINES_ROOT is not a pipelines checkout",
)
PATHS = json.loads((ROOT / "site/data/paths.json").read_text(encoding="utf-8"))


def _text(page: str) -> str:
    main = re.search(r"<main.*</main>", page, re.DOTALL)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", main.group(0) if main else page))


def _listed(build_site, tmp_path: Path, monkeypatch) -> int:
    """How many connectors the directory lists for the pipelines checkout at hand."""
    out = tmp_path / "probe"
    try:
        build_site.build(
            PIPELINES,
            out,
            base="http://localhost:9",
            offline=True,
            status=None,
            usecases=None,
            videos=None,
            canopy=None,
        )
    finally:
        pass
    return len(
        json.loads((out / "ecosystem.json").read_text(encoding="utf-8"))["connectors"]
    )


def _site(tmp_path: Path, monkeypatch, **kw) -> Path:
    import build_site

    monkeypatch.setattr(
        build_site, "_tokens", lambda pipelines: ":root{--background:#eee}"
    )
    listed = _listed(build_site, tmp_path, monkeypatch)
    canopy = canopy_fixture.build(
        tmp_path / "canopy",
        numbers=kw.pop("numbers", None) or canopy_fixture.with_connectors(listed),
    )
    out = tmp_path / "out"
    build_site.build(
        PIPELINES,
        out,
        base="http://localhost:9",
        offline=True,
        status=None,
        usecases=None,
        videos=None,
        canopy=canopy,
        **kw,
    )
    return out


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R060")
def test_a_directory_that_disagrees_with_the_numbers_document_fails_the_build(
    tmp_path: Path, monkeypatch
) -> None:
    import build_site

    monkeypatch.setattr(build_site, "_tokens", lambda pipelines: "")
    canopy = canopy_fixture.build(
        tmp_path / "canopy", numbers=canopy_fixture.with_connectors(3)
    )
    with pytest.raises(SystemExit, match="NUMBERS_DISAGREE"):
        build_site.build(
            PIPELINES,
            tmp_path / "out",
            base="http://localhost:9",
            offline=True,
            status=None,
            usecases=None,
            videos=None,
            canopy=canopy,
        )


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R060")
def test_the_home_page_and_the_directory_print_the_counts_of_the_numbers_document(
    tmp_path: Path, monkeypatch
) -> None:
    out = _site(tmp_path, monkeypatch)
    numbers = json.loads(
        (tmp_path / "canopy/export/numbers.json").read_text(encoding="utf-8")
    )
    home = _text((out / "index.html").read_text(encoding="utf-8"))
    directory = _text((out / "connectors/index.html").read_text(encoding="utf-8"))
    assert site_numbers.canopy_tile(numbers) in home
    assert (
        f"{numbers['repositories']['connectors']} connectors in the directory"
        in directory
    )
    assert "1 more repository with specs is not listed yet" in directory


@pytest.mark.spec("SITE-FRONT-R061")
def test_the_status_page_states_its_scope_and_the_all_repository_totals() -> None:
    import test_status_split

    report = test_status_split._report({"alpha": 3}).replace(
        "<p>Totals.</p>", "<p><strong>3 specs</strong> · Delivery: x</p>"
    )
    pages = status_split.split(report, canopy_fixture.NUMBERS)
    text = _text(pages["status/index.html"])
    assert "Read in detail below: 3 specs" in text
    assert "Counted from 4 repositories and 8 requirement rows" in text
    assert (
        "All repositories (3)" in text and "Connectors in the directory (0)" not in text
    )
    assert "not measured" in text
    assert "/architecture/open/" in pages["status/index.html"]
    assert (
        status_split.split(report)["status/index.html"].count("All repositories") == 0
    )


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R062")
def test_every_view_carries_the_bar_and_the_map_keeps_its_address(
    tmp_path: Path, monkeypatch
) -> None:
    out = _site(tmp_path, monkeypatch)
    views = canopy_pages.views()
    assert [v["id"] for v in views] == [
        "tour",
        "map",
        "program",
        "constitution",
        "metrics",
        "releases",
        "open",
    ]
    pages = [out / "architecture/index.html"] + [
        out / v["href"].strip("/") / "index.html" for v in views if v["id"] != "map"
    ]
    for page in pages:
        text = page.read_text(encoding="utf-8")
        assert text.count('class="canopy-bar"') == 1, page
        for v in views:
            assert f'href="{v["href"]}"' in text
    assert "const PAYLOAD" in (out / "architecture/index.html").read_text(
        encoding="utf-8"
    )
    assert (
        canopy_pages.inject_bar(
            canopy_pages.inject_bar('<div class="app"></div>')
        ).count('class="canopy-bar"')
        == 1
    )


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R063")
def test_the_tour_has_seven_steps_that_open_the_map_and_an_unknown_part_is_refused(
    tmp_path: Path, monkeypatch
) -> None:
    out = _site(tmp_path, monkeypatch)
    text = (out / "architecture/tour/index.html").read_text(encoding="utf-8")
    assert text.count('class="tour-step"') == 8  # seven steps and the flows card
    assert 'href="/architecture/#node=arbora"' in text and "Never owns:" in text
    bad = tmp_path / "tour.json"
    bad.write_text(
        json.dumps(
            {
                "steps": [
                    {
                        "id": "x",
                        "title": "X",
                        "node": "nowhere",
                        "nodes": [],
                        "text": "t",
                        "owns": "o",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(canopy_pages, "TOUR", bad)
    with pytest.raises(canopy_pages.CanopyViewRefused, match="TOUR_STEP_UNRESOLVED"):
        canopy_pages.tour(
            tmp_path / "canopy", canopy_fixture.NUMBERS, {"tree": canopy_fixture.TREE}
        )


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R064")
def test_the_program_view_lists_each_repository_and_each_family_with_its_counts(
    tmp_path: Path, monkeypatch
) -> None:
    out = _site(tmp_path, monkeypatch)
    index = _text((out / "architecture/program/index.html").read_text(encoding="utf-8"))
    assert "Status is computed, never written" in index
    assert (
        "alpha" in index
        and "c-one" in index
        and "Families where tasks disagree" in index
    )
    repo = (out / "architecture/program/alpha/index.html").read_text(encoding="utf-8")
    assert (
        "Core family" in repo and "1 of 6" in _text(repo) and "tasks disagree" in repo
    )
    assert "https://github.com/Knuckles-Team/alpha/tree/HEAD/specs/core-family" in repo


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R065")
def test_the_constitution_view_lists_articles_with_gates_and_marks_a_repository_behind(
    tmp_path: Path, monkeypatch
) -> None:
    out = _site(tmp_path, monkeypatch)
    text = _text(
        (out / "architecture/constitution/index.html").read_text(encoding="utf-8")
    )
    assert "version 1.15.0" in text and "Specs first" in text and "spec" in text
    assert "1 repositories inherit an older version" in text and "behind" in text


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R066")
def test_the_metrics_view_separates_measured_figures_from_those_with_no_record(
    tmp_path: Path, monkeypatch
) -> None:
    out = _site(tmp_path, monkeypatch)
    text = _text((out / "architecture/metrics/index.html").read_text(encoding="utf-8"))
    measured, _, missing = text.partition("Not measured yet")
    assert "42.9%" in measured and "Lead time" not in measured
    assert (
        "Lead time" in missing
        and "release ledger" in missing
        and "no record" in missing
    )


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R067")
def test_the_open_work_view_orders_rows_into_bundles_that_link_to_the_map(
    tmp_path: Path, monkeypatch
) -> None:
    out = _site(tmp_path, monkeypatch)
    page = (out / "architecture/open/index.html").read_text(encoding="utf-8")
    text = _text(page)
    assert "4 rows are open" in text and "1 are ready to start" in text
    assert 'href="/architecture/#row=ALPHA-R002"' in page


@pytest.mark.spec("SITE-FRONT-R068")
def test_a_cold_start_question_reaches_each_view() -> None:
    asked = {q["url"]: q["expect"] for q in PATHS["questions"]}
    for url in (
        "/architecture/open/",
        "/architecture/constitution/",
        "/architecture/program/",
        "/architecture/metrics/",
    ):
        assert url in asked
    ids = {
        s["id"]
        for s in json.loads(
            (ROOT / "tests/cold_start/scenarios.json").read_text(encoding="utf-8")
        )["scenarios"]
    }
    assert {
        "where-is-it-proven",
        "which-rules-apply",
        "which-numbers-are-measured",
    } <= ids
    assert "/status/#open-work" not in json.dumps(PATHS)


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R069")
def test_the_releases_view_shows_each_phase_with_its_scenario(
    tmp_path: Path, monkeypatch
) -> None:
    out = _site(tmp_path, monkeypatch)
    text = _text((out / "architecture/releases/index.html").read_text(encoding="utf-8"))
    assert (
        "P1: Loop" in text
        and "ALPHA-R006.1" in text
        and "not run" in text
        and "2 of 4 (50%)" in text
    )
    assert "3 rows are not scheduled" in text


@pytest.mark.spec("SITE-FRONT-R060")
def test_the_command_line_parses_and_names_the_canopy_option_once(capsys) -> None:
    import build_site

    with pytest.raises(SystemExit) as stop:
        build_site.main(["--help"])
    assert stop.value.code == 0
    assert capsys.readouterr().out.count("  --canopy CANOPY") == 1


@needs_pipelines
@pytest.mark.spec("SITE-FRONT-R048")
def test_every_page_header_lists_the_same_tabs_and_the_map_marks_canopy(
    tmp_path: Path, monkeypatch
) -> None:
    import canopy_fixture

    real = canopy_fixture.build

    def with_header(root, **kw):
        out = real(root, **kw)
        page = out / "index.html"
        page.write_text(
            page.read_text(encoding="utf-8").replace(
                "<body>",
                '<body><header class="sx-header sx-wide" data-sx-header><nav class="sx-nav" data-sx-nav>'
                '<a class="sx-link" href="/architecture/">Canopy</a></nav></header>',
                1,
            ),
            encoding="utf-8",
        )
        return out

    monkeypatch.setattr(canopy_fixture, "build", with_header)
    out = _site(tmp_path, monkeypatch)
    tabs: dict[str, list[str]] = {}
    for page in sorted(out.rglob("index.html")):
        html = page.read_text(encoding="utf-8")
        nav = re.search(
            r'<nav class="sx-nav"[^>]*data-sx-nav>(.*?)</nav>', html, re.DOTALL
        )
        if nav:
            tabs[page.relative_to(out).as_posix()] = re.findall(
                r'<a class="sx-link" href="([^"]+)"', nav.group(1)
            )
    assert "architecture/index.html" in tabs and len(tabs) > 20
    assert "/agents/" in tabs["architecture/index.html"]
    assert {tuple(v) for v in tabs.values()} == {tuple(tabs["architecture/index.html"])}
    arch = (out / "architecture/index.html").read_text(encoding="utf-8")
    assert re.search(r'href="/architecture/"[^>]*aria-current="page"', arch)
    assert "sx-wide" not in arch
