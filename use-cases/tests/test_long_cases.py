"""The long questions over many systems (ORG-CATALOGUE-R049)."""

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import long_cases

REGISTER = json.loads((ROOT / "data/long-questions.json").read_text())
CASES = json.loads((ROOT / "data/usecases-long.json").read_text())["use_cases"]


# spec: ORG-CATALOGUE-R049
def test_each_long_question_keeps_its_connectors_or_names_the_reason():
    assert len(REGISTER["questions"]) == 29
    assert long_cases.problems(REGISTER, CASES) == []
    most = max(len({s.get("connector") for s in c["steps"]} - {None}) for c in CASES)
    assert most >= 20


def test_a_lost_case_a_lost_connector_and_a_wrong_address_are_named():
    first = REGISTER["questions"][0]
    cases = copy.deepcopy(CASES)
    case = next(c for c in cases if c["id"] == first["case"])
    gone = first["connectors"][0]
    case["steps"] = [s for s in case["steps"] if s.get("connector") != gone]
    case["aliases"] = []
    named = long_cases.problems(REGISTER, cases)
    assert f"CONNECTOR_DROPPED_WITHOUT_REASON  {case['id']}: {gone}" in named
    assert any(n.startswith("OLD_ADDRESS_TO_SMALLER_CASE") for n in named)
    cases.remove(case)
    assert long_cases.problems(REGISTER, cases)[0].startswith("LONG_CASE_MISSING")


def test_independent_sources_are_read_at_the_same_time():
    for case in CASES:
        reads = [s for s in case["steps"] if s["kind"] == "read"]
        round_of: dict[str, int] = {}
        for step in case["steps"]:
            before = [round_of[p] for p in step["after"]]
            round_of[step["id"]] = 1 + max(before, default=0)
        rounds = [round_of[s["id"]] for s in reads]
        assert max(map(rounds.count, rounds)) >= len(reads) / 2, case["id"]


def _page_function(expression: str) -> object:
    """Runs functions of the page itself in node, over one large case."""
    script = (ROOT / "site/app.js").read_text()
    names = ("stepOf", "lanesOf", "agentsOf", "roundsFor", "togetherText")
    parts = [
        re.search(rf"^  function {name}\(.*?^  }}$", script, re.MULTILINE | re.DOTALL)[
            0
        ]
        for name in names
    ]
    case = max(CASES, key=lambda c: len(c["steps"]))
    steps = [
        {"id": s["id"], "n": n, "after": s["after"], "agent": s.get("agent", s["id"])}
        for n, s in enumerate(case["steps"], 1)
    ]
    source = "\n".join(
        [
            *parts,
            f"var c = {{steps: {json.dumps(steps)}, stages: []}};",
            "c.stages = roundsFor(c, Infinity);",
            f"console.log(JSON.stringify({expression}));",
        ]
    )
    done = subprocess.run(
        ["node", "-e", source], capture_output=True, text=True, check=True, timeout=20
    )
    return json.loads(done.stdout)


# spec: ORG-CATALOGUE-R049.30
def test_the_picture_of_a_large_case_shows_rounds_and_agents_side_by_side():
    assert "agents work at the same time" in _page_function("togetherText(c)")
    lanes = _page_function(
        "lanesOf(c, c.stages[0]).map(function (l) { return [l.key, l.ids.length]; })"
    )
    assert lanes[0][1] > 5
    assert len({key for key, _ in lanes}) == len(lanes)


# spec: ORG-CATALOGUE-R049.31
def test_fewer_agents_give_more_rounds_and_keep_every_dependency():
    steps = {s["id"]: s["after"] for s in _page_function("c.steps")}
    lengths = []
    for places in ("1", "4", "8", "Infinity"):
        rounds = _page_function(f"roundsFor(c, {places})")
        at = {step: n for n, ids in enumerate(rounds) for step in ids}
        assert set(at) == set(steps)
        assert all(at[p] < at[s] for s, after in steps.items() for p in after)
        assert places == "Infinity" or max(map(len, rounds)) <= int(places)
        lengths.append(len(rounds))
    assert lengths[0] == len(steps)
    assert lengths == sorted(lengths, reverse=True)
    assert lengths[0] > lengths[1] > lengths[-1]
