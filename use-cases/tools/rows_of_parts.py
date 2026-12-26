"""Tracks each use case to the spec rows of the parts it uses (ORG-CATALOGUE-R050)."""

import re
from pathlib import Path

try:
    from .sources import Sources
except ImportError:
    from sources import Sources

OWN_SPEC = "specs/usecase-catalogue/requirements.md"
ROW = re.compile(r"^\| `([A-Z][A-Z0-9-]*-R\d+(?:\.\d+)*)` \|(.*)$", re.MULTILINE)
CASE = re.compile(r"[Cc]ase `([a-z0-9-]+)`")
WORD = re.compile(r"[a-z][a-z0-9_-]*_[a-z0-9_]+")


def own_rows(text: str) -> dict[str, str]:
    """The row of this catalogue that asks for each case."""
    return {
        found[1]: row for row, line in ROW.findall(text) if (found := CASE.search(line))
    }


def rows_by_tool(texts: list[tuple[str, str]]) -> dict[str, list[dict]]:
    """For each tool name, the rows of its owner that name it, with their file."""
    found: dict[str, list[dict]] = {}
    for path, text in texts:
        for row, line in ROW.findall(text):
            for tool in set(WORD.findall(line)):
                found.setdefault(tool, []).append({"row": row, "path": path})
    return found


def spec_texts(root: Path) -> list[tuple[str, str]]:
    return [
        (str(path.relative_to(root)), path.read_text(encoding="utf-8"))
        for path in sorted(root.glob("specs/**/requirements.md"))
    ]


def rows_of_case(case: dict, named: dict[str, dict[str, list[dict]]]) -> list[dict]:
    """One entry per part of the case: its owner and the owner's rows; no rows means a gap."""
    parts = []
    for step in case["steps"]:
        if step.get("planned"):
            planned = step["planned"]
            parts.append(
                {
                    "step": step["id"],
                    "part": step.get("tool") or step["label"],
                    "repo": planned["repo"],
                    "rows": [{"row": planned["row"], "path": ""}],
                }
            )
        elif step.get("connector") and step.get("tool"):
            repo, tool = step["connector"], step["tool"]
            parts.append(
                {
                    "step": step["id"],
                    "part": tool,
                    "repo": repo,
                    "rows": named.get(repo, {}).get(tool, [])[:3],
                }
            )
    return parts


def trace(cases: list[dict], sources: Sources, own_text: str) -> dict:
    """``case-rows/1``: for each case its own row and the rows of its parts."""
    repos = {s["connector"] for c in cases for s in c["steps"] if s.get("connector")}
    named = {
        repo: rows_by_tool(spec_texts(sources.repo(repo).main.root))
        for repo in sorted(repos)
    }
    own = own_rows(own_text)
    entries = {
        c["id"]: {"row": own.get(c["id"], ""), "parts": rows_of_case(c, named)}
        for c in cases
    }
    return {"schema": "case-rows/1", "cases": entries}


def gaps(document: dict) -> list[tuple[str, str]]:
    """The tools a case uses that no row of their owner names."""
    return sorted(
        {
            (part["repo"], part["part"])
            for entry in document["cases"].values()
            for part in entry["parts"]
            if not part["rows"]
        }
    )


ORG = "https://github.com/Knuckles-Team"
WORKFLOW_ROW = f"{ORG}/arbora/blob/main/specs/fleet-catalog-and-tools/requirements.md"


def add_links(cases: list[dict], document: dict, link) -> None:
    """Writes the rows and their addresses into the cases that the page shows."""
    for case in cases:
        entry = document["cases"][case["id"]]
        case["workflowRow"] = WORKFLOW_ROW
        case["ownRow"] = {
            "row": entry["row"],
            "url": f"{ORG}/knuckles-team.github.io/blob/main/{OWN_SPEC}",
        }
        case["parts"] = [
            {
                **part,
                "rows": [
                    {
                        "row": row["row"],
                        "url": (
                            f"{ORG}/{part['repo']}/blob/main/{row['path']}"
                            if row["path"]
                            else link(part["repo"], row["row"])
                        ),
                    }
                    for row in part["rows"]
                ],
            }
            for part in entry["parts"]
        ]
