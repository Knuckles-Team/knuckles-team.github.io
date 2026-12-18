"""The guides, the skills reference and the shared-facts check (SITE-FRONT-R013, R014)."""

from __future__ import annotations

import json
import re
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_guide_facts
import guides
import skills_reference

FACTS = tomllib.loads(
    (ROOT / "tests/fixtures/guide_facts.toml").read_text(encoding="utf-8")
)["fact"]


def _text(html: str) -> str:
    import re
    from html import unescape

    return unescape(re.sub(r"<[^>]+>", "", html))


import guide_plans
import record_guides

USE_REC = {
    "release": {"arbora": "9.9.9"},
    "recorded": "2026-01-02",
    "install": {"output": "mode: sandbox"},
    "connect": {"output": "installed"},
    "turns": [
        {
            "id": t["id"],
            "said": t["said"],
            "saw": "I found two records.\n\nOne is a bill.",
            "calls": [
                {
                    "tool": "arbora_find",
                    "input": {"intent": "records"},
                    "output": '{"ok": true}',
                }
            ],
        }
        for t in guide_plans.USE_TURNS
    ],
}
BUILD_REC = {
    "release": {"scion-sdk": "9.9.9"},
    "recorded": "2026-01-02",
    "routes": {
        "openapi": {
            "new": "petstore-connector: wrote 41 files",
            "tests": "27 passed",
            "tools": ["petstore_list_pets"],
            "seconds": 40,
        },
        "brief": {
            "new": "file-checksum-connector: wrote 41 files",
            "tests": "20 passed",
            "tools": ["file_checksum_hash_file"],
            "call": "digest",
            "seconds": 30,
        },
    },
}


@pytest.mark.spec("SITE-FRONT-R013")
def test_each_guide_answers_in_order_and_names_no_internal_process() -> None:
    use, build = guides.use_page(USE_REC), guides.build_page(BUILD_REC)
    for page in (use, build):
        assert page.count('class="g-step"') >= 3 and "data-copy" in page
        assert page.index("<h2") < page.index("g-more")  # depth comes last
        for word in ("test process", "re-recorded", "Run from the released package"):
            assert word not in page
    assert (
        use.index("Install and start")
        < use.index("Connect your assistant")
        < use.index("A first conversation")
    )
    for route in (
        "Connect a new system",
        "Create an agent or a skill",
        "Change the platform itself",
    ):
        assert route in build
    assert "Open the pull request" in build and "gh pr create" in build


@pytest.mark.spec("SITE-FRONT-R015")
def test_a_conversation_and_an_output_show_only_with_a_recording() -> None:
    bare = guides.use_page() + guides.build_page()
    assert (
        "A first conversation" not in bare
        and "What you should see" not in bare
        and "Recorded with" not in bare
    )
    assert "Install and start" in bare and "arbora-sandbox up" in re.sub(
        r"<[^>]+>", "", bare
    )
    full = guides.use_page(USE_REC) + guides.build_page(BUILD_REC)
    assert (
        "Recorded with arbora 9.9.9 on 2026-01-02." in full
        and "Recorded with scion-sdk 9.9.9" in full
    )
    assert "What the assistant sent" in full and "I found two records." in full
    assert (
        "27 passed" in full
        and "idempotency_key="
        not in _text(guides.use_page(USE_REC)).split("The exact calls")[0]
    )


@pytest.mark.spec("SITE-FRONT-R015")
def test_publishing_needs_a_complete_recording(tmp_path: Path) -> None:
    import build_site

    with pytest.raises(SystemExit, match="no recording"):
        build_site.load_recordings(tmp_path, True)
    (tmp_path / "use.json").write_text(
        json.dumps({**USE_REC, "turns": USE_REC["turns"][:2]}), encoding="utf-8"
    )
    (tmp_path / "build.json").write_text(json.dumps(BUILD_REC), encoding="utf-8")
    with pytest.raises(SystemExit, match="lacks a turn"):
        build_site.load_recordings(tmp_path, True)
    assert set(build_site.load_recordings(tmp_path, False)) == {"use", "build"}


@pytest.mark.spec("SITE-FRONT-R015")
def test_the_recording_script_reads_a_turn_and_holds_it_to_the_plan() -> None:
    stream = "\n".join(
        json.dumps(e)
        for e in (
            {
                "type": "text",
                "sessionID": "ses_1",
                "part": {
                    "type": "text",
                    "text": "Here is the plan, which files the bill under Household once you say yes.",
                },
            },
            {
                "type": "tool_use",
                "sessionID": "ses_1",
                "part": {
                    "type": "tool",
                    "tool": "arbora_write",
                    "state": {
                        "status": "completed",
                        "input": {"op": "x"},
                        "output": '{"meta": {"plan_ref": "p"}}',
                    },
                },
            },
        )
    )
    got = record_guides.parse_events(stream)
    assert got["session"] == "ses_1" and got["calls"][0]["tool"] == "arbora_write"
    turn = next(t for t in guide_plans.USE_TURNS if t["id"] == "preview")
    record_guides.check_turn(turn, got)
    approve = next(t for t in guide_plans.USE_TURNS if t["id"] == "approve")
    with pytest.raises(SystemExit, match="nothing was executed"):
        record_guides.check_turn(approve, got)
    with pytest.raises(SystemExit, match="credential"):
        record_guides.clean("token sk-abcdefghijklmnopqrstuv", Path("/x"), Path("/y"))


@pytest.mark.spec("SITE-FRONT-R013")
def test_a_command_is_shown_once_and_never_with_an_invented_name() -> None:
    page = _text(guides.use_page(USE_REC) + guides.build_page(BUILD_REC))
    assert "act(action=" not in page
    assert page.count("scion-connector new brief.yml") >= 2


@pytest.mark.spec("SITE-FRONT-R014")
def test_the_guides_carry_every_shared_fact_verbatim() -> None:
    text = _text(guides.use_page() + guides.build_page())
    assert check_guide_facts.check(FACTS, text) == []
    problems = check_guide_facts.check(
        [*FACTS, {"id": "x", "text": 'find(intent="not there")'}], text + "act(action=x"
    )
    assert any("missing fact x" in p for p in problems)
    assert any("forbidden" in p for p in problems)


@pytest.mark.spec("SITE-FRONT-R014")
def test_the_skills_reference_is_read_from_the_checkouts(tmp_path: Path) -> None:
    def skill(rel: str, name: str, desc: str) -> None:
        folder = tmp_path / rel
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: >-\n  {desc}\n  second line.\nlicense: MIT\n---\nbody\n",
            encoding="utf-8",
        )

    skill(
        "medulla/medulla/skills/medulla-development",
        "medulla-development",
        "Develop the engine.",
    )
    skill("medulla/connectors/x/skills/x-ops", "x-ops", "A connector skill.")
    skill("universal-skills/skills/host-upkeep", "host-upkeep", "Track patches.")
    projects = [
        {"slug": "medulla", "name": "Medulla"},
        {"slug": "universal-skills", "name": "Universal Skills"},
        {"slug": "tuig", "name": "Tuig"},
    ]
    groups = skills_reference.collect(tmp_path, projects)
    assert [g["slug"] for g in groups] == ["medulla", "universal-skills"]
    assert [s["name"] for s in groups[0]["skills"]] == ["medulla-development"]
    assert groups[0]["skills"][0]["description"] == "Develop the engine. second line."
    page = skills_reference.render(groups)
    assert "2 skills across 2 projects" in page and 'href="/skills/medulla/"' in page
    assert "<code>medulla-development</code>" not in page
    project = skills_reference.render_project(groups[0])
    assert 'id="sk-q"' in project and "<code>medulla-development</code>" in project
    assert "<code>x-ops</code>" not in project


@pytest.mark.spec("SITE-FRONT-R014")
def test_the_facts_check_runs_over_a_built_tree(tmp_path: Path) -> None:
    for name, html in (("use", guides.use_page()), ("build", guides.build_page())):
        (tmp_path / name).mkdir()
        (tmp_path / name / "index.html").write_text(html, encoding="utf-8")
    assert (
        check_guide_facts.main(
            [str(ROOT / "tests/fixtures/guide_facts.toml"), str(tmp_path)]
        )
        == 0
    )


@pytest.mark.spec("SITE-FRONT-R014")
def test_a_skill_shows_its_first_sentence_and_keeps_the_rest_on_expand() -> None:
    long = (
        "Develop the engine without creating sprawl. Triggers on a crate, a gate or a helper. "
        + "x" * 10
    )
    first, rest = skills_reference.summary(long)
    assert first == "Develop the engine without creating sprawl." and rest.startswith(
        "Triggers on"
    )
    cut, more = skills_reference.summary("A" * 100 + " " + "word " * 40)
    assert len(cut) <= 164 and cut.endswith("...") and more
    assert skills_reference.says_what_it_does(first)
    assert not skills_reference.says_what_it_does(
        "Use when the user asks for something about notebooks."
    )
    row = skills_reference._row({"name": "x", "description": long, "legacy": False})
    assert "<details" in row and "Triggers on" in row.split("<details")[1]


@pytest.mark.spec("SITE-FRONT-R001")
def test_project_cards_fill_every_row() -> None:
    import build_site

    for count in range(1, 15):
        spans = build_site.row_spans(count)
        assert len(spans) == count
        row = 0
        for span in spans:
            row += span
            assert row <= 12
            row %= 12
        assert row == 0, f"{count} cards leave a short row"


@pytest.mark.spec("SITE-FRONT-R015")
def test_a_guide_without_a_recording_says_it_ships_with_the_next_release() -> None:
    assert "ships with the next release" in guides.use_page()
    assert "ships with the next release" in guides.build_page()
    assert "ships with the next release" not in guides.use_page(
        {"install": {"output": "ok"}, "turns": []}
    )


@pytest.mark.spec("SITE-FRONT-R038")
def test_the_use_guide_uses_the_shared_content_width_classes():
    page = guides.use_page(None)
    assert (
        page.count('class="g-head"') >= 4
    )  # every section keeps its title and lede in one rail
    assert 'class="g-get" data-motion="stagger"' in page
    css = (ROOT / "site/assets/pages-v2.css").read_text(encoding="utf-8")
    assert ".hub { width: var(--content)" in css
    assert ".hub-section.guide { max-width: none" in css


@pytest.mark.spec("SITE-FRONT-R039")
def test_the_build_guide_declares_wide_screen_columns():
    css = (ROOT / "site/assets/pages-v2.css").read_text(encoding="utf-8")
    wide = css[css.index("@media (min-width: 1600px)") :]
    assert "repeat(2, minmax(0, 1fr))" in wide and "g-steps" in wide
    page = guides.build_page(None)
    assert 'class="g-routes" data-motion="stagger"' in page
