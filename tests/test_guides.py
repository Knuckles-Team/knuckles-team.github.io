"""The guides, the skills reference and the shared-facts check (SITE-FRONT-R013, R014)."""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_guide_facts  # noqa: E402
import guides  # noqa: E402
import skills_reference  # noqa: E402

FACTS = tomllib.loads(
    (ROOT / "tests/fixtures/guide_facts.toml").read_text(encoding="utf-8")
)["fact"]


def _text(html: str) -> str:
    from html import unescape
    import re

    return unescape(re.sub(r"<[^>]+>", "", html))


@pytest.mark.spec("SITE-FRONT-R013")
def test_each_guide_answers_in_order_and_marks_what_was_recorded_in_a_test_process() -> (
    None
):
    use, build = guides.use_page(), guides.build_page()
    for page in (use, build):
        assert page.count('class="g-step"') >= 3 and "data-copy" in page
        assert page.index("<h2") < page.index("g-more")  # depth comes last
    assert "What you get" in use and "The shortest path" in use
    assert "One session, start to finish" in use
    assert use.count("re-recorded against the deployed server") >= 2
    for route in (
        "Connect a new system",
        "Create an agent or a skill",
        "Change the platform itself",
    ):
        assert route in build
    assert "Build a connector for anything" in build


@pytest.mark.spec("SITE-FRONT-R013")
def test_a_command_is_shown_once_and_never_with_an_invented_name() -> None:
    page = _text(guides.use_page() + guides.build_page())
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
    assert "2 skills across 2 projects" in page and 'id="sk-q"' in page
    assert "<code>x-ops</code>" not in page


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
