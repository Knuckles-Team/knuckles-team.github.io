"""The front door: four paths, the agent index and the cold-start questions (SITE-FRONT-R016, R017)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site

DATA = json.loads((ROOT / "site/data/paths.json").read_text(encoding="utf-8"))
BASE = "https://example.test"
LOCAL = {"/": None}


def _text(url: str) -> str:
    """The text a page carries: a built fragment or the generated pages that hold the route."""
    name = {"/run/": "run", "/release/": "release", "/contribute/": "contribute"}.get(
        url
    )
    if name:
        return (ROOT / f"site/content/{name}.html").read_text(encoding="utf-8")
    return ""


# spec: SITE-FRONT-R016
def test_there_are_exactly_four_paths_each_with_who_first_step_and_leads():
    assert [p["id"] for p in DATA["paths"]] == ["use", "run", "develop", "release"]
    for p in DATA["paths"]:
        assert p["who"] and p["first"] and p["leads"]
        box = build_site.path_box(p["id"])
        assert p["who"] in box.replace("&#x27;", "'") or "Who this is for" in box
        assert "Where it leads" in box


# spec: SITE-FRONT-R016
def test_the_agent_index_lists_each_path_and_each_question_with_an_absolute_link():
    index_json, llms = build_site.agent_files(BASE)
    index = json.loads(index_json)
    assert [p["id"] for p in index["paths"]] == [p["id"] for p in DATA["paths"]]
    for link in [p["url"] for p in index["paths"]] + [
        q["go_to"] for q in index["questions"]
    ]:
        assert link.startswith(BASE + "/")
        assert link in llms


# spec: SITE-FRONT-R017
def test_every_cold_start_question_has_one_expected_page_in_the_agent_index():
    index = json.loads(build_site.agent_files(BASE)[0])
    asked = {q["question"]: q["go_to"] for q in index["questions"]}
    assert len(asked) == len(DATA["questions"]) >= 10
    for q in DATA["questions"]:
        assert asked[q["q"]] == BASE + q["url"]
    for needed in (
        "what is this",
        "run it",
        "owns",
        "add a connector",
        "publish",
        "open work",
    ):
        assert any(needed in q["q"].lower() for q in DATA["questions"]), needed


# spec: SITE-FRONT-R017
@pytest.mark.parametrize(
    "question",
    [
        q
        for q in DATA["questions"]
        if q["url"] in ("/run/", "/release/", "/contribute/")
    ],
)
def test_a_cold_start_page_carries_the_text_that_answers_its_question(question):
    assert re.search(
        re.escape(question["expect"]), _text(question["url"]), re.IGNORECASE
    )


SCENARIOS = json.loads(
    (ROOT / "tests/cold_start/scenarios.json").read_text(encoding="utf-8")
)["scenarios"]


# spec: SITE-FRONT-R017
def test_the_cold_start_scenarios_are_well_formed_and_cover_the_four_paths():
    ids = [s["id"] for s in SCENARIOS]
    assert len(ids) == len(set(ids)) >= 12
    routes = {p["url"] for p in DATA["paths"]}
    for s in SCENARIOS:
        assert s["task"] and s["landing"] and s["rubric"], s["id"]
        for item in s["rubric"]:
            assert item["fact"] and item["any"], s["id"]
            for rx in item["any"]:
                re.compile(rx)
        for bad in s.get("forbidden", []):
            re.compile(bad["rx"])
    landings = {u for s in SCENARIOS for u in s["landing"]}
    assert routes <= landings, routes - landings
    for needed in (
        "what-is-this",
        "prod-kubernetes",
        "add-connector",
        "publish-release",
    ):
        assert needed in ids


# spec: SITE-FRONT-R017
def test_the_cold_start_script_is_a_manual_check_and_is_not_run_by_ci():
    assert "cold_start_eval" not in (ROOT / ".github/workflows/tests.yml").read_text(
        encoding="utf-8"
    )
    assert "cold_start_eval" not in (ROOT / ".github/workflows/pages.yml").read_text(
        encoding="utf-8"
    )
    assert (ROOT / "scripts/cold_start_eval.py").is_file()


# spec: SITE-FRONT-R017
def test_an_answer_from_a_page_that_carries_it_passes_when_it_names_that_page():
    import cold_start_eval

    scenario = {
        "landing": ["/contribute/"],
        "answered_from": ["/"],
        "rubric": [{"fact": "names overstory", "any": ["overstory"]}],
    }
    pages = [{"url": "https://example.test/", "status": "200"}]
    cited = cold_start_eval.grade(
        scenario, {"pages": pages, "answer": "Overstory. Source: https://example.test/"}
    )
    assert cited["passed"]
    uncited = cold_start_eval.grade(scenario, {"pages": pages, "answer": "Overstory."})
    assert not uncited["passed"]
    elsewhere = cold_start_eval.grade(
        scenario,
        {
            "pages": [{"url": "https://example.test/use/", "status": "200"}],
            "answer": "Overstory. Source: https://example.test/use/",
        },
    )
    assert not elsewhere["passed"]


# spec: SITE-FRONT-R070
def test_the_contribute_page_spells_out_the_path_of_a_new_connector():
    text = _text("/contribute/")
    # The page names the builder skill and links to it.
    assert "connector-builder" in text
    assert "scion-sdk/blob/main/scion_sdk/skills/connector-builder/SKILL.md" in text
    # The overlap rule refuses a connector the fleet already covers.
    assert "OVERLAP_COVERED" in text
    assert "fewest connectors" in text
    # The brief, the generate command and the effect declaration are named.
    assert "scion-connector brief" in text
    assert "scion-connector new" in text
    assert "effect" in text
    # The repository's own gates run, and the owner approves before release.
    assert "gates" in text
    assert "approval" in text
    assert "regenerate" in text
    # The release step links to the release process.
    assert '/release/' in text
