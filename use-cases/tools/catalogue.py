"""The published use-case catalogue: one versioned document and its JSON Schema.

build.py writes both in the same run as the page, from the same verified data;
nothing here is typed by hand and nothing is committed. Other programs read
this document instead of the page: it names, per use case, the connectors and
the oldest released version of each that carries every tool the case uses, the
agents, the steps with what each waits for, the approvals and the answer.
"""

from __future__ import annotations

import re

from sources import Repo, Sources

SCHEMA_ID = "usecase-catalogue/2"
AVAILABILITY = ["works_today", "next_release", "planned"]
KINDS = ["read", "reason", "act", "input"]

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": SCHEMA_ID,
    "title": "Use-case catalogue, version 2",
    "type": "object",
    "required": ["schema", "built_from", "systems", "use_cases"],
    "additionalProperties": False,
    "properties": {
        "schema": {"const": SCHEMA_ID},
        "built_from": {
            "type": "object",
            "required": ["sha"],
            "properties": {
                "sha": {"type": "string"},
                "release_table": {"type": "object"},
            },
        },
        "systems": {
            "type": "object",
            "additionalProperties": {
                "type": "object",
                "required": ["name", "what"],
                "properties": {"name": {"type": "string"}, "what": {"type": "string"}},
            },
        },
        "use_cases": {"type": "array", "items": {"$ref": "#/$defs/case"}},
    },
    "$defs": {
        "case": {
            "type": "object",
            "required": [
                "id",
                "title",
                "question",
                "availability",
                "connectors",
                "agents",
                "steps",
                "approvals",
                "answer",
            ],
            "properties": {
                "id": {"type": "string", "minLength": 1},
                "aliases": {"type": "array", "items": {"type": "string"}},
                "serves": {
                    "type": ["integer", "null"],
                    "description": "The core use case of the ecosystem this case serves, when it serves one.",
                },
                "title": {"type": "string"},
                "priority": {
                    "enum": ["high"],
                    "description": "Present only on a case the owner marked high priority.",
                },
                "question": {"type": "string", "minLength": 1},
                "asked_by": {"type": "string"},
                "kind": {"enum": ["question", "standing"]},
                "standing": {
                    "type": ["object", "null"],
                    "description": "A job that runs on its own: the trigger its agent declares and the operations that set it up and list its runs.",
                },
                "availability": {"enum": AVAILABILITY},
                "connectors": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["id", "min_version"],
                        "properties": {
                            "id": {"type": "string"},
                            "min_version": {
                                "type": "string",
                                "description": "The oldest released version known to carry every tool of this case; for a case that needs the next release, the version that will carry them.",
                            },
                        },
                    },
                },
                "agents": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "pattern": r"^[a-z0-9][a-z0-9._-]*/prompts/[A-Za-z0-9][A-Za-z0-9._-]*$",
                    },
                },
                "steps": {
                    "type": "array",
                    "minItems": 1,
                    "items": {"$ref": "#/$defs/step"},
                },
                "approvals": {"type": "array", "items": {"$ref": "#/$defs/approval"}},
                "joins": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["kind", "between", "at", "on"],
                    },
                },
                "answer": {
                    "type": "object",
                    "required": ["intro", "statements"],
                    "properties": {
                        "intro": {"type": "string"},
                        "statements": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["text", "from"],
                                "properties": {
                                    "text": {"type": "string"},
                                    "from": {
                                        "type": "array",
                                        "items": {"type": "string"},
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
        "step": {
            "type": "object",
            "required": ["id", "kind", "label", "after"],
            "properties": {
                "id": {"type": "string", "minLength": 1},
                "kind": {"enum": KINDS},
                "label": {"type": "string"},
                "after": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Every step this one waits for: data edges and approval edges.",
                },
                "yes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "The subset of after that is an approval edge: it waits for a person's yes, and nothing is passed on.",
                },
                "connector": {"type": "string"},
                "tool": {"type": "string"},
                "agent": {"type": "string"},
                "assistant": {"type": "boolean"},
                "engine": {
                    "type": "object",
                    "properties": {
                        "crate": {"type": "string"},
                        "served": {"type": "string"},
                    },
                },
                "operation": {
                    "type": "object",
                    "required": ["id", "effect"],
                    "properties": {
                        "id": {"type": "string"},
                        "effect": {"type": "string"},
                        "scope": {"type": "string"},
                    },
                },
                "door": {
                    "type": "object",
                    "required": ["surface"],
                    "properties": {"surface": {"type": "string"}},
                },
                "source": {
                    "type": "object",
                    "required": ["from", "ref"],
                    "properties": {
                        "from": {"enum": ["person", "step", "record"]},
                        "ref": {"type": "string"},
                    },
                },
            },
        },
        "approval": {
            "type": "object",
            "required": ["step", "who", "rules"],
            "properties": {
                "step": {"type": "string"},
                "label": {"type": "string"},
                "who": {"type": "string"},
                "asks": {"type": "boolean"},
                "rules": {"type": "array", "items": {"type": "object"}},
            },
        },
    },
}


def tools_of(case: dict, connector: str) -> set[str]:
    return {
        s["tool"]
        for s in case["steps"]
        if s.get("connector") == connector and s.get("tool")
    }


def min_version(repo: Repo, tools: set[str], availability: str) -> str:
    """Computed from the release table: the oldest fetched released version
    that documents every tool; otherwise the newest release when it does;
    otherwise (the next release) the version main declares."""
    tried = [(name, tree) for _, name, tree in repo.history()]
    release = (repo.meta.get("release_tag") or "").lstrip("v")
    if release and repo.release.exists():
        tried.append((release, repo.release))
    for name, tree in tried:
        if tools <= tree.documented_tools():
            return name
    return declared_version(repo)


def declared_version(repo: Repo) -> str:
    text = repo.main.text("pyproject.toml") if repo.main.exists() else ""
    found = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    if found:
        return found.group(1)
    text = repo.main.text("Cargo.toml") if repo.main.exists() else ""
    found = re.search(r'^version\s*=\s*"([^"]+)"', text, re.MULTILINE)
    return found.group(1) if found else ""


def document(
    doc: dict, cases: list[dict], sources: Sources, systems: dict, sha: str
) -> dict:
    by_id = {c["id"]: c for c in cases}
    out = []
    table: dict[str, list[str]] = {}
    for raw in doc["use_cases"]:
        r = by_id[raw["id"]]
        connectors = []
        for conn in dict.fromkeys(
            s["connector"] for s in raw["steps"] if s.get("connector")
        ):
            repo = sources.repo(conn)
            table[conn] = [n for _, n, _ in repo.history()] + (
                [repo.meta["release_tag"].lstrip("v")]
                if repo.meta.get("release_tag")
                else []
            )
            connectors.append(
                {
                    "id": conn,
                    "min_version": min_version(
                        repo, tools_of(raw, conn), r["avail"]["word"]
                    ),
                }
            )
        steps = []
        for s, rs in zip(raw["steps"], sorted(r["steps"], key=lambda x: x["n"])):
            step = {
                "id": s["id"],
                "kind": s["kind"],
                "label": s["label"],
                "after": rs["after"],
            }
            if rs["yes"]:
                step["yes"] = rs["yes"]
            for key in ("connector", "tool", "agent"):
                if s.get(key):
                    step[key] = s[key]
            if s.get("assistant"):
                step["assistant"] = True
            if s.get("engine"):
                step["engine"] = {
                    "crate": s["engine"]["crate"],
                    "served": s["engine"].get("served", ""),
                }
            if s.get("operation"):
                step["operation"] = s["operation"]
            if s.get("door"):
                step["door"] = {"surface": s["door"]["surface"]}
            if s.get("source"):
                step["source"] = s["source"]
            steps.append(step)
        out.append(
            {
                "id": raw["id"],
                "aliases": raw.get("aliases", []),
                "title": raw["title"],
                "question": raw["question"],
                "asked_by": raw["asked_by"],
                "kind": "standing" if raw.get("standing") else "question",
                "standing": raw.get("standing"),
                "availability": r["avail"]["word"],
                "connectors": connectors,
                "agents": raw.get("agents", []),
                "steps": steps,
                "approvals": [
                    {
                        "step": a["step"],
                        "label": a["label"],
                        "who": a["who"],
                        "asks": a["asks"],
                        "rules": [
                            {"plain": x["plain"], "source": x["source_url"]}
                            for x in a["rules"]
                        ],
                    }
                    for a in r["approvals"]
                ],
                "serves": raw.get("core_use_case"),
                **({"priority": raw["priority"]} if raw.get("priority") else {}),
                "joins": [
                    {
                        "kind": j["kind"],
                        "between": j["between"],
                        "at": j["at"],
                        "on": j["on"],
                    }
                    for j in raw.get("joins", [])
                ],
                "answer": {
                    "intro": raw["answer"]["intro"],
                    "statements": raw["answer"]["statements"],
                },
            }
        )
    return {
        "schema": SCHEMA_ID,
        "built_from": {
            "sha": sha,
            "release_table": {k: v for k, v in sorted(table.items())},
        },
        "systems": {
            k: {"name": v["name"], "what": v["what"]} for k, v in systems.items()
        },
        "use_cases": out,
    }


def validate(document_: dict) -> list[str]:
    from jsonschema import Draft202012Validator

    return [
        f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}"
        for e in Draft202012Validator(SCHEMA).iter_errors(document_)
    ]
