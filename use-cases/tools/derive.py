"""Derive the smallest set of use cases from what each connector declares (ORG-CATALOGUE-R045).

Nothing here is typed by hand and nothing is committed: a new agent, data source or link
gets its case with the next build. Three ways of use:

* ``ask``: one case for each kind of record that a connector's data sources declare;
* ``act``: one case for each agent, with the goal that the agent itself states;
* ``across``: one case for each link that the records of two or more connectors declare.

A derived case says what must work. It is not a proof: ``proof`` stays ``not run`` until a
run of the acceptance suite names it.
"""

from __future__ import annotations

import ast
import json
import re
from html import escape
from pathlib import Path

from sources import Sources, Tree

SCHEMA = "derived-cases/1"
WAYS = ("ask", "act", "across")
WORD = re.compile(r"[Kk]8s|[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")
SPOKEN = {"k8s": "Kubernetes", "cmdb": "CMDB", "id": "ID", "dns": "DNS", "sql": "SQL"}
LINKS = "scion_sdk/links/entries.py"
ASKS = frozenset({"destructive", "approval_required"})
UNCOUNTED = frozenset({"media", "data", "metadata", "evidence", "equipment"})


def label_of(record_type: str, stem: str = "") -> str:
    """``erpnext_sales_order`` read as people say it: ``sales order``."""
    words = [w.lower() for w in WORD.findall(record_type)]
    # the system is named in the question already: "AdGuardRewrite" is a rewrite
    own = {stem.replace("-", ""), stem.partition("-")[0]} - {""}
    for cut in range(len(words) - 1, 0, -1):
        if "".join(words[:cut]) in own:
            words = words[cut:]
            break
    if "".join(words) == stem.replace("-", ""):
        words = ["entry"]
    return " ".join(SPOKEN.get(w, w) for w in words)


def plural(label: str) -> str:
    head, _, last = label.rpartition(" ")
    if last not in UNCOUNTED and not (last.endswith("s") and not last.endswith("ss")):
        if last.endswith("y") and last[-2:-1] not in "aeiou":
            last = last[:-1] + "ies"
        elif last.endswith(("ss", "x", "ch", "sh")):
            last += "es"
        else:
            last += "s"
    return f"{head} {last}".strip()


def _constant(node: ast.expr):
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError):
        return None


def declared_sources(tree: Tree) -> list[dict]:
    """The data sources of a connector, as its ``connector_sources`` module declares them."""
    found = []
    for path in sorted(tree.root.glob("*/connector_sources.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if name != "source_meta":
                continue
            entry = {k.arg: _constant(k.value) for k in node.keywords if k.arg}
            if entry.get("tool") and entry.get("record_type"):
                found.append(entry)
    return found


def link_contracts(scion: Tree) -> dict[str, dict]:
    """The links the SDK ships: how records of two systems are joined, and by which key."""
    path = scion.root / LINKS
    if not path.is_file():
        return {}
    found = {}
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if (
            isinstance(node, ast.Call)
            and getattr(node.func, "id", "") == "LinkContract"
        ):
            entry = {k.arg: _constant(k.value) for k in node.keywords if k.arg}
            if entry.get("name"):
                found[entry["name"]] = entry
    return found


def ask_cases(repo: str, system: str, declared: list[dict]) -> list[dict]:
    """One question for each kind of record; several sources of one kind are one question."""
    stem = repo.rpartition("-")[0] or repo
    kinds: dict[str, dict] = {}
    for source in declared:
        label = label_of(source["record_type"], stem)
        kind = kinds.setdefault(label, {"tools": set(), "dated": False})
        kind["tools"].add(source["tool"])
        kind["dated"] |= bool(source.get("cursor_field"))
    return [
        {
            "id": f"ask/{repo}/{label.replace(' ', '-').lower()}",
            "way": "ask",
            "connectors": [repo],
            "question": f"Which {plural(label)} are in {system}"
            + (", and which of them changed last?" if kind["dated"] else "?"),
            "tools": sorted(kind["tools"]),
        }
        for label, kind in sorted(kinds.items())
    ]


def act_cases(repo: str, tree: Tree) -> list[dict]:
    """One job for each agent: the goal it states, with the tools it lists."""
    found = []
    effects = tree.tool_effects()
    listed = {
        stem: json.loads((tree.root / p["path"]).read_text(encoding="utf-8"))
        for stem, p in tree.prompts().items()
        if p["is_agent"]
    }
    for stem, doc in sorted(listed.items()):
        agent = doc.get("agent") or {}
        tools = sorted({t for t in agent.get("tools") or [] if isinstance(t, str)})
        goal = (doc.get("identity") or {}).get("goal") or doc.get("description") or ""
        found.append(
            {
                "id": f"act/{repo}/{stem}",
                "way": "act",
                "connectors": [repo],
                "agent": f"{repo}/prompts/{stem}",
                "name": doc.get("title") or (doc.get("identity") or {}).get("role", ""),
                "question": goal.strip(),
                "tools": tools,
                "asks_first": [t for t in tools if effects.get(t) in ASKS],
            }
        )
    return found


def across_cases(
    declared: dict[str, list[dict]], systems: dict[str, str], contracts: dict[str, dict]
) -> list[dict]:
    """One question for each link that the sources of two or more connectors declare."""
    ends: dict[str, list[tuple[str, str, str, str]]] = {}
    for repo, sources in declared.items():
        for source in sources:
            for edge in source.get("edges") or []:
                if isinstance(edge, dict) and edge.get("contract") in contracts:
                    label = label_of(source["record_type"], repo.rpartition("-")[0])
                    end = (repo, edge.get("role", ""), label, source["tool"])
                    ends.setdefault(edge["contract"], []).append(end)
    found = []
    for name, sides in sorted(ends.items()):
        repos = sorted({s[0] for s in sides})
        if len(repos) < 2:
            continue
        anchors = sorted({plural(s[2]) for s in sides if s[1] == "anchor"})
        others = sorted({plural(s[2]) for s in sides if s[1] == "reference"})
        where = _and([systems[r] for r in repos])
        if anchors and others:
            question = (
                f"Which {_and(others)} belong to which {_and(anchors)}, across {where}?"
            )
        else:
            kind = label_of(contracts[name].get("key_kind") or "record")
            question = f"Which records in {where} are about the same {kind}?"
        found.append(
            {
                "id": f"across/{name}",
                "way": "across",
                "connectors": repos,
                "question": question,
                "tools": sorted({s[3] for s in sides}),
            }
        )
    return found


def _and(words: list[str]) -> str:
    return " and ".join([", ".join(words[:-1]), words[-1]] if len(words) > 1 else words)


def derive(sources: Sources, named: dict[str, str]) -> dict:
    """Every derived case of the systems in ``named`` (repository to the name people know).

    A system that ships neither a data source nor an agent is no connector and is left out.
    """
    systems = {
        repo: name
        for repo, name in named.items()
        if sources.repo(repo).exists
        and (
            declared_sources(sources.repo(repo).main)
            or any(p["is_agent"] for p in sources.repo(repo).main.prompts().values())
        )
    }
    declared = {r: declared_sources(sources.repo(r).main) for r in sorted(systems)}
    cases = []
    for repo, entries in declared.items():
        cases += ask_cases(repo, systems[repo], entries)
        cases += act_cases(repo, sources.repo(repo).main)
    cases += across_cases(
        declared, systems, link_contracts(sources.repo("scion-sdk").main)
    )
    for case in cases:
        case["proof"] = "not run"
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("DERIVED_ID_TWICE: two derived cases have the same id")
    return {
        "schema": SCHEMA,
        "systems": systems,
        "cases": cases,
        "without_ask": [r for r in declared if not declared[r]],
        "without_act": [
            r
            for r in declared
            if not any(c["way"] == "act" and r in c["connectors"] for c in cases)
        ],
    }


def page_body(document: dict, written: dict[str, list[tuple[str, str]]]) -> str:
    """The list by connector: what you can ask, what its agents do, what it joins and the written cases."""
    cases, systems = document["cases"], document["systems"]
    count = {w: sum(c["way"] == w for c in cases) for w in WAYS}
    parts = [
        "<h1>Use cases by connector</h1>",
        (
            "<p>What you can ask and what an agent can do, read from what each connector itself declares. "
            f"{count['ask']} questions, {count['act']} jobs for agents and {count['across']} questions across systems. "
            "A line here says what must work; it is not yet a passed run. "
            '<a href="../">The written use cases</a> show each step.</p>'
        ),
        "<h2>Across systems</h2><ul>",
    ]
    parts += [_line(c) for c in cases if c["way"] == "across"]
    parts.append("</ul>")
    for repo, system in sorted(systems.items(), key=lambda kv: kv[1].lower()):
        own = [c for c in cases if repo in c["connectors"]]
        parts.append(
            f'<section id="{escape(repo)}"><h2>{escape(system)} <small>{escape(repo)}</small></h2>'
        )
        for way, title in (("ask", "Ask"), ("act", "Let an agent do it")):
            lines = [_line(c) for c in own if c["way"] == way]
            if lines:
                parts.append(f"<h3>{title}</h3><ul>{''.join(lines)}</ul>")
            elif way == "ask":
                parts.append("<p>It declares no data source yet.</p>")
        links = "".join(
            f'<li><a href="../#{escape(i)}">{escape(t)}</a></li>'
            for i, t in written.get(repo, [])
        )
        if links:
            parts.append(f"<h3>Shown step by step</h3><ul>{links}</ul>")
        parts.append("</section>")
    return "".join(parts)


def _line(case: dict) -> str:
    text = escape(case["question"])
    if case["way"] == "act":
        page = f"../../agents/{case['agent'].replace('/prompts/', '/')}/"
        text = f'<strong><a href="{escape(page)}">{escape(case["name"])}</a>:</strong> {text}'
        if case["asks_first"]:
            text += " Asks you before a step that cannot be undone."
    return f'<li id="{escape(case["id"])}">{text}</li>'


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Use cases by connector: what you can ask and what an agent can do</title>
<meta name="description" content="For each connector: the questions its data answers, the jobs its agents do and the questions it answers together with other systems.">
<style>
/*TOKENS*/
/*CSS*/
.dc{max-width:60rem;margin:0 auto;padding:1.5rem 1rem 4rem}
.dc section{border-top:1px solid currentColor;margin-top:2rem;padding-top:1rem;scroll-margin-top:4rem}
.dc li[id]{scroll-margin-top:6rem}
.dc small{font-weight:400;opacity:.7}
.dc li{margin:.35rem 0;overflow-wrap:anywhere}
</style>
</head>
<body>
<main class="dc">/*BODY*/</main>
</body>
</html>
"""


def write(document: dict, body: str, styles: dict[str, str], out: Path) -> None:
    """The cases as data for the acceptance suite, and the page that lists them."""
    (out / "catalogue").mkdir(parents=True, exist_ok=True)
    (out / "catalogue" / "derived.v1.json").write_text(
        json.dumps(document, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    html = PAGE
    for mark, text in styles.items():
        html = html.replace(mark, text)
    (out / "by-connector").mkdir(exist_ok=True)
    (out / "by-connector" / "index.html").write_text(
        html.replace("/*BODY*/", body), encoding="utf-8"
    )
