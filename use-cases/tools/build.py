"""Build the use-case explorer: verify, resolve, embed. Spec: ORG-CATALOGUE-R006.

Usage: python3 build.py --sources <root> --out <dir>

Refuses to build (exit 1) when the verifier reports a violation, so a page with
an invented tool, agent, class, join or approval rule is never published. The
output is one self-contained index.html: the data, the styles and the script
are inline, every link is relative or points at a connector's own page.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import catalogue
import derive
import jobs
import long_cases
import rows_of_parts
import team
import verify
from sources import Sources

ORG_PAGES = "https://knuckles-team.github.io"
ORG_REPOS = "https://github.com/Knuckles-Team"
STATUS = {
    "works_today": {
        "label": "Works today",
        "long": "Every tool, agent and engine feature named here is in a released version.",
    },
    "next_release": {
        "label": "Needs the next release",
        "long": "Everything named exists in the source, but at least one part is not in a released version yet.",
    },
    "planned": {
        "label": "Planned",
        "long": "At least one part is written down as a requirement but not built yet.",
    },
}
INTRO = (
    "Plain-language questions, the systems that answer them together, and what each change asks of you. "
    "Everything shown is checked against the real connectors and agents when this page is built."
)
FOOT = (
    "Works today means every named tool, agent and engine feature is named in a released version and each step's agent lists its tool. It is not a promise that every call has been run end to end, and it does not mean "
    "your own deployment has those connectors set up. Answers shown are examples with made-up data."
)


WORDS = [
    "no",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
]


def count_word(n: int) -> str:
    return WORDS[n] if n < len(WORDS) else str(n)


def blob(
    sources: Sources, repo: str, path: str, line: int = 0, which: str = "main"
) -> str:
    sha = sources.repo(repo).meta["main_sha" if which == "main" else "release_tag"]
    return f"{ORG_REPOS}/{repo}/blob/{sha}/{path}" + (f"#L{line}" if line else "")


def prompt_view(sources: Sources, ref: str) -> dict:
    owner, _, stem = ref.partition("/prompts/")
    repo = sources.repo(owner)
    p = repo.prompts().get(stem) if repo.exists else None
    if p is None:
        # Planned cases keep the agent they name; it is marked as not yet released.
        return {
            "ref": ref,
            "owner": owner,
            "builtin": owner == "arbora",
            "id": f"{owner}/{stem}",
            "name": stem.replace("-", " ").capitalize(),
            "role_line": "Not yet released: no public release or public main branch serves this agent. It is shown as the case is written.",
            "unreleased": True,
            "steps": [],
        }
    return {
        "ref": ref,
        "owner": owner,
        "builtin": owner == "arbora",
        "id": f"{owner}/{stem}",
        "name": p["title"] or p["role"],
        "role_line": role_line(p),
        "steps": [],
    }


def rule_view(sources: Sources, meta: dict) -> dict:
    rule, polarity, item = meta["rule"], meta["polarity"], meta["item"]
    tools = re.findall(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", item)
    if (
        len(item) > 300
        and polarity != "approval"
        and not (len(tools) >= 3 and item.startswith(rule["quote"]))
    ):
        item = rule[
            "quote"
        ]  # the item is a whole prompt paragraph; show the sentence quoted
    if (
        polarity == "rule"
        and ": " in item
        and len(tools) >= 3
        and item.startswith(rule["quote"])
        and not rule.get("plain")
    ):
        plain = (
            item.split(": ", 1)[0].strip().rstrip(".")
            + ". This step's tool is on that list."
        )
    elif polarity == "must_not":
        plain = "Must not: " + item
    elif polarity == "approval":
        plain = "The agent's own prompt lists this tool as one that needs a person's approval before it runs."
    else:
        plain = rule.get("plain") or item
    repo = rule["repo"]
    return {
        "plain": plain,
        "polarity": polarity,
        "exact": item if polarity != "approval" else f"approval_required: {item}",
        "source_label": rule.get("label") or f"{repo}: {Path(rule['path']).name}",
        "source_url": blob(
            sources,
            repo,
            rule["path"],
            meta.get("line", 0),
            meta.get("which", "main"),
        ),
    }


def parallel_text(case: dict, stages: list[list[str]]) -> str:
    """How many reads start together, from the data and nothing else."""
    by_id = {s["id"]: s for s in case["steps"]}
    reads = [by_id[i] for i in stages[0] if by_id[i]["kind"] == "read"]
    if len(reads) < 2:
        return ""
    keys = {
        s.get("connector")
        or ("engine:" + (s.get("engine") or {}).get("crate", ""))
        or s["id"]
        for s in reads
    }
    if len(keys) == len(reads):
        return f"{len(reads)} systems, read together"
    return f"{len(reads)} reads at the same time"


def flow_intro(case: dict, stages: list[list[str]]) -> str:
    by_id = {s["id"]: s for s in case["steps"]}
    first = stages[0]
    names = ", ".join(by_id[i]["short"] for i in first)
    if len(case["steps"]) == 1:
        return "A single step, and it is not built yet; it is listed so the gap is visible."
    out = []
    if len(first) > 1:
        out.append(
            f"{count_word(len(first)).capitalize()} steps need nothing from each other, so they start together: {names}."
        )
    else:
        out.append(f"It starts with {names}.")
    if len(stages) > 1:
        out.append("Each later step starts as soon as the steps it waits for are done.")
    joins = [j for j in case.get("joins", [])]
    if joins:
        out.append(
            "A join is where two systems are connected through something they share; it is marked where it happens."
        )
    return " ".join(out)


def role_line(p: dict) -> str:
    """The prompt's goal, unless that is a template sentence; then its description."""
    goal = p["goal"] or ""
    if not goal or re.search(
        r"using only its snapshot tools|^Complete the .* use case of", goal
    ):
        return p["description"] or goal
    return goal


def given_name(title: str, builtin: bool) -> tuple[str, str]:
    """An agent's name as it was given: the prompt title verbatim. A built-in agent's catalogue role reads
    "Name - tagline"; the name is the part before the first " - " and the rest is its tagline (SITE-FRONT-R022)."""
    if builtin and " - " in title:
        name, tagline = title.split(" - ", 1)
        return name.strip(), tagline.strip()
    return title, ""


def connector_facts(sources: Sources, sources_root: Path) -> dict:
    """What the fetched repositories state about each connector, and nothing else (SITE-FRONT-R025).

    ``version`` is the newest release tag, ``archived`` the forge flag, ``tools_released`` the tools its release tree
    registers and ``tools_main`` those on its default branch (registered tools only, never derived names), ``effects`` the
    effect class the connector declares for a tool, and ``spec_rows`` the number of requirement rows in its
    ``specs`` tree. A fact the sources do not hold is absent, never guessed; the page omits what is absent.
    """
    found: dict[str, dict] = {}
    for path in sorted(sources_root.iterdir()):
        if not (path / "meta.json").is_file():
            continue
        repo = sources.repo(path.name)
        if not repo.exists:
            continue
        facts: dict = {"archived": bool(repo.meta.get("archived"))}
        if repo.meta.get("release_tag"):
            facts["version"] = repo.meta["release_tag"]
        if repo.release.exists():
            facts["tools_released"] = sorted(repo.release.declared_tools())
        facts["tools_main"] = sorted(repo.main.declared_tools())
        effects = repo.main.tool_effects()
        facts["effects"] = {t: effects[t] for t in facts["tools_main"] if t in effects}
        rows = len(repo.main.spec_rows())
        if rows:
            facts["spec_rows"] = rows
        found[path.name] = facts
    return {"schema": "connector-facts/1", "connectors": found}


def agent_directory(
    sources: Sources,
    sources_root: Path,
    systems: dict,
    cases: list[dict],
    details: dict,
) -> list[dict]:
    """Every agent that ships, from the prompts of every fetched repository at
    main (nothing typed by hand), with the use cases it takes part in. The prompt
    texts go to ``details`` (one file per repository, loaded when a prompt is opened)."""
    out = []
    for repo_dir in sorted(p for p in sources_root.iterdir() if p.is_dir()):
        repo = sources.repo(repo_dir.name)
        if not repo.exists or repo.meta.get("archived") is not False:
            continue
        released = repo.release.prompts() if repo.release.exists() else {}
        for stem, p in sorted(repo.prompts().items()):
            if not p["is_agent"]:
                continue  # a served prompt that is not an agent (a sample or a task prompt)
            ref = f"{repo_dir.name}/prompts/{stem}"
            used = []
            for c in cases:
                steps = [a["steps"] for a in c["agents"] if a["ref"] == ref]
                if steps:
                    used.append(
                        {
                            "id": c["id"],
                            "title": c["title"],
                            "steps": [s["n"] for s in steps[0]],
                        }
                    )
            who = sorted(
                {
                    w
                    for c in cases
                    for w in c["who"]
                    if any(a["ref"] == ref for a in c["agents"])
                }
            )
            name, tagline = given_name(
                p["title"] or p["role"] or stem, repo_dir.name == "arbora"
            )
            out.append(
                {
                    "ref": ref,
                    "id": f"{repo_dir.name}/{stem}",
                    "owner": repo_dir.name,
                    "ownerName": repo_dir.name,
                    "builtin": repo_dir.name == "arbora",
                    "name": name,
                    "tagline": tagline,
                    "role_line": role_line(p),
                    "who": who,
                    "avail": "works_today" if stem in released else "next_release",
                    "usecases": used,
                }
            )
            details.setdefault(repo_dir.name, {})[stem] = {
                "goal": p["goal"],
                "directive": p["directive"],
                "workflow": p["workflow"],
                "rules": p["rules"],
                "approval": p["approval_required"],
                "source_label": f"{repo_dir.name}/{p['path']}",
                "source_url": blob(sources, repo_dir.name, p["path"], which=p["which"]),
            }
    out.sort(
        key=lambda a: (not a["builtin"], a["ownerName"].lower(), a["name"].lower())
    )
    return out


def icons(sources_root: Path) -> dict[str, str]:
    """A system's own icon, only when its repository has one that no other repository shares."""
    found: dict[str, bytes] = {}
    for repo in sorted(p for p in sources_root.iterdir() if p.is_dir()):
        icon = repo / "main" / "docs" / "assets" / "favicon.svg"
        if icon.is_file() and icon.stat().st_size < 6000:
            found[repo.name] = icon.read_bytes()
    shared = {data for data in found.values() if list(found.values()).count(data) > 1}
    import base64

    return {
        name: "data:image/svg+xml;base64," + base64.b64encode(data).decode()
        for name, data in found.items()
        if data not in shared
    }


def resolve(
    case: dict, result: dict, sources: Sources, labels: dict, cores: dict | None = None
) -> dict:
    cores = cores or {}
    steps = case["steps"]
    index = {s["id"]: i + 1 for i, s in enumerate(steps)}
    short = {s["id"]: s["short"] for s in steps}
    stages = verify.stages_of(steps)
    joins_at: dict[str, list[str]] = {}
    for j in case.get("joins", []):
        text = j["on"] + (
            " (a person approves the link once)" if j["kind"] == "approved-edge" else ""
        )
        joins_at.setdefault(j["at"], []).append(text)
    approval_at = {a["step"]: a for a in case.get("approvals", [])}
    asks = result["asks"]
    agents = [prompt_view(sources, r) for r in case.get("agents", [])]
    agent_by_ref = {a["ref"]: a for a in agents}
    steps_out, systems, crates = [], [], {}
    for s in steps:
        conn = s.get("connector")
        if conn and conn not in systems:
            systems.append(conn)
        if (s.get("operation") or s.get("door")) and "arbora" not in systems:
            systems.append("arbora")
        if s.get("engine"):
            crates[s["engine"]["crate"]] = s["engine"]["label"]
        agent = agent_by_ref.get(s.get("agent", ""))
        if agent:
            agent["steps"].append(
                {"n": index[s["id"]], "id": s["id"], "label": s["label"]}
            )
        steps_out.append(
            {
                "id": s["id"],
                "n": index[s["id"]],
                "kind": s["kind"],
                "label": s["label"],
                "short": s["short"],
                "system": conn
                or ("arbora" if s.get("operation") or s.get("door") else ""),
                "engine": bool(s.get("engine")),
                "tool": s.get("tool", "")
                or (s.get("operation") or {}).get("id", "")
                or (s.get("door") or {}).get("surface", ""),
                "crate": (s.get("engine") or {}).get("crate", ""),
                "records": s.get("records", ""),
                "after": list(s.get("after", [])) + list(s.get("after_yes", [])),
                "yes": list(s.get("after_yes", [])),
                "agent": agent["name"]
                if agent
                else ("your assistant" if s.get("assistant") else ""),
                "planned": bool(s.get("planned")),
                "unreleased": bool(agent and agent.get("unreleased")),
                "planned_row": (s.get("planned") or {}).get("row", ""),
                "planned_link": (
                    row_link(sources, s["planned"]["repo"], s["planned"]["row"])
                    if s.get("planned")
                    else ""
                ),
                "join": "; ".join(joins_at.get(s["id"], [])),
                "free": bool(s.get("no_approval")),
                "approval": (
                    "Needs no approval"
                    if s.get("no_approval")
                    else ""
                    if s["id"] not in approval_at
                    else "Asks a person first"
                    if asks.get(s["id"])
                    else "Runs when your assistant sends the preview back"
                ),
                "source": s.get("source") or None,
                "stores": (s.get("stores") or {}).get("plain", ""),
            }
        )
    for ref in case.get("agents", []):
        if ref.startswith("arbora/") and "arbora" not in systems:
            systems.append("arbora")
    word = result["computed"]
    why, seen = [], set()
    for state, text in result["reasons"]:
        if state != "works_today" and text not in seen:
            seen.add(text)
            why.append(text)
    if word == "works_today":
        why = [
            "Every tool and agent named is in a released version of its connector, and the engine features are in the released engine."
        ]
    approvals = [
        {
            "label": a["label"],
            "step": a["step"],
            "asks": asks.get(a["step"], False),
            "who": a["who"]
            if asks.get(a["step"])
            else "your assistant's own permission prompt; nothing in the connector forces a person to confirm this one",
            "rules": [rule_view(sources, m) for m in result["rules"].get(a["step"], [])]
            + unreleased_rules(
                a, {m["rule"]["quote"] for m in result["rules"].get(a["step"], [])}
            ),
        }
        for a in case.get("approvals", [])
    ]
    ans = case["answer"]
    kind_of = {s["id"]: s["kind"] for s in steps}
    statements = [
        {
            "text": st["text"],
            "evidence": [
                {"step": ref, "label": short[ref], "kind": kind_of[ref]}
                for ref in st["from"]
            ],
        }
        for st in ans["statements"]
    ]
    technical = [
        [
            "Steps",
            " | ".join(
                f"{index[s['id']]}. {s.get('tool') or (s.get('engine') or {}).get('crate') or (s.get('planned') or {}).get('row') or 'agent'}"
                for s in steps
            ),
        ]
    ]
    for j in case.get("joins", []):
        technical.append(
            [
                "Join",
                f"{j['kind']}: "
                + (j.get("contract") or j.get("core_class") or j["row"]["row"]),
            ]
        )
    technical.append(
        [
            "Checked against",
            ", ".join(
                f"{n} {sources.repo(n).meta.get('release_tag', '')}".strip()
                for n in systems + ["medulla"]
            ),
        ]
    )
    by_id = {s["id"]: s for s in steps}
    widest = max(sum(1 for i in st if by_id[i]["kind"] == "read") for st in stages)
    return {
        "id": case["id"],
        "aliases": case.get("aliases", []),
        "title": case["title"],
        "question": case["question"],
        "askedBy": case["asked_by"],
        "who": case["who"],
        "wants": case["wants"],
        "whoLabels": [labels[w] for w in case["who"]],
        "featured": case.get("featured") or 0,
        "owner": case.get("owner", False),
        "core": case.get("core", 0),
        "serves": (
            {"n": case["core_use_case"], "title": cores[case["core_use_case"]]["title"]}
            if case.get("core_use_case")
            else None
        ),
        "summary": case["summary"],
        "situation": case.get("situation", ""),
        "flowIntro": flow_intro(case, stages),
        "avail": {"word": word, "why": why},
        "steps": steps_out,
        "stages": stages,
        "parallel": widest,
        "parallelText": parallel_text(case, stages),
        "systems": systems,
        "engineUsed": [{"crate": c, "label": l} for c, l in crates.items()],
        "agents": agents,
        "approvals": approvals,
        "answer": {"intro": ans["intro"], "statements": statements},
        "run": {"note": case["run_note"]},
        "standing": (
            {"when": case["standing"]["when"], "agent": case["standing"]["agent"]}
            if case.get("standing")
            else None
        ),
        "technical": technical,
    }


def claims(
    doc: dict, results: list[dict], sources: Sources
) -> list[tuple[str, str, str, str]]:
    """Every checkable claim of every use case, one row each: use case, claim, source file, line."""
    rows = []
    by_result = {r["id"]: r for r in results}

    def src(repo: str, tree: str, rel: str, line: int) -> tuple[str, str]:
        meta = sources.repo(repo).meta
        ref = meta["main_sha"][:10] if tree == "main" else meta.get("release_tag", "")
        return f"{repo}@{ref}:{rel}", str(line)

    for case in doc["use_cases"]:
        cid = case["id"]
        rows.append(
            (cid, f"Question: {case['question']}", "copy: not a checkable claim", "")
        )
        for step in case["steps"]:
            conn, tool = step.get("connector"), step.get("tool")
            if step.get("assistant"):
                rows.append(
                    (
                        cid,
                        f"Step {step['id']} ({step['label']}): no served agent does this; your assistant does",
                        "computed: no agent is named",
                        "",
                    )
                )
            if step.get("operation"):
                op = step["operation"]
                rows.append(
                    (
                        cid,
                        f"Step {step['id']}: arbora serves the operation {op['id']} with effect {op['effect']} under scope {op.get('scope') or 'none'}",
                        "arbora operations list (registry factory)",
                        "",
                    )
                )
            if step.get("stores"):
                st = step["stores"]
                rows.append(
                    (
                        cid,
                        f"Step {step['id']}: {st['plain']}",
                        *src(
                            conn,
                            "release",
                            st["path"],
                            sources.repo(conn)
                            .release.locate(st["path"], st["quote"])
                            .get("line", 0),
                        ),
                    )
                )
            if step.get("agent") and tool:
                rows.append(
                    (
                        cid,
                        f"Step {step['id']}: the prompt of {step['agent']} lists {tool}",
                        f"{step['agent']}",
                        "",
                    )
                )
            if conn and tool:
                repo = sources.repo(conn)
                for tree_name in ("release", "main"):
                    tree = repo.tree(tree_name)
                    hit = (
                        tree.find(
                            tool,
                            prefer=(
                                "connector_contracts",
                                "connector_sources",
                                "SKILL.md",
                                "prompts/",
                            ),
                        )
                        if tree.exists()
                        else None
                    )
                    if hit:
                        where = src(conn, tree_name, *hit)
                        kind = "reads" if step["kind"] == "read" else "changes state"
                        rows.append(
                            (
                                cid,
                                f"Step {step['id']} ({step['label']}): {conn} has the tool {tool}, which {kind}; found in the {tree_name} tree",
                                *where,
                            )
                        )
                        break
                if step.get("records"):
                    hit = repo.main.find(
                        f"{step['records']} a owl:Class"
                    ) or repo.main.find(f":{step['records']} ")
                    if hit:
                        rows.append(
                            (
                                cid,
                                f"Step {step['id']}: {conn} ontology has the record kind {step['records']}",
                                *src(conn, "main", *hit),
                            )
                        )
            if step.get("engine"):
                crate = step["engine"]["crate"]
                rows.append(
                    (
                        cid,
                        f"Step {step['id']} ({step['label']}): the medulla engine has the crate {crate}",
                        *src("medulla", "main", f"crates/{crate}/Cargo.toml", 1),
                    )
                )
            if step.get("planned"):
                row, repo = step["planned"]["row"], step["planned"]["repo"]
                if repo == "this":
                    hit = ("specs/usecase-catalogue/requirements.md", 0)
                    rows.append(
                        (
                            cid,
                            f"Step {step['id']}: {row} is a spec row of this site, not built yet",
                            f"this:{hit[0]}",
                            "",
                        )
                    )
                else:
                    hit = sources.repo(repo).main.find(f"`{row}`") or sources.repo(
                        repo
                    ).main.find(row)
                    if hit:
                        rows.append(
                            (
                                cid,
                                f"Step {step['id']}: {row} is a spec row of {repo}, not built yet",
                                *src(repo, "main", *hit),
                            )
                        )
        for ref in case.get("agents", []):
            owner, _, stem = ref.partition("/prompts/")
            p = sources.repo(owner).prompts()[stem]
            users = [s["id"] for s in case["steps"] if s.get("agent") == ref]
            rows.append(
                (
                    cid,
                    f"Agent {p['title']} is served by {owner} and does steps {', '.join(users)}",
                    *src(owner, p["which"], p["path"], 1),
                )
            )
        for join in case.get("joins", []):
            if join.get("contract"):
                hit = sources.repo("scion-sdk").main.find(f'name="{join["contract"]}"')
                if hit:
                    rows.append(
                        (
                            cid,
                            f"Join: link contract {join['contract']} ties {join['on']} between steps {' and '.join(join['between'])}",
                            *src("scion-sdk", "main", *hit),
                        )
                    )
            elif join.get("core_class"):
                rows.append(
                    (
                        cid,
                        f"Join: both sides roll up to the core class {join['core_class']}",
                        "medulla core ontology",
                        "",
                    )
                )
        for approval in case.get("approvals", []):
            for meta in by_result[cid]["rules"].get(approval["step"], []):
                r = meta["rule"]
                rows.append(
                    (
                        cid,
                        f"Approval for step {approval['step']} ({meta['polarity']}): {meta['item'][:300]}",
                        *src(r["repo"], "main", r["path"], meta.get("line", 0)),
                    )
                )
        for st in case["answer"]["statements"]:
            rows.append(
                (
                    cid,
                    f"Example answer (illustrative data): {st['text']}",
                    "copy: illustrative, labelled as an example on the page",
                    "",
                )
            )
        word = by_result[cid]["computed"]
        rows.append(
            (
                cid,
                f"Availability computed as {word}: "
                + "; ".join(t for _, t in by_result[cid]["reasons"])[:400],
                "computed by use-cases/tools/verify.py",
                "",
            )
        )
    return rows


def unreleased_rules(approval: dict, proven: set[str]) -> list[dict]:
    """A rule the case quotes from a part no public tree holds yet: shown as written, attributed to its file, labelled unreleased, never counted as proven."""
    out = []
    for rule in approval.get("rules", []):
        if rule["quote"] in proven:
            continue
        out.append(
            {
                "plain": rule.get("plain") or rule["quote"],
                "polarity": "unreleased",
                "exact": rule["quote"],
                "source_label": f"{rule['repo']}: {Path(rule['path']).name} (not yet released)",
                "source_url": f"{ORG_REPOS}/{rule['repo']}/tree/main/specs",
                "unreleased": True,
            }
        )
    return out


def cause_url(code: str, message: str) -> str:
    """The owning repository's specs, read from the repository a violation names."""
    hit = re.match(r"([\w-]+)/prompts/", message) if code == "AGENT_UNKNOWN" else None
    if code == "APPROVAL_QUOTE":
        hit = re.match(r"([\w-]+):", message)
    return f"{ORG_REPOS}/{hit.group(1)}/tree/main/specs" if hit else ""


def row_link(sources: Sources, repo: str, row: str) -> str:
    """The spec file that holds a planned row, as a link; the repository's specs when the row is not on main yet."""
    name = "knuckles-team.github.io" if repo == "this" else repo
    base = f"{ORG_REPOS}/{name}"
    if repo == "this":
        return f"{base}/blob/main/specs/usecase-catalogue/requirements.md"
    tree = sources.repo(repo)
    # a row that main does not define has no line to link to
    defined = tree.exists and row in tree.main.spec_rows()
    hit = tree.main.find(f"`{row}`") if defined else None
    if hit:
        return (
            f"{base}/blob/main/{hit[0]}#L{hit[1]}"
            if hit[1]
            else f"{base}/blob/main/{hit[0]}"
        )
    return f"{base}/tree/main/specs"


def head_sha() -> str:
    return (
        os.environ.get("GITHUB_SHA")
        or subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        ).stdout.strip()
    )


def write_release_catalogue(
    doc: dict,
    cases: list,
    sources: Sources,
    systems: dict,
    directory: Path,
    name: str,
) -> int:
    """The strict catalogue of a release candidate and its digest, written outside the published tree."""
    published = catalogue.document(doc, cases, sources, systems, head_sha())
    problems = catalogue.validate(published)
    if problems:
        print("CATALOGUE_INVALID  " + problems[0], file=sys.stderr)
        return 1
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text(
        json.dumps(published, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    digest = {
        "schema": "usecase-catalogue-release/1",
        "file": name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "use_cases": len(published["use_cases"]),
        "built_from": published["built_from"]["sha"],
    }
    (directory / (name.removesuffix(".json") + ".sha256.json")).write_text(
        json.dumps(digest, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"wrote the strict catalogue {path} ({digest['sha256']})")
    return 0


def write_derived(
    sources: Sources, systems: dict, cases: list[dict], out: Path, *, complete: bool
) -> dict[str, list[dict]]:
    """The cases that follow from what each connector declares, as data and as a page by connector."""
    document = derive.derive(sources, {k: v["name"] for k, v in systems.items()})
    written: dict[str, list[tuple[str, str]]] = {}
    for case in cases:
        for repo in case["systems"]:
            written.setdefault(repo, []).append((case["id"], case["title"]))
    styles = {
        "/*TOKENS*/": (ROOT / "site" / "tokens.css").read_text(encoding="utf-8"),
        "/*CSS*/": (ROOT / "site" / "app.css").read_text(encoding="utf-8"),
    }
    derive.write(document, derive.page_body(document, written), styles, out)
    questions = jobs.written_questions(ROOT / "data" / jobs.QUESTIONS)
    return jobs.by_agent(document, sources, questions, complete=complete)


def agent_links(agents: list[dict], served: set[str]) -> str:
    """The agents of a case, each linked to its own page; one that is planned only has none (ORG-CATALOGUE-R047)."""
    names = [
        f'<a href="../agents/{escape(a["id"])}/">{escape(a["name"])}</a>'
        if a["id"] in served
        else f"{escape(a['name'])} (planned)"
        for a in agents
    ]
    return ", ".join(names) or "your assistant"


def one_way_links(cases: list[dict], agents: list[dict]) -> list[str]:
    """Each case without an agent, and each link between a case and an agent that only one side holds."""
    # an agent that is planned only has no page yet; ``verify`` names it as a gap of the case
    served = {a["ref"] for a in agents}
    from_cases = {
        (c["id"], a["ref"]) for c in cases for a in c["agents"] if a["ref"] in served
    }
    from_agents = {(u["id"], a["ref"]) for a in agents for u in a["usecases"]}
    return [
        f"CASE_WITHOUT_AGENT  {c['id']}: no agent does a step of it"
        for c in cases
        if not c["agents"]
    ] + [
        f"AGENT_LINK_ONE_WAY  {case} and {ref} do not name each other"
        for case, ref in sorted(from_cases ^ from_agents)
    ]


def static_list(page: dict) -> str:
    """The use cases as plain HTML, so the page reads without a script; the script replaces it."""
    status = page["status"]
    served = {a["id"] for a in page["agents"]}
    names = {k: v["name"] for k, v in page["systems"].items()}
    parts = [
        "<h1>Use cases</h1>",
        f"<p>{escape(page['intro'])}</p>",
        (
            '<p>The same use cases as data: <a href="./catalogue/usecases.v2.json">catalogue/usecases.v2.json</a>. '
            "Turn on scripts to search and to see how each is answered.</p>"
            '<p><a href="./by-connector/">What you can ask and do, by connector</a></p>'
        ),
    ]
    for want in page["wants"]:
        group = [c for c in page["cases"] if c["wants"][0] == want["id"]]
        if not group:
            continue
        parts.append(f"<h2>{escape(want['label'])}</h2><ul>")
        for c in group:
            systems = ", ".join(names.get(s, s) for s in c["systems"])
            label = status[c["avail"]["word"]]["label"]
            old_ids = "".join(f'<span id="{escape(a)}"></span>' for a in c["aliases"])
            parts.append(
                f'<li id="{escape(c["id"])}">{old_ids}<a href="#{escape(c["id"])}">{escape(c["question"])}</a> '
                f"Uses {escape(systems)}. Done by {agent_links(c['agents'], served)}. {escape(label)}.</li>"
            )
        parts.append("</ul>")
    # One empty target for each agent page, so a link such as use-cases/#agent/<id> names an id that exists in the page itself.
    parts.append(
        "".join(f'<span id="agent/{escape(a["id"])}"></span>' for a in page["agents"])
    )
    return "".join(parts)


def build(
    sources_root: Path,
    out: Path | None,
    data_path: Path | None = None,
    claims_path: Path | None = None,
    only_verified: bool = False,
    omitted_path: Path | None = None,
    catalogue_out: Path | None = None,
    catalogue_name: str = "",
    publish_all: bool = False,
) -> int:
    data_path = data_path or ROOT / "data"
    doc: dict | None = None
    causes: dict[str, list] = {}
    try:
        if publish_all:
            doc = verify.load_doc(data_path)
            report, results = verify.verify_doc(doc, sources_root, allow_gaps=True)
            for gap in report.gaps:
                causes.setdefault(gap["use_case"], []).append(
                    {
                        "code": gap["code"],
                        "message": gap["message"],
                        "url": cause_url(gap["code"], gap["message"]),
                    }
                )
        else:
            report, results = verify.verify(data_path, sources_root)
    except verify.DataError as error:
        print(f"DATA_FILES  {error}", file=sys.stderr)
        return 1
    omitted: list[str] = []
    if report.errors and only_verified:
        # Publish only the cases the sources prove; a case with any violation is left out
        # and named. A violation that belongs to no case still stops the build, except a
        # core use case left without a case because its case was left out.
        omitted = sorted({e["use_case"] for e in report.errors if e["use_case"] != "-"})
        report.errors = [
            e
            for e in report.errors
            if e["use_case"] == "-" and e["code"] != "CORE_UNCOVERED"
        ]
        results = [r for r in results if r["id"] not in omitted]
    if report.errors:
        for e in report.errors:
            print(f"{e['code']}  {e['use_case']}: {e['message']}", file=sys.stderr)
        print(
            f"USECASE_VERIFY_FAIL: {len(report.errors)} violations; nothing built",
            file=sys.stderr,
        )
        return 1
    if doc is None:
        doc = verify.load_doc(data_path)
        team.assign(doc, Sources(sources_root))
    if publish_all:
        # Everything is published with an honest status. A case with a gap is at most Planned,
        # and a part that exists only on a public main is Planned too unless the main trees
        # were passed as the release candidate.
        for r in results:
            if r["id"] in causes or (
                r["computed"] == "next_release" and not Sources.main_overrides
            ):
                r["computed"] = verify.Availability.PLANNED
                if r["id"] not in causes:
                    r["reasons"].append(
                        (
                            verify.Availability.PLANNED,
                            "Everything named is on a public main branch, and the next release is not cut yet.",
                        )
                    )
    if omitted:
        doc["use_cases"] = [c for c in doc["use_cases"] if c["id"] not in omitted]
        print(f"OMITTED {len(omitted)}: {' '.join(omitted)}")
        if omitted_path:
            omitted_path.write_text(
                json.dumps(omitted, indent=2) + "\n", encoding="utf-8"
            )
    sources = Sources(sources_root)
    labels = {w["id"]: w["label"] for w in doc["who"]}
    by_id = {r["id"]: r for r in results}
    cores = {c["n"]: c for c in doc.get("core_use_cases", [])}
    cases = [
        resolve(c, by_id[c["id"]], sources, labels, cores) for c in doc["use_cases"]
    ]
    for c in cases:
        if publish_all:
            c["missing"] = [
                {"text": x["message"], "url": x.get("url", "")}
                for x in causes.get(c["id"], [])
            ]

            if c["featured"] and c["avail"]["word"] == "planned":
                c["featured"] = 0
        if c["featured"] and c["avail"]["word"] == "planned":
            print(
                f"FEATURED_PLANNED  {c['id']}: a planned use case cannot be featured",
                file=sys.stderr,
            )
            return 1
    order = {"works_today": 0, "next_release": 1, "planned": 2}
    cases.sort(
        key=lambda c: (c["featured"] or 99, order[c["avail"]["word"]], c["title"])
    )
    marks = icons(sources_root)
    systems = {}
    for key, v in doc["systems"].items():
        systems[key] = {
            "name": v["name"],
            "what": v["what"],
            "url": "" if v.get("nopage") else f"{ORG_PAGES}/{key}/",
            "icon": marks.get(key, ""),
        }
    if catalogue_out:
        return write_release_catalogue(
            doc, cases, sources, systems, catalogue_out, catalogue_name
        )
    details: dict = {}
    agents_dir = agent_directory(sources, sources_root, systems, cases, details)
    page = {
        "agents": agents_dir,
        "who": doc["who"],
        "wants": doc["wants"],
        "status": STATUS,
        "systems": systems,
        "intro": INTRO,
        "foot": FOOT,
        "canopy": "../architecture/",
        "cases": cases,
    }
    template = (ROOT / "site" / "template.html").read_text(encoding="utf-8")
    html = (
        template.replace(
            "/*TOKENS*/", (ROOT / "site" / "tokens.css").read_text(encoding="utf-8")
        )
        .replace("/*CSS*/", (ROOT / "site" / "app.css").read_text(encoding="utf-8"))
        .replace("/*JS*/", (ROOT / "site" / "app.js").read_text(encoding="utf-8"))
        .replace("/*STATIC*/", static_list(page))
    )
    rows = rows_of_parts.trace(
        doc["use_cases"],
        sources,
        (ROOT.parent / rows_of_parts.OWN_SPEC).read_text(encoding="utf-8"),
    )
    if data_path == ROOT / "data":
        register = json.loads(
            (ROOT / "data" / "long-questions.json").read_text(encoding="utf-8")
        )
        if lost := long_cases.problems(register, doc["use_cases"]):
            print("\n".join(lost), file=sys.stderr)
            return 1
    if data_path == ROOT / "data" and (
        untracked := [k for k, v in rows["cases"].items() if not v["row"]]
    ):
        print("PART_WITHOUT_ROW  " + ", ".join(untracked), file=sys.stderr)
        return 1
    rows_of_parts.add_links(cases, rows, lambda repo, row: row_link(sources, repo, row))
    html = html.replace(
        "/*DATA*/", json.dumps(page, ensure_ascii=False).replace("</", "<\\/")
    )
    broken = one_way_links(cases, agents_dir) if data_path == ROOT / "data" else []
    if broken:
        print("\n".join(broken), file=sys.stderr)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    agent_cases = write_derived(
        sources, systems, cases, out, complete=data_path == ROOT / "data"
    )
    (out / "catalogue" / "agent-cases.v1.json").write_text(
        json.dumps(
            {"schema": "agent-cases/1", "proof": "not run", "agents": agent_cases},
            ensure_ascii=False,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    (out / "catalogue" / "case-rows.v1.json").write_text(
        json.dumps(rows, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"parts without a requirement of their owner: {len(rows_of_parts.gaps(rows))}"
    )
    (out / "agents").mkdir(exist_ok=True)
    (out / "connector-facts.json").write_text(
        json.dumps(
            connector_facts(sources, sources_root),
            indent=1,
            ensure_ascii=False,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    (out / "agents-list.json").write_text(
        json.dumps(
            {"schema": "agents-list/1", "agents": agents_dir},
            ensure_ascii=False,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    for owner, texts in details.items():
        (out / "agents" / f"{owner}.json").write_text(
            json.dumps(texts, ensure_ascii=False, sort_keys=True), encoding="utf-8"
        )
    strict_doc = doc
    if publish_all:
        # The document arbora serves holds only what the released sources prove.
        proven = {
            c["id"]
            for c in cases
            if c["id"] not in causes and c["avail"]["word"] == "works_today"
        }
        strict_doc = {
            **doc,
            "use_cases": [c for c in doc["use_cases"] if c["id"] in proven],
        }
    published = catalogue.document(strict_doc, cases, sources, systems, head_sha())
    problems = catalogue.validate(published)
    if problems:
        print("CATALOGUE_INVALID  " + problems[0], file=sys.stderr)
        return 1
    if publish_all:
        words = [c["avail"]["word"] for c in cases]
        gaps = [
            {
                "id": cid,
                "kind": (
                    "effect_table_unreleased"
                    if any(x["code"] == "EFFECT_UNDECLARED" for x in found)
                    else "part_not_public_yet"
                ),
                "causes": found,
            }
            for cid, found in sorted(causes.items())
        ]
        print(
            f"PUBLISHED {len(cases)}: available {len(published['use_cases'])}, "
            f"planned {words.count('planned')}, next release {words.count('next_release')}, "
            f"with a cause listed {len(gaps)}"
        )
        if omitted_path:
            omitted_path.write_text(
                json.dumps(gaps, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
    (out / "catalogue").mkdir(exist_ok=True)
    (out / "catalogue" / "usecases.v2.json").write_text(
        json.dumps(published, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (out / "catalogue" / "usecases.v2.schema.json").write_text(
        json.dumps(catalogue.SCHEMA, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    digests = {
        name: hashlib.sha256((out / "catalogue" / name).read_bytes()).hexdigest()
        for name in ("usecases.v2.json", "usecases.v2.schema.json")
    }
    (out / "catalogue" / "digests.json").write_text(
        json.dumps(
            {"schema": "usecase-catalogue-digests/1", "sha256": digests},
            indent=1,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    if claims_path:
        rows = claims(doc, results, sources)
        claims_path.write_text(
            "use_case\tclaim\tsource\tline\n"
            + "\n".join(
                "\t".join(c.replace("\t", " ").replace("\n", " ") for c in r)
                for r in rows
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"wrote {len(rows)} claims -> {claims_path}")
    counts: dict[str, int] = {}
    for c in cases:
        counts[c["avail"]["word"]] = counts.get(c["avail"]["word"], 0) + 1
    print(f"built {len(cases)} use cases {counts} -> {out / 'index.html'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", required=True, type=Path)
    parser.add_argument(
        "--main-tree",
        action="append",
        default=[],
        metavar="REPO=DIR",
        help="read a repository's next-release tree from DIR instead of its main",
    )
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--catalogue-out",
        type=Path,
        help="write only the strict catalogue of a release candidate and its digest here",
    )
    parser.add_argument(
        "--catalogue-name",
        default="",
        help="the file name of that catalogue, usecases.v2.<arbora-version>.json",
    )
    parser.add_argument("--data", type=Path)
    parser.add_argument(
        "--claims", type=Path, help="write every checkable claim as a flat TSV"
    )
    parser.add_argument(
        "--only-verified",
        action="store_true",
        help="publish only the use cases the sources prove and name the ones left out",
    )
    parser.add_argument(
        "--omitted",
        type=Path,
        help="write the ids left out by --only-verified, or the causes listed by --publish-all",
    )
    parser.add_argument(
        "--publish-all",
        action="store_true",
        help="publish every use case with an honest status; a case with a part that is not public yet is Planned and its causes are listed",
    )
    args = parser.parse_args()
    if args.catalogue_out:
        if (
            args.only_verified
            or args.publish_all
            or not args.catalogue_name.endswith(".json")
        ):
            parser.error(
                "--catalogue-out is strict: give --catalogue-name NAME.json and no --only-verified"
            )
    elif args.only_verified and args.publish_all:
        parser.error("--only-verified and --publish-all exclude each other")
    elif not args.out:
        parser.error("--out is required unless --catalogue-out is given")
    for item in args.main_tree:
        name, _, path = item.partition("=")
        Sources.main_overrides[name] = Path(path)
    return build(
        args.sources,
        args.out,
        args.data,
        args.claims,
        args.only_verified,
        args.omitted,
        args.catalogue_out,
        args.catalogue_name,
        args.publish_all,
    )


if __name__ == "__main__":
    sys.exit(main())
