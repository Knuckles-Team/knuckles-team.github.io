"""Concrete jobs of an agent, read from the tools and the working steps it declares (ORG-CATALOGUE-R046).

An agent that lists forty tools can do more than its one stated goal. Its tools are grouped by the thing
they work on; each thing gives a question (what is there) and a job (what can be changed), in words made
from the tool names alone. An agent that lists no tools gets one job for each step of its way of working.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

READ = {
    "get": "Show", "list": "Show", "read": "Show", "show": "Show", "view": "Show", "fetch": "Show",
    "describe": "Show", "browse": "Show", "retrieve": "Show", "query": "Look up", "search": "Search",
    "find": "Find", "lookup": "Look up", "check": "Check", "verify": "Check", "validate": "Check",
    "test": "Check", "count": "Count", "compare": "Compare", "analyze": "Analyse", "inspect": "Look into",
    "status": "Check", "summarize": "Summarise", "watch": "Watch", "download": "Download", "export": "Export",
}  # fmt: skip
CHANGE = {
    "create": "add", "add": "add", "new": "add", "insert": "add", "register": "register", "upload": "upload",
    "import": "import", "update": "change", "set": "change", "edit": "change", "modify": "change",
    "patch": "change", "put": "change", "replace": "replace", "configure": "set up", "rename": "rename",
    "move": "move", "copy": "copy", "clone": "copy", "assign": "assign", "attach": "attach", "detach": "detach",
    "enable": "switch on", "disable": "switch off", "activate": "switch on", "deactivate": "switch off",
    "start": "start", "stop": "stop", "restart": "restart", "run": "run", "execute": "run", "trigger": "start",
    "launch": "start", "cancel": "cancel", "pause": "pause", "resume": "resume", "retry": "retry",
    "refresh": "refresh", "sync": "synchronise", "send": "send", "post": "add", "reply": "answer",
    "approve": "approve", "reject": "reject", "merge": "merge", "close": "close", "reopen": "open again",
    "open": "open", "archive": "archive", "restore": "restore", "share": "share", "unshare": "stop sharing",
    "invite": "invite", "delete": "remove", "remove": "remove", "clear": "clear", "purge": "remove for good",
    "reset": "reset", "revoke": "withdraw", "generate": "generate", "render": "render", "convert": "convert",
    "apply": "apply", "submit": "submit", "publish": "publish", "deploy": "deploy", "mark": "mark",
    "schedule": "schedule", "install": "install", "uninstall": "uninstall", "scale": "scale",
    "acknowledge": "acknowledge", "backup": "back up", "manage": "manage", "release": "release",
    "refuse": "refuse", "place": "place", "compact": "compact", "upsert": "change", "append": "add to",
    "link": "link", "unlink": "unlink", "build": "build", "draw": "draw", "plan": "plan", "draft": "draft",
    "propose": "propose", "record": "record", "write": "write", "save": "save", "load": "load",
    "transfer": "transfer", "lock": "lock", "unlock": "unlock", "block": "block", "unblock": "unblock",
    "ingest": "load", "scan": "scan", "encrypt": "encrypt", "extract": "extract", "split": "split",
}  # fmt: skip
#: The effects that ask a person first.
ASKS = frozenset({"destructive", "approval_required"})
QUESTIONS = "agent-questions.json"
#: So many tools with one first word make a program of its own.
MANY = 5
#: An agent with fewer groups than this gets one job for each verb.
FEW = 3
#: Words of a tool name that say how it is called, not what it is about.
FILLER = frozenset(
    [
        "all",
        "by",
        "id",
        "ids",
        "my",
        "the",
        "a",
        "an",
        "of",
        "for",
        "with",
        "bulk",
        "batch",
        "single",
        "many",
        "one",
        "v1",
        "v2",
        "v3",
        "api",
    ]
)
#: Tools that send any request, or that belong to the connector itself, are no job of their own.
PLUMBING = frozenset(
    [
        "get",
        "post",
        "put",
        "patch",
        "delete",
        "head",
        "request",
        "login",
        "logout",
        "raw",
        "graphql",
        "settings",
    ]
)


def own_words(repo: str, tools: list[str]) -> frozenset[str]:
    """The words that only name the system: those of the repository, and a first word most tools share."""
    first = Counter(t.split("_")[0] for t in tools)
    shared = {w for w, n in first.items() if n * 5 > len(tools) * 3}
    return frozenset((shared | set(repo.split("-"))) - set(READ) - set(CHANGE))


def parts_of(own: frozenset[str], tools: list[str]) -> dict[str, str]:
    """The programs one connector serves side by side: first words that many tools share and none dominates."""
    first = Counter(t.split("_")[0] for t in tools)
    if sum(n for w, n in first.items() if w in own) * 2 > len(tools):
        return {}
    many = {
        w
        for w, n in first.items()
        if n >= MANY and w not in own and w not in READ and w not in CHANGE
    }
    return {w: w.capitalize() for w in many} if len(many) > 1 else {}


def subject_of(tool: str, own: frozenset[str]) -> tuple[str, str] | None:
    """The verb and the thing of a tool name: ``x_get_all_blocked_services`` is get, ``blocked services``."""
    words = [w for w in tool.lower().split("_") if w]
    while len(words) > 1 and words[0] in own:
        words.pop(0)
    at = next((i for i, w in enumerate(words) if w in READ or w in CHANGE), None)
    verb = words.pop(at) if at is not None else ""
    if "by" in words[1:]:
        words = words[: words.index("by", 1)]
    words = [w for w in words if w not in FILLER]
    # ``file_list_files`` is about files, not about file files
    words = [
        w
        for i, w in enumerate(words)
        if one_key(w) not in {one_key(later) for later in words[i + 1 :]}
    ]
    if not words or (len(words) == 1 and words[0] in PLUMBING):
        return None
    return verb, " ".join(words)


def one_key(thing: str) -> str:
    """One key for singular and plural, so that ``list_rewrites`` and ``add_rewrite`` are about one thing."""
    head, _, last = thing.rpartition(" ")
    if last.endswith("ies") and len(last) > 4:
        last = last[:-3] + "y"
    elif re.search(r"(ss|x|ch|sh)es$", last):
        last = last[:-2]
    elif last.endswith("s") and not last.endswith(("ss", "us", "is")):
        last = last[:-1]
    return f"{head} {last}".strip()


def sentence(verbs: list[str], thing: str, system: str) -> str:
    """One line a person would say: ``Add, change or remove rewrites in AdGuard Home.``"""
    if verbs == ["use"]:
        return f"Use “{thing}” in {system}."
    said = " or ".join([", ".join(verbs[:-1]), verbs[-1]] if len(verbs) > 1 else verbs)
    return f"{said[0].upper()}{said[1:]} {thing} in {system}."


def jobs_of(
    tools: list[str],
    own: frozenset[str],
    effects: dict[str, str],
    asks: frozenset[str],
    system: str,
    parts: dict[str, str] | None = None,
) -> list[dict]:
    """The questions and jobs of one agent, the things with the most tools first."""
    things: dict[tuple[str, str], dict] = {}
    for tool in sorted(set(tools)):
        part = (parts or {}).get(tool.split("_")[0], "")
        found = subject_of(tool, own | {part.lower()} if part else own)
        if not found:
            continue
        verb, thing = found
        entry = things.setdefault(
            (part, one_key(thing)),
            {
                "said": thing,
                "ways": {},
                "where": f"{part} ({system})" if part else system,
            },
        )
        if len(thing) > len(entry["said"]):
            entry["said"] = thing
        way = (
            "read"
            if verb in READ or (not verb and effects.get(tool) == "read")
            else "change"
        )
        table = READ if way == "read" else CHANGE
        word = table.get(verb, "Show" if way == "read" else "use").lower()
        entry["ways"].setdefault(way, {}).setdefault(word, []).append(tool)
    groups = [
        (
            way,
            list(verbs),
            entry["said"],
            entry["where"],
            sorted(t for ts in verbs.values() for t in ts),
        )
        for _, entry in sorted(
            things.items(),
            key=lambda kv: (
                -sum(len(t) for w in kv[1]["ways"].values() for t in w.values()),
                kv[0],
            ),
        )
        for way, verbs in sorted(entry["ways"].items(), reverse=True)
    ]
    if len(groups) < FEW:  # a small agent: each verb is a job of its own
        groups = [
            (way, [word], entry["said"], entry["where"], ts)
            for entry in things.values()
            for way, verbs in sorted(entry["ways"].items(), reverse=True)
            for word, ts in verbs.items()
        ]
    return [
        {
            "question": sentence(verbs, thing, where),
            "tools": used,
            "asks_first": [t for t in used if effects.get(t) in asks],
        }
        for _, verbs, thing, where, used in groups
    ]


def written_questions(path: Path) -> dict[str, list[str]]:
    """The questions a person wrote for agents whose own tools give too few."""
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("schema") != "agent-questions/1":
        raise ValueError(
            f"AGENT_QUESTIONS_SCHEMA: {path.name} is not agent-questions/1"
        )
    return document["agents"]


def by_agent(
    document: dict, sources, written: dict[str, list[str]], *, complete: bool = True
) -> dict[str, list[dict]]:
    """The concrete use cases of every agent of ``document`` (derive.derive), most telling first.

    The written questions come first, then what its tools do, then the kinds of record it can read.
    ``complete`` is off only for a build over a few chosen connectors, which cannot know every agent.
    """
    agents = [c for c in document["cases"] if c["way"] == "act"]
    unknown = sorted(set(written) - {c["agent"] for c in agents})
    if complete and unknown:
        raise ValueError(f"QUESTION_FOR_UNKNOWN_AGENT: {', '.join(unknown)}")
    asked: dict[str, list[dict]] = {}
    listed: dict[str, set[str]] = {}
    for case in document["cases"]:
        for repo in case["connectors"]:
            if case["way"] == "ask":
                asked.setdefault(repo, []).append(case)
            elif case["way"] == "act":
                listed.setdefault(repo, set()).update(case["tools"])
    own = {repo: own_words(repo, sorted(tools)) for repo, tools in listed.items()}
    parts = {repo: parts_of(own[repo], sorted(tools)) for repo, tools in listed.items()}
    effects = {repo: sources.repo(repo).main.tool_effects() for repo in listed}
    found: dict[str, list[dict]] = {}
    for agent in agents:
        repo, tools = agent["connectors"][0], agent["tools"]
        jobs = [
            {"question": q, "tools": [], "asks_first": []}
            for q in written.get(agent["agent"], [])
        ]
        jobs += jobs_of(
            tools,
            own[repo],
            effects[repo],
            ASKS,
            document["systems"].get(repo, repo),
            parts[repo],
        )
        jobs += [
            {"question": c["question"], "tools": c["tools"], "asks_first": []}
            for c in asked.get(repo, [])
            if set(c["tools"]) & set(tools)
        ]
        seen: set[str] = set()
        found[agent["agent"]] = [
            j for j in jobs if not (j["question"] in seen or seen.add(j["question"]))
        ]
    few = sorted(a for a, jobs in found.items() if len(jobs) < FEW)
    if complete and few:
        raise ValueError(
            f"AGENT_WITH_TOO_FEW_CASES: {', '.join(few)}; write {FEW} questions for each in {QUESTIONS}"
        )
    return found
