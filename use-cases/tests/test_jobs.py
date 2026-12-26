"""The concrete use cases of each agent (ORG-CATALOGUE-R046)."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

import jobs
import pytest

EFFECTS = {"demo_list_rewrites": "read", "demo_delete_rewrite": "destructive"}
TOOLS = [
    "demo_list_rewrites",
    "demo_add_rewrite",
    "demo_delete_rewrite",
    "demo_get_all_blocked_services",
    "demo_scene_overview",
]


def _document(tools: list[str]) -> dict:
    agent = {
        "way": "act",
        "agent": "demo-mcp/prompts/op",
        "connectors": ["demo-mcp"],
        "tools": tools,
    }
    ask = {
        "way": "ask",
        "connectors": ["demo-mcp"],
        "question": "Which rewrites are in Demo?",
        "tools": ["demo_list_rewrites"],
    }
    return {"systems": {"demo-mcp": "Demo"}, "cases": [agent, ask]}


def _sources():
    main = SimpleNamespace(tool_effects=lambda: EFFECTS)
    return SimpleNamespace(repo=lambda name: SimpleNamespace(main=main))


# spec: ORG-CATALOGUE-R046
def test_each_tool_of_an_agent_stands_in_a_question_a_person_would_ask():
    found = jobs.by_agent(_document(TOOLS), _sources(), {})["demo-mcp/prompts/op"]
    assert [j["question"] for j in found] == [
        "Show rewrites in Demo.",
        "Add or remove rewrites in Demo.",
        "Show blocked services in Demo.",
        "Use “scene overview” in Demo.",
        "Which rewrites are in Demo?",
    ]
    assert {t for j in found for t in j["tools"]} == set(TOOLS)
    assert found[1]["asks_first"] == ["demo_delete_rewrite"]


# spec: ORG-CATALOGUE-R046
def test_programs_side_by_side_are_named_and_a_word_is_not_said_twice():
    tools = [
        f"{p}_list_{t}"
        for p in ("alpha", "beta")
        for t in ["songs", "films", "books", "tags", "lists"]
    ]
    own = jobs.own_words("pair-suite", tools)
    found = jobs.jobs_of(tools, own, {}, jobs.ASKS, "Pair", jobs.parts_of(own, tools))
    assert "Show songs in Alpha (Pair)." in [j["question"] for j in found]
    assert jobs.subject_of(
        "systems_manager_file_list_files", jobs.own_words("systems-manager", [])
    ) == ("list", "files")


# spec: ORG-CATALOGUE-R046
def test_a_small_agent_gets_one_job_for_each_verb():
    found = jobs.by_agent(_document(TOOLS[:3]), _sources(), {})["demo-mcp/prompts/op"]
    assert [j["question"] for j in found][:3] == [
        "Show rewrites in Demo.",
        "Add rewrites in Demo.",
        "Remove rewrites in Demo.",
    ]


# spec: ORG-CATALOGUE-R046
def test_an_agent_with_fewer_than_three_stops_the_build():
    with pytest.raises(
        ValueError, match="AGENT_WITH_TOO_FEW_CASES: demo-mcp/prompts/op"
    ):
        jobs.by_agent(_document(["demo_add_rewrite"]), _sources(), {})
    written = {"demo-mcp/prompts/op": ["One?", "Two?"]}
    found = jobs.by_agent(_document(["demo_add_rewrite"]), _sources(), written)
    assert [j["question"] for j in found["demo-mcp/prompts/op"]] == [
        "One?",
        "Two?",
        "Add rewrite in Demo.",
    ]


# spec: ORG-CATALOGUE-R046
def test_a_question_for_an_unknown_agent_stops_the_build():
    with pytest.raises(
        ValueError, match="QUESTION_FOR_UNKNOWN_AGENT: gone-mcp/prompts/op"
    ):
        jobs.by_agent(_document(TOOLS), _sources(), {"gone-mcp/prompts/op": ["What?"]})


# spec: ORG-CATALOGUE-R046
def test_the_written_questions_have_the_known_form(tmp_path: Path):
    real = HERE.parent / "data" / jobs.QUESTIONS
    assert all(len(q) >= jobs.FEW for q in jobs.written_questions(real).values())
    other = tmp_path / "q.json"
    other.write_text(json.dumps({"schema": "other/1", "agents": {}}), encoding="utf-8")
    with pytest.raises(ValueError, match="AGENT_QUESTIONS_SCHEMA"):
        jobs.written_questions(other)
