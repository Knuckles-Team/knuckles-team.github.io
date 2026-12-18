"""The older cases are concrete scenarios, and every old address opens a case (ORG-CATALOGUE-R019, R020)."""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))

import pytest
import verify
from fixture import build_sources, doc_with, write_doc

DATA = HERE.parent / "data"

# The cases of the original question list: the owner cases and the three older cases with an old address in another file.
OLDER = {
    "incident-to-projects",
    "shopping-list-from-meal-plan",
    "code-behind-incident",
    "hand-a-task-to-agents",
    "research-from-many-sources",
    "paper-trade-recommendation",
    "muscle-gain-plan",
    "cut-and-cardio-plan",
    "check-a-proof",
    "host-health-and-fix",
    "small-business-month-end",
    "triage-and-heal",
    "agents-never-exceed-capacity",
    "code-graphs-and-neural-development",
    "ecosystem-improves-itself",
    "connector-prompts-in-the-standard-lists",
    "plan-the-week-of-meals",
    "tidy-the-file-tree",
    "secrets-behind-a-repository",
    "offboard-a-person",
    "release-readiness",
    "triage-issues-and-vulnerabilities",
    "unhealthy-workloads",
    "triage-my-feeds",
    "find-and-queue-papers",
    "seal-competitor-pages",
    "virtual-graph-across-systems",
    "notice-against-the-law",
    "home-infra-triage",
    "where-processes-stall",
}



@pytest.fixture(scope="module")
def doc():
    return verify.load_doc(DATA)


@pytest.fixture(scope="module")
def cases(doc):
    return {c["id"]: c for c in doc["use_cases"]}


def words(text: str) -> int:
    return len(re.findall(r"\w+", text))


# spec: ORG-CATALOGUE-R019
def test_each_older_case_is_a_scenario_with_a_role_a_situation_and_a_prompt(
    doc, cases
):
    assert OLDER <= set(cases)
    names = {k: v["name"] for k, v in doc["systems"].items()}
    questions = [c["question"].strip().lower() for c in doc["use_cases"]]
    assert len(questions) == len(set(questions)), "each case has its own prompt"
    for cid in sorted(OLDER):
        case = cases[cid]
        scene = case.get("situation", "")
        assert words(scene) >= 60, f"{cid}: the situation is a scene, not a label"
        assert words(case["asked_by"]) >= 3, f"{cid}: a role with its setting"
        assert words(case["question"]) >= 12, f"{cid}: the prompt is in plain words"
        # the situation names every connector the steps use, by the name people know
        for key in {s["connector"] for s in case["steps"] if s.get("connector")}:
            assert names[key].lower() in scene.lower(), f"{cid}: {names[key]}"
        # the situation walks the steps: it says who is asked before any change
        if any(s["kind"] == "act" for s in case["steps"]):
            assert re.search(r"\bask|approv", scene.lower()), cid


# spec: ORG-CATALOGUE-R019
def test_a_planned_part_is_named_in_the_situation_and_nothing_private_is(doc, cases):
    for cid in sorted(OLDER):
        case = cases[cid]
        scene = case["situation"]
        if any(s.get("planned") for s in case["steps"]):
            assert "Not yet released" in scene, f"{cid} hides its planned part"
        text = json.dumps(case, ensure_ascii=False)
        assert not verify.PRIVATE.search(text), cid
        assert not re.search(r"[\w.]+@[\w.]+", text.replace("@example", "")), cid
        assert not re.search(r"https?://(?!example\.)", scene), cid


# spec: ORG-CATALOGUE-R019
def test_a_situation_that_makes_a_general_promise_is_refused(tmp_path):
    sources = build_sources(tmp_path / "src")
    doc = doc_with(situation="The assistant only reads and never changes anything.")
    report, _ = verify.verify(write_doc(tmp_path / "d.json", doc), sources)
    assert "GENERAL_PROMISE" in {e["code"] for e in report.errors}
    ok = doc_with(situation="A tenant keeps a letter and asks what it says.")
    report, _ = verify.verify(write_doc(tmp_path / "ok.json", ok), sources)
    assert not {e["code"] for e in report.errors}
