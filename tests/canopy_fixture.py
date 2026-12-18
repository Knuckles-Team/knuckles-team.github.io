"""A small built Canopy tree: the map page and the export documents the generator writes (not product code)."""

from __future__ import annotations

import json
from pathlib import Path

STATES = {"SPECIFIED": 4, "LANDED": 1, "VERIFIED": 2, "RETIRED": 1}


def _counts(**kw) -> dict:
    return {**{k: 0 for k in STATES}, **kw}


NUMBERS = {
    "schema_version": 1,
    "built_at": "2026-12-18T10:00:00Z",
    "repositories": {
        "scanned": 4,
        "with_rows": 3,
        "core": 1,
        "connectors": 2,
        "discovered": 1,
    },
    "connector_repos": ["c-one", "c-two"],
    "discovered_repos": ["c-new"],
    "rows": {"total": 8, "active": 7, **STATES},
    "families": 4,
    "verified_share": 42.9,
    "delivered": {
        "value": None,
        "status": "not measured",
        "source": "release manifests",
        "scenarios_passed": 0,
        "scenarios": 5,
    },
    "by_repo": {
        "alpha": {
            **_counts(SPECIFIED=1, VERIFIED=2, LANDED=1),
            "families": 2,
            "kind": "core",
        },
        "c-one": {
            **_counts(SPECIFIED=2, RETIRED=1),
            "families": 1,
            "kind": "connector",
        },
        "c-new": {**_counts(SPECIFIED=1), "families": 1, "kind": "connector"},
    },
    "definitions": {
        "verified": "Landed with tests bound.",
        "landed": "On the default branch.",
        "specified": "Written, not landed.",
        "retired": "Closed.",
        "delivered": "Verified and its scenario passed.",
        "connector": "In the directory.",
        "discovered": "Not in the directory.",
    },
}
FAMILY = {
    "documents": ["plan", "spec"],
    "landed": 1,
    "phase": "P1",
    "retired": 0,
    "rows": 4,
    "specified": 1,
    "task_drift": True,
    "tasks_done": 1,
    "tasks_open": 5,
    "tests_bound": 2,
    "title": "Core family",
    "verified": 2,
}
PROGRAM = {
    "schema_version": 1,
    "families": {
        "alpha": {"core-family": FAMILY},
        "c-one": {"identity": {**FAMILY, "task_drift": False, "title": "Identity"}},
    },
}
CONSTITUTION = {
    "schema_version": 1,
    "version": "1.15.0",
    "articles": [
        {
            "number": "I",
            "title": "Specs first",
            "rule": "No code without a row.",
            "gates": ["spec"],
        }
    ],
    "repositories": [
        {"repo": "alpha", "version": "1.1.0", "inherits": "1.8.1", "status": "behind"}
    ],
    "counts": {"behind": 1},
}
METRIC = {
    "id": "m",
    "label": "Verified share",
    "value": 42.9,
    "unit": "%",
    "as_of": "2026-12-18T10:00:00Z",
    "source": "spec status",
    "status": "measured",
    "detail": "3 of 7",
}
LEAD = {
    "id": "lead_time",
    "label": "Lead time",
    "value": None,
    "unit": "days",
    "as_of": "",
    "source": "release ledger",
    "status": "not measured",
    "detail": "",
}
METRICS = {
    "schema_version": 1,
    "built_at": NUMBERS["built_at"],
    "metrics": [METRIC, LEAD],
}
ROWS = {
    "schema_version": 1,
    "rows": [
        {
            "id": "ALPHA-R001",
            "repo": "alpha",
            "part": "arbora.door",
            "state": "VERIFIED",
            "title": "A",
        }
    ],
}
TREE = {
    "id": "root",
    "children": [
        {"id": "arbora", "children": []},
        {"id": "eg", "children": []},
        {"id": "au", "children": []},
        {"id": "connectors", "children": []},
        {"id": "sdk", "children": []},
        {"id": "webui", "children": []},
        {"id": "geniusbot", "children": []},
        {"id": "tui", "children": []},
        {"id": "understory", "children": []},
        {"id": "pipelines", "children": []},
        {"id": "skills", "children": []},
    ],
    "releases": {
        "unscheduled": 3,
        "releases": [
            {
                "id": "P1",
                "name": "Loop",
                "phase": "P1",
                "scenario": "ALPHA-R006.1",
                "scenario_state": "not run",
                "rows": 4,
                "verified": 2,
                "share": 50,
                "repos": [{"repo": "alpha", "rows": 4, "verified": 2}],
            }
        ],
        "metrics": [],
    },
    "delivery": {
        "counts": {"open": 4, "frontier": 1, "unserved": 2},
        "bundles": [
            {
                "id": "bundle-ALPHA-R002",
                "priority": 3,
                "rows": 1,
                "steps": [
                    {
                        "repo": "alpha",
                        "rows": [
                            {
                                "id": "ALPHA-R002",
                                "title": "Next",
                                "priority": 3,
                                "unblocks": [],
                                "family": "core-family",
                            }
                        ],
                    }
                ],
            }
        ],
    },
}


def with_connectors(count: int) -> dict:
    """The numbers document of a directory that lists ``count`` connectors."""
    names = [f"c-{i}" for i in range(count)]
    return {
        **NUMBERS,
        "repositories": {**NUMBERS["repositories"], "connectors": count},
        "connector_repos": names,
    }


def build(directory: Path, *, numbers: dict | None = None) -> Path:
    """Write the fixture Canopy tree into ``directory`` and return it."""
    (directory / "export").mkdir(parents=True, exist_ok=True)
    for name, doc in (
        ("numbers", numbers or NUMBERS),
        ("program", PROGRAM),
        ("constitution", CONSTITUTION),
        ("metrics", METRICS),
        ("rows", ROWS),
    ):
        (directory / "export" / f"{name}.json").write_text(
            json.dumps(doc), encoding="utf-8"
        )
    payload = {
        "tree": TREE,
        "meta": {"slugs": {"alpha": "alpha", "c-one": "c-one"}},
        "search": [],
    }
    (directory / "index.html").write_text(
        "<!doctype html><html><head><title>Canopy</title></head><body>"
        f'<div class="app"><main id="map"></main></div><script>const PAYLOAD = {json.dumps(payload)};\nrun();</script></body></html>',
        encoding="utf-8",
    )
    return directory
