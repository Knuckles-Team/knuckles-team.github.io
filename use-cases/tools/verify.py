"""Verify every use case against the real repositories; fail on any violation.

Spec: ORG-CATALOGUE-R002 (named things are real), R001 (the step graph is a
true dependency graph), R004 (availability is computed, never written) and
R005 (an action names a real operation and its real approval rule).

Usage: python3 verify.py --sources <root> [--data <usecases.json>] [--report <out.json>]

The checks, per use case:

  connector   the repository exists, is not archived and has a release;
  tool        each named tool is in the connector's declared tools, and a read
              step names a read operation while an act step names a write one;
  agent       each agent is a prompt the connector (or arbora) serves, and a
              step's agent belongs to the step's own connector;
  records     each record class is in the connector's ontology pack;
  join        both sides roll up to the one shared medulla core class named;
  engine      each engine capability is a real medulla crate;
  approval    each action's approval rule is a quotation found verbatim in a
              named file of a real repository, and the act step's agent is
              the prompt that carries it;
  graph       steps form an acyclic graph, no step waits on itself or on a
              step that does not exist; stages are computed from it;
  availability the computed availability (released, next release, planned) is
              never weaker than the claim written in the data;
  public      no private host, path or internal name appears anywhere.

The computed availability is the answer the page shows. Standard library only.
"""

import argparse
import enum
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import team
from sources import SPEC_ROW, OperationsDumpMissing, Repo, Sources

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE.parent / "data"

READ_VERBS = frozenset(
    [
        "get",
        "list",
        "search",
        "find",
        "query",
        "read",
        "fetch",
        "check",
        "describe",
        "lookup",
        "show",
        "download",
        "stats",
        "view",
        "count",
        "scan",
        "history",
        "validate",
        "test",
        "inspect",
        "browse",
        "export",
        "retrieve",
        "compare",
        "analyze",
        "analyse",
        "summarize",
        "resolve",
    ]
)
ACT_VERBS = frozenset(
    [
        "create",
        "add",
        "update",
        "delete",
        "remove",
        "set",
        "move",
        "restart",
        "start",
        "stop",
        "rotate",
        "revoke",
        "approve",
        "post",
        "send",
        "publish",
        "upload",
        "store",
        "restore",
        "share",
        "run",
        "apply",
        "trigger",
        "import",
        "enable",
        "disable",
        "assign",
        "cancel",
        "close",
        "open",
        "edit",
        "patch",
        "put",
        "write",
        "register",
        "deploy",
        "rename",
        "copy",
        "archive",
        "unarchive",
        "merge",
        "reopen",
        "reset",
        "sync",
        "mark",
        "pause",
        "resume",
        "ingest",
        "build",
        "submit",
        "refresh",
        "clear",
        "append",
        "insert",
        "upsert",
        "grant",
        "invite",
        "join",
        "leave",
        "pin",
        "unpin",
        "reply",
        "react",
        "scale",
        "queue",
        "drain",
        "cordon",
        "uncordon",
        "rollback",
        "delete_secret",
    ]
)

NO_APPROVAL = re.compile(r"\bneeds? no approval\b")
ASKING_EFFECTS = frozenset({"approval_required", "destructive", "publishing"})
OPERATION_EFFECT_CLASS = {
    "read": "read",
    "write": "write_safe",
    "admin": "approval_required",
    "destructive": "destructive",
}


# operations that answer a closed set of named questions: where arbora declares the set
QUESTION_LISTS = {"spec.query": ("arbora/api/ops/development.py", "Question")}


def served_questions(tree, op_id: str) -> set[str]:
    """The questions a tree of arbora accepts for the operation."""
    path, name = QUESTION_LISTS[op_id]
    declared = re.search(
        rf"^{name} = Literal\[(.*?)\]", tree.text(path), re.MULTILINE | re.DOTALL
    )
    return set(re.findall(r'"([a-z_]+)"', declared[1])) if declared else set()


def check_question(step: dict, cid: str, arbora, report: "Report", note) -> None:
    """A step that asks a named question names it, and arbora accepts that name."""
    operation = step.get("operation") or {}
    if operation.get("id") not in QUESTION_LISTS:
        return
    sid, question = step["id"], operation.get("question")
    if not question:
        report.fail(
            cid, "QUESTION_MISSING", f"{sid}: {operation['id']} names no question"
        )
    elif step.get("planned"):
        return
    elif question not in served_questions(arbora.main, operation["id"]):
        report.fail(
            cid,
            "QUESTION_UNKNOWN",
            f"{sid}: arbora accepts no question {question}; claim the step as planned with its spec row instead",
        )
    elif arbora.release.exists() and question not in served_questions(
        arbora.release, operation["id"]
    ):
        note(
            Availability.NEXT_RELEASE,
            f"The question {question} is on the arbora main branch only.",
        )


def declared_effect(step: dict, sources: Sources) -> str | None:
    """The effect class a step's operation or tool declares; None when it declares none.

    An arbora operation declares its effect in the operations dump; a connector tool in its
    server annotations or in the approval lists of its own prompts. Nothing is inferred
    from a name."""
    if step.get("operation"):
        arbora = sources.repo("arbora")
        for tree in (arbora.release, arbora.main):
            if not tree.exists():
                continue
            try:
                spec = tree.operations().get(step["operation"]["id"])
            except OperationsDumpMissing:
                continue
            if spec:
                return OPERATION_EFFECT_CLASS.get(spec["effect"])
        return None
    if step.get("tool") and step.get("connector"):
        repo = sources.repo(step["connector"])
        for tree in (repo.release, repo.main):
            if tree.exists() and step["tool"] in tree.tool_effects():
                return tree.tool_effects()[step["tool"]]
    return None


def asks_for(effect: str | None) -> bool:
    """The one place that decides whether a step asks a person."""
    return effect in ASKING_EFFECTS


class Availability(enum.StrEnum):
    """The one closed ordering of availability: planned < next_release < works_today.

    A part found in no tree is not a value of this enumeration; it is a refusal
    (PART_MISSING). ``weakest`` is the only meet."""

    PLANNED = "planned"
    NEXT_RELEASE = "next_release"
    WORKS_TODAY = "works_today"

    @property
    def rank(self) -> int:
        return list(type(self)).index(self)


STEP_KINDS = {"read", "reason", "act", "input"}
INPUT_FROM = {"person", "step", "record"}

# Private words and paths that never appear on a public page.
PROMISE = re.compile(
    r"never changes|only reads|nothing is (?:applied|changed)|waits for (?:you|a person)|nothing is saved until|never places|confirms every|before anything|only after you",
    re.IGNORECASE,
)
NUMBER_WORDS = re.compile(
    r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|twelve|both|single)\b",
    re.IGNORECASE,
)
PRIVATE = re.compile(
    r"(\.arpa\b|heavenhomestead|/home/|/var/tmp|r14-disk|\bR510\b|\bR710\b|\bR820\b|"
    r"\bGB10\b|\bSL5\b|\bGR1080\b|homelab|PK-MED|knucklessg1@|\bQwen)",
    re.IGNORECASE,
)


def spec_rows(sources: Sources, name: str) -> frozenset[str]:
    """Spec rows of a repository on main; "this" is the repository this
    directory lives in (its ``specs/`` tree sits beside ``use-cases/``)."""
    if name == "this":
        found: set[str] = set()
        for path in HERE.parent.parent.glob("specs/**/requirements.md"):
            found.update(SPEC_ROW.findall(path.read_text(encoding="utf-8")))
        return frozenset(found)
    return sources.repo(name).main.spec_rows()


#: Violations that only say a named part is not in the public sources yet: an agent, a rule
#: quoted from it, a spec row, a test, a tool effect, a linkable application or a trigger.
GAP_CODES = frozenset(
    {
        "AGENT_UNKNOWN",
        "APPROVAL_QUOTE",
        "DOOR_UNTESTED",
        "EFFECT_UNDECLARED",
        "JOIN_APP_NOT_LINKABLE",
        "OPERATION_AWAITED",
        "OPERATION_UNTESTED",
        "PLANNED_REPO",
        "PLANNED_ROW",
        "STANDING_TRIGGER",
    }
)


class Report:
    def __init__(self, allow_gaps: bool = False):
        self.errors: list[dict] = []
        self.gaps: list[dict] = []
        self.allow_gaps = allow_gaps

    def fail(self, case: str, code: str, message: str) -> None:
        entry = {"use_case": case, "code": code, "message": message}
        if self.allow_gaps and code in GAP_CODES:
            self.gaps.append(entry)
        else:
            self.errors.append(entry)


def verb_of(tool: str, prefix: str) -> str:
    """The first word of the name that is a known read or write verb."""
    rest = tool[len(prefix) + 1 :] if prefix and tool.startswith(prefix + "_") else tool
    for word in rest.split("_"):
        if word in READ_VERBS or word in ACT_VERBS:
            return word
    return rest.split("_")[0]


# writes whose name holds no write verb
WRITE_TOOLS = frozenset({"rm_git_clone", "rm_git_commit"})


# reads whose name holds a word that is a write elsewhere: a synchronous
# astronomy query and a bounded read-only statement
READ_TOOLS = frozenset(
    {"exoplanet_tap_tap_sync", "gaia_tap_tap_sync", "trino_run_query"}
)


def tool_kind_fault(
    kind: str, tool: str, prefix: str, declared: str | None = None
) -> str | None:
    """Why a step of this kind cannot use the tool, judged from the tool's name.

    ``declared`` is the effect the connector states for the tool: a tool stated to
    write or to ask is an act whatever its name says. A stated read frees nothing."""
    verb = verb_of(tool, prefix)
    if tool in READ_TOOLS:
        return (
            f"{tool} does not look like a write but the step is an act"
            if kind == "act"
            else None
        )
    writes = tool in WRITE_TOOLS or verb in ACT_VERBS
    if kind == "act" and declared not in (None, "read"):
        return None
    if kind == "read" and writes and (tool in WRITE_TOOLS or verb not in READ_VERBS):
        return f"{tool} writes but the step is a read"
    if kind == "act" and not writes:
        return f"{tool} does not look like a write but the step is an act"
    return None


def stages_of(steps: list[dict]) -> list[list[str]]:
    """ASAP layering: a step runs in the first stage after all it waits for."""
    ids = [s["id"] for s in steps]
    after = {
        s["id"]: list(s.get("after", [])) + list(s.get("after_yes", [])) for s in steps
    }
    level: dict[str, int] = {}

    def depth(node: str, trail: tuple[str, ...]) -> int:
        if node in trail:
            raise ValueError(f"cycle through {node}")
        if node not in level:
            level[node] = (
                0
                if not after[node]
                else 1 + max(depth(p, trail + (node,)) for p in after[node])
            )
        return level[node]

    for node in ids:
        depth(node, ())
    out: list[list[str]] = [[] for _ in range(max(level.values(), default=-1) + 1)]
    for node in ids:
        out[level[node]].append(node)
    return out


def check_graph(case: dict, report: Report) -> None:
    cid = case["id"]
    ids = [s["id"] for s in case["steps"]]
    if len(set(ids)) != len(ids):
        report.fail(cid, "STEP_DUPLICATE", "two steps share an id")
        return
    for step in case["steps"]:
        if step.get("after_yes") and step.get("kind") != "act":
            report.fail(
                cid,
                "YES_EDGE_KIND",
                f"{step['id']}: only a step that changes something can wait for your yes",
            )
        for dep in list(step.get("after", [])) + list(step.get("after_yes", [])):
            if dep == step["id"]:
                report.fail(cid, "STEP_CYCLE", f"{step['id']} waits on itself")
            elif dep not in ids:
                report.fail(
                    cid, "STEP_DEPENDENCY_UNKNOWN", f"{step['id']} waits on {dep}"
                )
        if step.get("kind") not in STEP_KINDS:
            report.fail(
                cid,
                "STEP_KIND",
                f"{step['id']}: kind must be one of {sorted(STEP_KINDS)}",
            )
    try:
        stages_of(case["steps"])
    except (ValueError, KeyError, RecursionError) as error:
        report.fail(cid, "STEP_CYCLE", str(error))
    # An act step must wait for something that read, and must carry an approval,
    # unless it quotes the owner's sentence that none is needed.
    approved = {a["step"] for a in case.get("approvals", [])}
    for step in case["steps"]:
        free = NO_APPROVAL.search(step.get("no_approval", {}).get("quote", ""))
        if step.get("kind") == "act" and step["id"] not in approved and not free:
            report.fail(
                cid, "ACT_WITHOUT_APPROVAL", f"{step['id']} acts but names no approval"
            )
    for approval in case.get("approvals", []):
        if "asks" in approval:
            report.fail(
                cid,
                "ASKS_STORED",
                f"{approval['step']}: whether a step asks a person is computed from its declared effect and its rules, never written",
            )
        target = next((s for s in case["steps"] if s["id"] == approval["step"]), None)
        if target is None or target.get("kind") != "act":
            report.fail(
                cid,
                "APPROVAL_TARGET",
                f"approval on {approval['step']}, which is not an act step",
            )


def release_state(repo: Repo, kind: str, name: str) -> Availability | None:
    """The availability of a tool, prompt or crate; None when it is in no tree."""

    def has(tree) -> bool:
        if kind == "tool":
            return name in tree.documented_tools()
        if kind == "prompt":
            return name in tree.prompts()
        if kind == "crate":
            return name in tree.crates()
        if kind == "class":
            return name in tree.classes()
        return False

    if repo.release.exists() and has(repo.release):
        return Availability.WORKS_TODAY
    if has(repo.main):
        return Availability.NEXT_RELEASE
    return None


def weakest(states: list[Availability]) -> Availability:
    """The meet of the ordering; the meet of nothing is works_today."""
    return (
        min(states, key=lambda s: Availability(s).rank)
        if states
        else Availability.WORKS_TODAY
    )


def ancestors(tree_pack, tree_core, start: str) -> set[str]:
    """Every class name above ``start`` through the pack and the core."""
    seen: set[str] = set()
    todo = [start]
    while todo:
        name = todo.pop()
        parents = tree_pack.get(name) or tree_core.get(name) or ()
        for curie in parents:
            local = curie.split(":", 1)[1]
            if local not in seen:
                seen.add(local)
                todo.append(local)
    return seen


def contract_classes(scion: Repo, name: str) -> set[str] | None:
    """The record classes a shipped link contract lets take a role."""
    text = scion.main.text("scion_sdk/links/entries.py")
    start = text.find(f'name="{name}"')
    if start < 0:
        return None
    end = text.find("LinkContract(", start)
    block = text[start : end if end > 0 else len(text)]
    found: set[str] = set()
    for tuple_body in re.findall(r"_classes=\(([^)]*)\)", block, flags=re.DOTALL):
        found.update(re.findall(r'"([A-Za-z0-9_]+)"', tuple_body))
    return found


def check_join(case, join, steps, sources, medulla, note, report) -> None:
    """A join is one of three real things, each checked against its source."""
    cid = case["id"]
    kind = join["kind"]
    sides = []
    for ref in join["between"]:
        step = steps.get(ref)
        if (
            not step
            or not step.get("connector")
            or (kind == "shared-class" and not step.get("records"))
        ):
            report.fail(
                cid,
                "JOIN_SIDE",
                f"join side {ref} is not a connector step"
                + (" with records" if kind == "shared-class" else ""),
            )
        else:
            sides.append(step)
    if kind == "shared-class":
        core = join["core_class"]
        if core not in medulla.main.core_classes():
            report.fail(cid, "JOIN_CORE", f"{core} is not a medulla core class")
            return
        for side in sides:
            repo = sources.repo(side["connector"])
            reach = ancestors(
                repo.main.classes(), medulla.main.core_classes(), side["records"]
            )
            if core not in reach and side["records"] != core:
                report.fail(
                    cid,
                    "JOIN_NOT_SHARED",
                    f"{side['connector']}.{side['records']} does not roll up to core {core}",
                )
        in_release = core in medulla.release.core_classes()
        note(
            Availability.WORKS_TODAY if in_release else Availability.NEXT_RELEASE,
            f"The shared kind {core} is {'in' if in_release else 'not yet in'} the released engine ({version_of(medulla)}).",
        )
    elif kind == "link-key":
        scion = sources.repo("scion-sdk")
        contract = join["contract"]
        allowed = contract_classes(scion, contract)
        if allowed is None:
            report.fail(
                cid, "JOIN_CONTRACT", f"{contract} is not a link contract of scion-sdk"
            )
            return
        for side in sides:
            repo = sources.repo(side["connector"])
            if side.get("records") and side["records"] not in allowed:
                report.fail(
                    cid,
                    "JOIN_ROLE",
                    f"{side['records']} may not take a role in {contract}",
                )
            package_text = "".join(
                path.read_text(encoding="utf-8", errors="replace")
                for pkg in repo.main.packages()
                for path in (repo.main.root / pkg).glob("*.py")
            )
            if contract not in package_text:
                report.fail(
                    cid,
                    "JOIN_EMISSION",
                    f"{side['connector']} does not emit {contract}",
                )
            tests = repo.main.root / "tests"
            bound = tests.is_dir() and any(
                contract in path.read_text(encoding="utf-8", errors="replace")
                for path in tests.rglob("*.py")
            )
            if not bound:
                report.fail(
                    cid,
                    "JOIN_TEST",
                    f"{side['connector']} has no test bound to {contract}",
                )
        planned = join["planned"]
        if planned["row"] not in spec_rows(sources, planned["repo"]):
            report.fail(
                cid,
                "PLANNED_ROW",
                f"{planned['row']} is not a spec row on {planned['repo']} main",
            )
        note(
            Availability.PLANNED,
            f"Each connector already writes the shared {join['on']} key, but the engine does not yet answer across it ({planned['row']}).",
        )
    elif kind == "approved-edge":
        row = join["row"]
        if row["row"] not in spec_rows(sources, row["repo"]):
            report.fail(
                cid,
                "PLANNED_ROW",
                f"{row['row']} is not a spec row on {row['repo']} main",
            )
        crate = join["engine"]
        state = release_state(medulla, "crate", crate)
        if state is None:
            report.fail(cid, "ENGINE_CRATE", f"{crate} is not a medulla crate")
            return
        # The approval of a same-as link is enforced by a guard in the engine;
        # the join is as available as that guard is.
        guard = join["guard"]
        if (medulla.release.root / guard).is_file():
            gstate = Availability.WORKS_TODAY
        elif (medulla.main.root / guard).is_file():
            gstate = Availability.NEXT_RELEASE
        else:
            report.fail(cid, "JOIN_GUARD", f"{guard} is not a file of medulla")
            return
        # The engine can only link applications it can name: a closed list must hold both sides.
        proposal = next(
            (
                p
                for p in (medulla.next.root / "crates").glob(
                    "*/src/entity_link_proposal.rs"
                )
            ),
            None,
        )
        if proposal is None:
            report.fail(
                cid, "JOIN_LINK_MODEL", "the engine has no entity-link proposal model"
            )
            return
        text = proposal.read_text(encoding="utf-8", errors="replace")
        if "pub enum AttachedApplication" in text:
            body = (
                text.split("pub enum AttachedApplication", 1)[1]
                .split("}", 1)[0]
                .lower()
                .replace("_", "")
            )
            for ref in join["between"]:
                conn = steps[ref]["connector"]
                word = re.sub(r"(-api|-mcp|-agent)$", "", conn).replace("-", "")
                if word not in body:
                    report.fail(
                        cid,
                        "JOIN_APP_NOT_LINKABLE",
                        f"the engine's list of linkable applications has no {conn}; the join cannot be made even in the next release",
                    )
                    return
        final = weakest([state, gstate])
        note(
            final,
            f"Joining across a link a person has approved ({row['row']}) uses {crate} and its approval guard, "
            + (
                "both in the released engine."
                if final == Availability.WORKS_TODAY
                else f"not yet both in the released engine ({version_of(medulla)})."
            ),
        )
    else:
        report.fail(cid, "JOIN_KIND", f"unknown join kind {kind!r}")


def version_of(repo: Repo) -> str:
    return repo.meta.get("release_tag") or "no release"


STANDING_OPERATIONS = ("schedules.create", "schedules.runs")


def check_standing(case: dict, sources: Sources, report: Report, note) -> None:
    """A standing job runs on its own: its trigger is one its built-in agent declares,
    and arbora serves the operations that set it up and list what each run produced."""
    standing = case.get("standing")
    if not standing:
        return
    cid = case["id"]
    agent = standing["agent"]
    stem = agent.partition("/prompts/")[2]
    if agent not in case.get("agents", []):
        report.fail(cid, "STANDING_AGENT", f"{agent} is not an agent of this case")
    arbora = sources.repo("arbora")
    if not arbora.exists:
        report.fail(cid, "OPERATION_SOURCE", "arbora is not fetched")
        return
    when = standing["when"]
    planned = standing.get("planned")
    if planned:
        # The trigger is not in the agent catalogue yet: it is Planned, and only while a
        # spec row for it exists.
        if planned["row"] not in spec_rows(sources, planned["repo"]):
            report.fail(
                cid,
                "PLANNED_ROW",
                f"{planned['row']} is not a spec row on {planned['repo']} main",
            )
        note(
            Availability.PLANNED,
            f"The trigger '{when}' is written down ({planned['row']}) but the agent does not declare it yet.",
        )
    elif arbora.release.exists() and when in arbora.release.builtin_triggers().get(
        stem, ()
    ):
        note(
            Availability.WORKS_TODAY,
            f"The agent {stem} declares the trigger '{when}' in the released arbora.",
        )
    elif when in arbora.main.builtin_triggers().get(stem, ()):
        note(
            Availability.NEXT_RELEASE,
            f"The agent {stem} declares the trigger '{when}' on the arbora main branch only.",
        )
    else:
        report.fail(cid, "STANDING_TRIGGER", f"{stem} declares no trigger '{when}'")
    if set(standing["operations"]) != set(STANDING_OPERATIONS):
        report.fail(
            cid,
            "STANDING_OPERATION",
            f"a standing job names {', '.join(STANDING_OPERATIONS)}",
        )
    for op_id in standing["operations"]:
        try:
            released = (
                arbora.release.operations().get(op_id)
                if arbora.release.exists()
                else None
            )
            current = arbora.main.operations().get(op_id)
        except OperationsDumpMissing as missing:
            report.fail(cid, "OPERATION_DUMP", str(missing))
            return
        if released and op_id in arbora.release.operation_tested():
            note(
                Availability.WORKS_TODAY,
                f"The operation {op_id} is served and tested in the released arbora.",
            )
        elif current and op_id in arbora.main.operation_tested():
            note(
                Availability.NEXT_RELEASE,
                f"The operation {op_id} is served and tested on the arbora main branch only.",
            )
        else:
            report.fail(
                cid, "STANDING_OPERATION", f"{op_id} is not a tested arbora operation"
            )


def check_case(case: dict, sources: Sources, report: Report) -> dict:
    cid = case["id"]
    states: list[tuple[str, str]] = []
    check_graph(case, report)
    medulla = sources.repo("medulla")
    steps = {s["id"]: s for s in case["steps"]}

    def note(state: str, reason: str) -> None:
        states.append((state, reason))

    def tool_reason(repo: Repo, state: str, what: str) -> str:
        if state == Availability.WORKS_TODAY:
            return f"{what} is in the released {repo.name} {version_of(repo)}."
        return f"{what} is on {repo.name} main but not yet in its newest release ({version_of(repo)})."

    for step in case["steps"]:
        sid = step["id"]
        engine = step.get("engine")
        planned = step.get("planned")
        conn = step.get("connector")
        check_question(step, cid, sources.repo("arbora"), report, note)
        if planned:
            if planned["repo"] != "this" and not sources.repo(planned["repo"]).exists:
                report.fail(
                    cid, "PLANNED_REPO", f"{sid}: {planned['repo']} is not a repository"
                )
            elif planned["row"] not in spec_rows(sources, planned["repo"]):
                report.fail(
                    cid,
                    "PLANNED_ROW",
                    f"{sid}: {planned['row']} is not a spec row on {planned['repo']} main",
                )
            where = (
                "this site's specification"
                if planned["repo"] == "this"
                else f"the {planned['repo']} specification"
            )
            note(
                Availability.PLANNED,
                f"{step['label']} is written down in {where} but not built yet.",
            )
            continue
        if step["kind"] == "input":
            source = step.get("source") or {}
            if source.get("from") not in INPUT_FROM or not source.get("ref"):
                report.fail(
                    cid,
                    "INPUT_SOURCE",
                    f"{sid}: an input step must say where it comes from (person, step or record) and name it",
                )
            elif source["from"] == "step" and source["ref"] not in {
                s["id"] for s in case["steps"]
            }:
                report.fail(
                    cid,
                    "INPUT_SOURCE",
                    f"{sid}: it comes from step {source['ref']}, which does not exist",
                )
            elif source["from"] == "step" and source["ref"] not in step.get(
                "after", []
            ):
                report.fail(
                    cid,
                    "INPUT_SOURCE",
                    f"{sid}: it comes from step {source['ref']} but is not drawn after it",
                )
            if (
                step.get("connector")
                or step.get("tool")
                or step.get("agent")
                or step.get("operation")
                or step.get("engine")
            ):
                report.fail(
                    cid,
                    "INPUT_STEP",
                    f"{sid}: an input step is something a person supplies; it names no tool, agent or engine",
                )
            continue
        door = step.get("door")
        if door:
            arbora = sources.repo("arbora")
            if not arbora.exists:
                report.fail(cid, "DOOR_SOURCE", "arbora is not fetched")
                continue
            if step["kind"] not in ("read", "reason"):
                report.fail(
                    cid, "DOOR_KIND", f"{sid}: a door list is read, not changed"
                )
            test_file, _, test_name = door["test"].partition("::")

            def bound(tree, test_file=test_file, test_name=test_name) -> bool:
                text = tree.text(test_file) if tree.exists() else ""
                return bool(text) and f"def {test_name}(" in text

            if arbora.release.exists() and bound(arbora.release):
                note(
                    Availability.WORKS_TODAY,
                    f"The door list {door['surface']} is served and tested in the released arbora ({version_of(arbora)}).",
                )
            elif bound(arbora.main):
                note(
                    Availability.NEXT_RELEASE,
                    f"The door list {door['surface']} is served and tested on the arbora main branch but not in its newest release ({version_of(arbora)}).",
                )
            else:
                report.fail(
                    cid,
                    "DOOR_UNTESTED",
                    f"{sid}: no test {door['test']} exists in arbora; claim the step as planned with its spec row instead",
                )
            continue
        operation = step.get("operation")
        if operation:
            arbora = sources.repo("arbora")
            if not arbora.exists:
                report.fail(cid, "OPERATION_SOURCE", "arbora is not fetched")
                continue
            op_id = operation["id"]
            try:
                released = (
                    arbora.release.operations().get(op_id)
                    if arbora.release.exists()
                    else None
                )
                current = arbora.main.operations().get(op_id)
            except OperationsDumpMissing as missing:
                report.fail(cid, "OPERATION_DUMP", f"{sid}: {missing}")
                continue
            spec = released or current
            if spec is None and op_id in arbora.main.awaited_operations():
                report.fail(
                    cid,
                    "OPERATION_AWAITED",
                    f"{sid}: {op_id} is declared on main and not offered yet",
                )
                continue
            if spec is None:
                report.fail(
                    cid,
                    "OPERATION_UNKNOWN",
                    f"{sid}: {op_id} is not an operation arbora serves",
                )
                continue
            if spec["effect"] != operation["effect"]:
                report.fail(
                    cid,
                    "OPERATION_EFFECT",
                    f"{sid}: {op_id} has effect {spec['effect']}, not {operation['effect']}",
                )
            wanted = operation.get("scope", "")
            if spec["scopes"] and wanted not in spec["scopes"]:
                report.fail(
                    cid,
                    "OPERATION_SCOPE",
                    f"{sid}: {op_id} is not served under the scope {wanted!r}",
                )
            elif not spec["scopes"] and wanted:
                report.fail(
                    cid,
                    "OPERATION_SCOPE",
                    f"{sid}: {op_id} is served under no scope, so none can be named",
                )
            if (spec["effect"] == "read") != (step["kind"] in ("read", "reason")):
                report.fail(
                    cid,
                    "OPERATION_KIND",
                    f"{sid}: the step is a {step['kind']} but {op_id} has effect {spec['effect']}",
                )
            if released and op_id in arbora.release.operation_tested():
                note(
                    Availability.WORKS_TODAY,
                    f"The operation {op_id} is served and tested in the released arbora ({version_of(arbora)}).",
                )
            elif current and op_id in arbora.main.operation_tested():
                note(
                    Availability.NEXT_RELEASE,
                    f"The operation {op_id} is served and tested on the arbora main branch but not in its newest release ({version_of(arbora)}).",
                )
            else:
                report.fail(
                    cid,
                    "OPERATION_UNTESTED",
                    f"{sid}: {op_id} is served but no test names it; claim the step as planned with its spec row instead",
                )
            if step.get("agent") and step["agent"] not in case.get("agents", []):
                report.fail(
                    cid,
                    "AGENT_UNKNOWN",
                    f"{sid}: agent {step['agent']} is not listed among the use case's agents",
                )
            continue
        if engine:
            if not medulla.exists:
                report.fail(cid, "ENGINE_SOURCE", "medulla is not fetched")
                continue
            state = release_state(medulla, "crate", engine["crate"])
            if state is None:
                report.fail(
                    cid,
                    "ENGINE_CRATE",
                    f"{sid}: {engine['crate']} is not a medulla crate",
                )
                continue
            method = engine.get("served")
            if not method:
                report.fail(
                    cid,
                    "ENGINE_NOT_SERVED",
                    f"{sid}: an engine step must name the served method a user calls",
                )
                continue
            if method not in medulla.main.served_methods():
                report.fail(
                    cid,
                    "ENGINE_NOT_SERVED",
                    f"{sid}: {method} is not a served method of the engine",
                )
                continue
            if method in medulla.release.served_tested():
                served = Availability.WORKS_TODAY
            elif method in medulla.main.served_tested():
                served = Availability.NEXT_RELEASE
            else:
                report.fail(
                    cid,
                    "ENGINE_UNTESTED",
                    f"{sid}: {method} is served but no served test is bound to it; claim the step as planned with its spec row instead",
                )
                continue
            state = weakest([state, served])
            if state == Availability.WORKS_TODAY:
                note(
                    state,
                    f"The engine call {method} is served and tested in the released engine ({version_of(medulla)}).",
                )
            else:
                note(
                    state,
                    f"The engine call {method} is served and tested on the engine main branch but not in its newest release ({version_of(medulla)}).",
                )
            continue
        if not conn and step.get("agent"):
            # An agent-only step: arbora's own agent reads and reasons.
            if step["agent"] not in case.get("agents", []):
                report.fail(
                    cid,
                    "AGENT_UNKNOWN",
                    f"{sid}: agent {step['agent']} is not listed among the use case's agents",
                )
            if step["kind"] == "act":
                report.fail(
                    cid,
                    "AGENT_ACT",
                    f"{sid}: an agent alone cannot act; name the connector tool",
                )
            continue
        if not conn and step.get("assistant"):
            if step["kind"] != "reason" or step.get("agent"):
                report.fail(
                    cid,
                    "ASSISTANT_STEP",
                    f"{sid}: only a reasoning step with no agent can be left to the assistant",
                )
            continue
        if not conn:
            report.fail(
                cid,
                "STEP_NO_SOURCE",
                f"{sid} names no connector, engine or planned row",
            )
            continue
        repo = sources.repo(conn)
        if not repo.exists:
            report.fail(cid, "CONNECTOR_MISSING", f"{sid}: {conn} is not a repository")
            continue
        if repo.meta.get("archived") is not False:
            report.fail(
                cid,
                "CONNECTOR_NOT_ACTIVE",
                f"{sid}: {conn} archived={repo.meta.get('archived')}",
            )
            continue
        if not repo.meta.get("release_tag"):
            report.fail(cid, "CONNECTOR_UNRELEASED", f"{sid}: {conn} has no release")
        tool = step.get("tool")
        if not tool:
            report.fail(
                cid, "STEP_NO_TOOL", f"{sid}: a connector step must name its tool"
            )
        else:
            state = release_state(repo, "tool", tool)
            if state is None:
                report.fail(
                    cid,
                    "TOOL_UNKNOWN",
                    f"{sid}: {tool} is not a documented tool of {conn}",
                )
            else:
                note(
                    state,
                    tool_reason(
                        repo, state, f'"{step["label"]}" ({sources_name(conn)})'
                    ),
                )
                fault = tool_kind_fault(
                    step["kind"],
                    tool,
                    repo.main.tool_prefix(),
                    declared_effect(step, sources),
                )
                if fault:
                    report.fail(cid, "TOOL_KIND", f"{sid}: {fault}")
        stores = step.get("stores")
        if stores:
            tree = repo.release if repo.release.exists() else repo.main
            if tree.locate(stores["path"], stores["quote"]) is None:
                report.fail(
                    cid,
                    "STORES_QUOTE",
                    f"{sid}: {stores['path']} does not contain the quoted storing behaviour in the released tree",
                )
        cls = step.get("records")
        if cls and cls not in repo.main.classes():
            report.fail(
                cid, "RECORD_CLASS", f"{sid}: {cls} is not a class of {conn}'s ontology"
            )
        agent = step.get("agent")
        if agent:
            owner, _, stem = agent.partition("/prompts/")
            if owner != conn:
                report.fail(
                    cid, "AGENT_OWNER", f"{sid}: agent {agent} is not served by {conn}"
                )
            if agent not in case.get("agents", []):
                report.fail(
                    cid,
                    "AGENT_UNKNOWN",
                    f"{sid}: agent {agent} is not listed among the use case's agents",
                )
            known = stem in repo.prompts()
            if known and tool and tool not in repo.prompt_text(stem):
                report.fail(
                    cid,
                    "AGENT_LACKS_TOOL",
                    f"{sid}: the prompt of {agent} does not list {tool}; use an agent that does, or leave the agent off and let the assistant do the step",
                )
    for agent in case.get("agents", []):
        owner, _, stem = agent.partition("/prompts/")
        repo = sources.repo(owner)
        if not repo.exists:
            report.fail(cid, "AGENT_OWNER", f"{agent}: {owner} is not a repository")
            continue
        state = release_state(repo, "prompt", stem)
        if state is None:
            report.fail(cid, "AGENT_UNKNOWN", f"{agent} is not a served prompt")
        elif not repo.prompts()[stem]["is_agent"]:
            report.fail(
                cid, "AGENT_UNKNOWN", f"{agent} is a served prompt but not an agent"
            )
        elif state == Availability.WORKS_TODAY:
            note(
                state,
                f"The agent {stem} is served by the released {owner} {version_of(repo)}.",
            )
        else:
            note(
                state,
                f"The agent {stem} is on {owner} main but not in its newest release ({version_of(repo)}).",
            )
    check_standing(case, sources, report, note)
    for join in case.get("joins", []):
        check_join(case, join, steps, sources, medulla, note, report)
    rules_meta: dict[str, list[dict]] = {}
    asks: dict[str, bool] = {}
    for step in case["steps"]:
        rule = step.get("no_approval")
        if rule:
            repo = sources.repo(rule["repo"])
            if not (repo.exists and repo.locate(rule["path"], rule["quote"])):
                report.fail(
                    cid,
                    "APPROVAL_QUOTE",
                    f"{rule['repo']}: {step['id']}: the sentence that needs no approval is not there",
                )
    for approval in case.get("approvals", []):
        if not approval.get("rules"):
            report.fail(
                cid, "APPROVAL_RULE", f"{approval['step']}: an approval needs its rule"
            )
        step = steps.get(approval["step"])
        metas = []
        for rule in approval.get("rules", []):
            repo = sources.repo(rule["repo"])
            meta = repo.locate(rule["path"], rule["quote"]) if repo.exists else None
            if meta is None:
                report.fail(
                    cid,
                    "APPROVAL_QUOTE",
                    f"{rule['repo']}:{rule['path']} does not contain the quoted rule as one item",
                )
                continue
            if rule.get("polarity") and rule["polarity"] != meta["polarity"]:
                report.fail(
                    cid,
                    "APPROVAL_POLARITY",
                    f"{rule['path']}: the quote sits under a {meta['polarity']} heading, not {rule['polarity']}",
                )
            if rule["path"].endswith(".json"):
                # A rule that lists the tools it covers must list this step's tool.
                listed = set(
                    re.findall(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", meta["item"])
                )
                tool = (step or {}).get("tool")
                if listed and tool and tool not in listed:
                    report.fail(
                        cid,
                        "APPROVAL_TOOL",
                        f"{tool} is not among the tools the quoted rule covers",
                    )
            if (
                step
                and step.get("agent")
                and rule["repo"] == step.get("connector")
                and rule["path"].endswith(".json")
            ):
                _, _, stem = step["agent"].partition("/prompts/")
                if not rule["path"].endswith(f"prompts/{stem}.json"):
                    report.fail(
                        cid,
                        "APPROVAL_AGENT",
                        f"{approval['step']}: the rule is not in the step's agent prompt",
                    )
            metas.append({"rule": rule, **meta})
        # The step's own agent may list the tool as needing approval.
        if step and step.get("tool") and step.get("agent") and step.get("connector"):
            owner, _, stem = step["agent"].partition("/prompts/")
            repo = sources.repo(owner)
            prompt = repo.prompts().get(stem, {})
            pkg, tree = prompt.get("path", ""), repo.tree(prompt.get("which", "main"))
            listed = tree.approval_listed(pkg, step["tool"]) if pkg else None
            if listed:
                metas.append(
                    {
                        "rule": {"repo": owner, "path": pkg, "quote": step["tool"]},
                        "polarity": "approval",
                        "item": step["tool"],
                        "path": "/agent/guardrails/approval_required",
                        "line": listed["line"],
                    }
                )
        rules_meta[approval["step"]] = metas
        asked_by_rule = any(m["rule"]["repo"] != "arbora" for m in metas)
        effect = declared_effect(step, sources) if step else None
        if effect is None and step and (step.get("tool") or step.get("operation")):
            report.fail(
                cid,
                "EFFECT_UNDECLARED",
                f"{approval['step']}: {step.get('tool') or step['operation']['id']} declares no effect, so whether it asks cannot be computed",
            )
        elif effect is not None and not asks_for(effect) and asked_by_rule:
            report.fail(
                cid,
                "ASKS_EFFECT_DISAGREE",
                f"{approval['step']}: a guardrail asks a person but the declared effect is {effect}; correct the declaration first",
            )
        # A planned step has no declaration yet; only the rule it will follow speaks.
        asks[approval["step"]] = asks_for(effect) if effect else asked_by_rule
    used = {s.get("agent") for s in case["steps"] if s.get("agent")}
    for agent in case.get("agents", []):
        if agent not in used:
            report.fail(
                cid,
                "AGENT_UNUSED",
                f"{agent} does no step; remove it from the use case",
            )
    for field in ("summary", "situation", "flow_intro", "run_note"):
        promise = PROMISE.search(case.get(field, "") or "")
        if promise:
            report.fail(
                cid,
                "GENERAL_PROMISE",
                f"{field} makes a general promise ({promise.group(0)!r}); say what is enforced for each step",
            )
        # The situation is a story with real quantities; only the summary and the notes derive counts from the data.
        found = (
            None
            if field == "situation"
            else NUMBER_WORDS.search(case.get(field, "") or "")
        )
        if found:
            report.fail(
                cid,
                "NUMBER_IN_PROSE",
                f"{field} states a number ({found.group(0)!r}); the page derives counts from the data",
            )
    for statement in case.get("answer", {}).get("statements", []):
        for ref in statement["from"]:
            if ref not in steps:
                report.fail(
                    cid,
                    "ANSWER_EVIDENCE",
                    f"statement cites {ref}, which is not a step",
                )
        if not statement["from"]:
            report.fail(cid, "ANSWER_EVIDENCE", "a statement cites no step")
    for gap in report.gaps:
        if gap["use_case"] == cid:
            states.append((Availability.PLANNED, gap["message"]))
    computed = weakest([st for st, _ in states])
    # Availability is computed, never written: a record that stores one is refused.
    if "availability" in case:
        report.fail(
            cid,
            "AVAILABILITY_STORED",
            "a use case record holds no availability; it is computed from the trees",
        )
    match = PRIVATE.search(json.dumps(case, ensure_ascii=False))
    if match:
        report.fail(cid, "PUBLIC_PRIVATE", f"private wording: {match.group(0)!r}")
    return {
        "id": cid,
        "computed": computed,
        "reasons": states,
        "rules": rules_meta,
        "asks": asks,
    }


def sources_name(conn: str) -> str:
    return conn


class DataError(ValueError):
    """The data files disagree with each other."""


def load_doc(path: Path) -> dict:
    """One data file, or every ``*.json`` of a directory merged: ``who``,
    ``wants`` and ``systems`` are unioned (the same id with a different value
    is an error) and the use cases are concatenated in file-name order, so two
    people can add use cases in separate files without touching each other."""
    if not path.is_dir():
        return json.loads(path.read_text(encoding="utf-8"))
    merged: dict = {
        "schema": 2,
        "who": [],
        "wants": [],
        "core_use_cases": [],
        "systems": {},
        "use_cases": [],
    }
    for file in sorted(path.glob("*.json")):
        part = json.loads(file.read_text(encoding="utf-8"))
        for key in ("who", "wants", "core_use_cases"):
            have = {x["id"]: x for x in merged[key]}
            for item in part.get(key, []):
                if item["id"] in have and have[item["id"]] != item:
                    raise DataError(
                        f"{file.name}: {key} {item['id']!r} differs from an earlier file"
                    )
                if item["id"] not in have:
                    merged[key].append(item)
        for name, value in part.get("systems", {}).items():
            if name in merged["systems"] and merged["systems"][name] != value:
                raise DataError(
                    f"{file.name}: system {name!r} differs from an earlier file"
                )
            merged["systems"][name] = value
        merged["use_cases"].extend(part.get("use_cases", []))
    ids = [c["id"] for c in merged["use_cases"]]
    if len(ids) != len(set(ids)):
        raise DataError("two files define the same use case id")
    aliases = [a for c in merged["use_cases"] for a in c.get("aliases", [])]
    if len(aliases) != len(set(aliases)) or set(aliases) & set(ids):
        raise DataError("an alias is used twice or equals a use case id")
    return merged


def verify(data_path: Path, sources_root: Path) -> tuple[Report, list[dict]]:
    return verify_doc(load_doc(data_path), sources_root)


def verify_doc(
    doc: dict, sources_root: Path, allow_gaps: bool = False
) -> tuple[Report, list[dict]]:
    """Check a merged document. With ``allow_gaps`` a violation that only says a part is not
    in the public sources yet is recorded as a gap, and its case can be at most Planned."""
    sources = Sources(sources_root)
    team.assign(doc, sources)
    report = Report(allow_gaps)
    results = []
    seen: set[str] = set()
    core = {c["n"]: c for c in doc.get("core_use_cases", [])}
    if core:
        served: set[int] = set()
        for case in doc["use_cases"]:
            n = case.get("core_use_case")
            if case.get("owner") and n not in core:
                report.fail(
                    case["id"],
                    "CORE_USE_CASE",
                    f"an owner case must name which core use case it serves (one of {sorted(core)})",
                )
            if n is not None:
                served.add(n)
        for n in sorted(set(core) - served - {max(core)}):
            report.fail(
                "-",
                "CORE_UNCOVERED",
                f"core use case {n} ({core[n]['title']}) has no use case",
            )
    for case in doc["use_cases"]:
        if case["id"] in seen:
            report.fail(case["id"], "USE_CASE_DUPLICATE", "two use cases share an id")
        seen.add(case["id"])
        for field in ("who", "wants"):
            known = {x["id"] for x in doc[field]}
            for value in case[field]:
                if value not in known:
                    report.fail(
                        case["id"],
                        "THEME_UNKNOWN",
                        f"{field} {value!r} is not one of {sorted(known)}",
                    )
        results.append(check_case(case, sources, report))
    return report, results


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
    parser.add_argument("--data", default=DEFAULT_DATA, type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    for item in args.main_tree:
        name, _, path = item.partition("=")
        Sources.main_overrides[name] = Path(path)
    report, results = verify(args.data, args.sources)
    if args.report:
        args.report.write_text(
            json.dumps({"errors": report.errors, "results": results}, indent=1),
            encoding="utf-8",
        )
    for error in report.errors:
        print(
            f"{error['code']}  {error['use_case']}: {error['message']}", file=sys.stderr
        )
    counts: dict[str, int] = {}
    for result in results:
        word = str(result["computed"])
        counts[word] = counts.get(word, 0) + 1
    print(
        f"{len(results)} use cases, {len(report.errors)} violations, availability {counts}"
    )
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
