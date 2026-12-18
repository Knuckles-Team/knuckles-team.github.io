"""A tiny fetched-sources tree and a small use-case document for the tests.

The tree mirrors what ``tools/fetch_sources.py`` writes: one directory per
repository with ``meta.json`` and a ``main`` and a ``release`` tree. The demo
connector has a released read tool, a released delete tool and a read tool that
exists on main only.
"""

import copy
import json
from pathlib import Path

PREVIEW = "preview first. Resubmit the returned `plan_ref` with `execute=true`."
GUARD = "Destructive or state-changing tools need the person's explicit agreement first: demo_delete_thing"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _repo(root: Path, name: str, release: bool = True) -> Path:
    base = root / name
    _write(
        base / "meta.json",
        json.dumps(
            {
                "archived": False,
                "default_branch": "main",
                "main_sha": "a" * 40,
                "release_tag": "1.0.0" if release else "",
            }
        ),
    )
    (base / "main").mkdir(parents=True, exist_ok=True)
    if release:
        (base / "release").mkdir(parents=True, exist_ok=True)
    return base


def build_sources(root: Path) -> Path:
    contract = 'STEPS = [ToolStep("demo_get_things"), ToolStep("demo_delete_thing")]\n'
    prompt = {
        "agent": {
            "guardrails": {
                "never": ["Delete a thing without asking."],
                "approval_required": ["demo_delete_thing"],
            }
        },
        "identity": {"role": "Demo steward", "goal": "Look after the demo things."},
        "tools": ["demo_get_things", "demo_delete_thing"],
        "instructions": {
            "core_directive": "You look after demo things.",
            "workflow": ["read the things"],
            "guardrails": [GUARD],
        },
    }
    demo = _repo(root, "demo-agent")
    for tree, extra in (
        ("main", '\nToolStep("demo_get_newer_things")\n'),
        ("release", ""),
    ):
        pkg = demo / tree / "demo_agent"
        _write(pkg / "connector_contracts.py", contract + extra)
        _write(pkg / "prompts" / "demo-steward.json", json.dumps(prompt))
        _write(pkg / "prompts" / "demo-spare.json", json.dumps(prompt))
        _write(
            pkg / "ontology" / "demo.ttl",
            ":Thing a owl:Class ; rdfs:subClassOf :Record .\n",
        )
        # a tool family large enough to be recognised, so contracts alone decide
    arbora = _repo(root, "arbora")
    for tree in ("main", "release"):
        _write(
            arbora
            / tree
            / "arbora"
            / "skills"
            / "graph-runtime-and-governance"
            / "SKILL.md",
            PREVIEW + "\n",
        )
        _write(
            arbora / tree / "tests" / "test_ops.py",
            'ASKED = "demo.ask"\nOTHER = "demo.write"\nSCH = ["schedules.create", "schedules.runs"]\n',
        )
        _write(
            arbora / tree / "arbora" / "builtin_agents" / "catalog.json",
            json.dumps(
                {"agents": [{"prompt": "demo-steward", "triggers": ["weekly audit"]}]}
            ),
        )
        _write(
            arbora / f"operations-{tree}.json",
            json.dumps(
                {
                    "demo.ask": {"effect": "read", "scopes": ["demo:read"]},
                    "demo.write": {"effect": "write", "scopes": ["demo:write"]},
                    "demo.unnamed": {"effect": "read", "scopes": ["demo:read"]},
                    "schedules.create": {
                        "effect": "write",
                        "scopes": ["loops:control"],
                    },
                    "schedules.runs": {"effect": "read", "scopes": ["loops:read"]},
                }
            ),
        )
    medulla = _repo(root, "medulla")
    for tree in ("main", "release"):
        (medulla / tree / "crates" / "medulla-federation").mkdir(
            parents=True, exist_ok=True
        )
        _write(
            medulla
            / tree
            / "crates"
            / "medulla-protocol-types"
            / "src"
            / "protocol"
            / "method"
            / "method_01.rs",
            "macro_rules! m {\n    DemoAsk {\n        q: String,\n    },\n\n    DemoUntested {\n        q: String,\n    },\n}\n",
        )
        _write(
            medulla
            / tree
            / "crates"
            / "medulla-server-served-tests"
            / "src"
            / "tests.rs",
            "fn asks() { send(Method::DemoAsk { q: 1 }); }\n",
        )
    scion = _repo(root, "scion-sdk")
    for tree in ("main", "release"):
        (scion / tree / "scion_sdk").mkdir(parents=True, exist_ok=True)
    return root


CASE = {
    "id": "demo",
    "aliases": ["uc-q99"],
    "owner": False,
    "title": "Tidy the demo things",
    "question": "Which demo things are stale, and remove them?",
    "asked_by": "A demo user",
    "who": ["ops"],
    "wants": ["fix"],
    "summary": "Read the things, decide, remove after approval.",
    "steps": [
        {
            "id": "a",
            "kind": "read",
            "label": "Read the things",
            "short": "the things",
            "connector": "demo-agent",
            "tool": "demo_get_things",
            "records": "Thing",
            "agent": "demo-agent/prompts/demo-steward",
            "after": [],
        },
        {
            "id": "b",
            "kind": "read",
            "label": "Read the engine view",
            "short": "the view",
            "engine": {
                "crate": "medulla-federation",
                "label": "Asking systems at once",
                "served": "DemoAsk",
            },
            "after": [],
        },
        {
            "id": "c",
            "kind": "reason",
            "label": "Decide what is stale",
            "short": "the decision",
            "agent": "demo-agent/prompts/demo-steward",
            "after": ["a", "b"],
        },
        {
            "id": "d",
            "kind": "act",
            "label": "Remove the stale things",
            "short": "the removal",
            "connector": "demo-agent",
            "tool": "demo_delete_thing",
            "agent": "demo-agent/prompts/demo-steward",
            "after": ["c"],
        },
    ],
    "joins": [],
    "approvals": [
        {
            "step": "d",
            "label": "Remove things",
            "who": "you, the person who asked",
            "rules": [
                {
                    "repo": "arbora",
                    "path": "arbora/skills/graph-runtime-and-governance/SKILL.md",
                    "quote": PREVIEW,
                    "label": "Arbora shows a preview first",
                    "plain": "Arbora shows you a preview of the change first. Nothing is applied until you confirm it.",
                },
                {
                    "repo": "demo-agent",
                    "path": "demo_agent/prompts/demo-steward.json",
                    "quote": GUARD,
                },
            ],
        }
    ],
    "agents": ["demo-agent/prompts/demo-steward"],
    "answer": {
        "intro": "Two things are stale.",
        "statements": [
            {"text": "Two things are older than a year.", "from": ["a"]},
            {"text": "Removal is proposed, not done.", "from": ["c"]},
        ],
    },
    "run_note": "Works with the demo connector.",
}

DOC = {
    "schema": 2,
    "who": [{"id": "ops", "label": "IT operations"}],
    "wants": [{"id": "fix", "label": "Fix a problem"}],
    "systems": {
        "demo-agent": {"name": "Demo", "what": "demo things"},
        "medulla": {"name": "Medulla", "what": "the engine"},
        "arbora": {"name": "Arbora", "what": "the front door"},
    },
    "use_cases": [CASE],
}


def doc_with(**changes) -> dict:
    doc = copy.deepcopy(DOC)
    doc["use_cases"][0].update(changes)
    return doc


def write_doc(path: Path, doc: dict) -> Path:
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path
