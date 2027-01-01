"""Every case names the agents that do its steps, and both sides link (ORG-CATALOGUE-R047)."""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

import build
import team


class _Sources:
    def __init__(self, root: Path, agents: dict[str, list[str]], released: set[str]):
        prompts = {}
        for stem, tools in agents.items():
            (root / f"{stem}.json").write_text(
                json.dumps({"agent": {"tools": tools}}), encoding="utf-8"
            )
            prompts[stem] = {"is_agent": stem != "sample", "path": f"{stem}.json"}
        self.exists = True
        self.prompts = lambda: prompts
        self.prompt_text = lambda stem: (root / f"{stem}.json").read_text("utf-8")
        kept = {s: p for s, p in prompts.items() if s in released}
        self.release = type(
            "T", (), {"exists": lambda _: True, "prompts": lambda _: kept}
        )()

    def repo(self, name):
        return self if name == "demo-mcp" else type("None_", (), {"exists": False})()


def _step(tool: str, **more) -> dict:
    return {"id": tool, "connector": "demo-mcp", "tool": tool, **more}


# spec: ORG-CATALOGUE-R047
def test_each_tool_step_gets_the_smallest_released_agent_that_lists_it(tmp_path):
    sources = _Sources(
        tmp_path,
        {
            "all": ["a", "b", "c", "d"],
            "ab": ["a", "b"],
            "new": ["a", "b"],
            "sample": ["a", "b"],
        },
        {"all", "ab"},
    )
    case = {"id": "x", "steps": [_step("a"), _step("b"), _step("c"), _step("nobody")]}
    team.assign({"use_cases": [case]}, sources)
    assert [s.get("agent") for s in case["steps"]] == ["demo-mcp/prompts/all"] * 3 + [
        None
    ]
    pair = {"id": "y", "steps": [_step("a"), _step("b")]}
    team.assign({"use_cases": [pair]}, sources)
    assert pair["agents"] == ["demo-mcp/prompts/ab"]
    before = json.dumps(pair)
    team.assign({"use_cases": [pair]}, sources)
    assert json.dumps(pair) == before


# spec: ORG-CATALOGUE-R047
def test_an_agent_named_by_hand_stays(tmp_path):
    sources = _Sources(tmp_path, {"all": ["a", "b", "c"], "ab": ["a", "b"]}, set())
    case = {
        "id": "x",
        "agents": ["demo-mcp/prompts/all"],
        "steps": [_step("a", agent="demo-mcp/prompts/all"), _step("b")],
    }
    team.assign({"use_cases": [case]}, sources)
    assert {s["agent"] for s in case["steps"]} == {"demo-mcp/prompts/all"}


# spec: ORG-CATALOGUE-R047
def test_a_case_without_an_agent_or_a_link_from_one_side_only_is_named():
    cases = [{"id": "x", "agents": [{"ref": "r"}]}, {"id": "y", "agents": []}]
    agents = [{"ref": "r", "usecases": []}, {"ref": "q", "usecases": [{"id": "x"}]}]
    found = build.one_way_links(cases, agents)
    assert [line.split("  ")[0] for line in found] == [
        "CASE_WITHOUT_AGENT",
        "AGENT_LINK_ONE_WAY",
        "AGENT_LINK_ONE_WAY",
    ]
    agents[0]["usecases"], agents[1]["usecases"] = [{"id": "x"}], []
    assert build.one_way_links(cases[:1], agents) == []


# spec: ORG-CATALOGUE-R047
def test_the_list_of_cases_links_each_agent_to_its_page():
    later = {"id": "demo-mcp/later", "name": "Later"}
    html = build.agent_links(
        [{"id": "demo-mcp/op", "name": "Operator"}, later], {"demo-mcp/op"}
    )
    assert "Later (planned)" in html and "demo-mcp/later/" not in html
    assert re.search(r'<a href="\.\./agents/demo-mcp/op/">Operator</a>', html)
