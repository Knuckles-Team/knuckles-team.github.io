"""Read the real repositories (see fetch_sources.py) as a queryable index.

Spec: ORG-CATALOGUE-R009. Everything the verifier and the page builder know
about a connector comes from here: its tools, its served prompts (the agents),
the classes of its ontology pack, its newest release and whether it is
archived. Each question can be asked of the released tree ("release") or of the
default branch ("main"), which is how availability is computed.

Standard library only.
"""

import ast
import functools
import json
import re
from pathlib import Path
from typing import ClassVar

CLASS_HEAD = re.compile(
    r"^(:|[A-Za-z][\w-]*:)?([A-Za-z0-9_]+)\s+a\s+owl:Class\b", re.MULTILINE
)
SUBCLASS = re.compile(r"rdfs:subClassOf\s+([^;.]+?)\s*(?:;|\.\s*$|\.\s*\n)", re.DOTALL)
CURIE = re.compile(r"(?<![\w:])(:|[A-Za-z][\w-]*:)([A-Za-z0-9_]+)")
TOOL_ARG = re.compile(
    r"(?:ToolStep\(\s*|tool=\s*|read_tool=\s*|write_tool=\s*)\"([a-z][a-z0-9]*(?:_[a-z0-9]+)+)\""
)
METHOD = re.compile(r"^\s{4}def ([a-z][a-z0-9_]*)\(self", re.MULTILINE)
DECORATED = re.compile(
    r"@(?:mcp|server)\.tool\([^)]*\)\s*(?:async\s+)?def ([a-z][a-z0-9_]*)\("
)
SPEC_ROW = re.compile(r"`([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-R\d{3}(?:\.\d+)*)`")


def squash(text: str) -> str:
    """Whitespace-normalised text, the form quotes are compared in."""
    return re.sub(r"\s+", " ", text).strip()


def flatten_json(value) -> str:
    """Every string of a JSON document, one per line, as readers see it."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return "\n".join(flatten_json(v) for v in value.values())
    if isinstance(value, list):
        return "\n".join(flatten_json(v) for v in value)
    return ""


def json_items(value, path: str = ""):
    """Every string of a JSON document with the path of the list or key it
    sits under, so a quoted line keeps the meaning of its heading."""
    if isinstance(value, dict):
        for key, item in value.items():
            yield from json_items(item, f"{path}/{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from json_items(item, f"{path}[{index}]")
    elif isinstance(value, str):
        yield path, value


def polarity_of(path: str) -> str:
    """must_not for items under a never / must-not heading, must for an
    always / must heading, rule for any other written rule."""
    lowered = path.lower()
    if "approval_required" in lowered:
        return "approval"
    if re.search(r"never|must_not|mustnot|forbid|prohibit|refuse", lowered):
        return "must_not"
    if re.search(r"always|/must", lowered):
        return "must"
    return "rule"


class OperationsDumpMissing(RuntimeError):
    """A tree has no dump of the operations its arbora serves."""


def memo(method):
    """Cache a method's result on the instance it was called on, so the cache dies with it."""

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        cache = self.__dict__.setdefault("_memo", {})
        key = (method.__name__, *args, *sorted(kwargs.items()))
        if key not in cache:
            cache[key] = method(self, *args, **kwargs)
        return cache[key]

    return wrapper


class Tree:
    """One checked-out tree of a repository (main or release)."""

    def __init__(self, root: Path, operations_file: Path | None = None):
        self.root = root
        self.operations_file = operations_file

    def exists(self) -> bool:
        return self.root.is_dir()

    def text(self, rel: str) -> str:
        path = self.root / rel
        if not path.is_file():
            return ""
        raw = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix == ".json":
            try:
                return flatten_json(json.loads(raw))
            except ValueError:
                return raw
        return raw

    def locate(self, rel: str, quote: str) -> dict | None:
        """Where a quotation is written: the one item that contains it, the
        heading path it sits under, its polarity and its line in the file."""
        path = self.root / rel
        if not path.is_file():
            return None
        raw = path.read_text(encoding="utf-8", errors="replace")
        wanted = squash(quote)
        if path.suffix == ".json":
            try:
                doc = json.loads(raw)
            except ValueError:
                return None
            for where, text in json_items(doc):
                if wanted in squash(text):
                    needle = text[:40].replace('"', '\\"')
                    line = next(
                        (
                            i
                            for i, l in enumerate(raw.split("\n"), 1)
                            if needle and needle in l
                        ),
                        0,
                    )
                    return {
                        "item": text,
                        "path": where,
                        "polarity": polarity_of(where),
                        "line": line,
                    }
            return None
        for i, text in enumerate(raw.split("\n"), 1):
            if wanted in squash(text):
                return {"item": text.strip(), "path": "", "polarity": "rule", "line": i}
        flat = squash(raw)
        if wanted in flat:
            first = squash(quote).split(" ")[0]
            line = next((i for i, l in enumerate(raw.split("\n"), 1) if first in l), 0)
            return {"item": quote, "path": "", "polarity": "rule", "line": line}
        return None

    def approval_listed(self, rel: str, tool: str) -> dict | None:
        """The prompt's own approval_required entry for this exact tool."""
        path = self.root / rel
        if not path.is_file() or path.suffix != ".json":
            return None
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return None
        listed = ((doc.get("agent") or {}).get("guardrails") or {}).get(
            "approval_required"
        ) or []
        if tool not in listed:
            return None
        return {"item": tool, "line": self.line_of(rel, f'"{tool}"')}

    @memo
    def files(self) -> tuple[Path, ...]:
        found = []
        for suffix in ("*.py", "*.json", "*.md", "*.ttl", "*.rs", "*.toml"):
            found += [
                p
                for p in self.root.rglob(suffix)
                if ".git" not in p.parts and "node_modules" not in p.parts
            ]
        return tuple(sorted(found))

    @memo
    def find(
        self, token: str, prefer: tuple[str, ...] = (), tests: bool = False
    ) -> tuple[str, int] | None:
        """First place a token is written: preferred file names first, tests only on request."""

        def rank(path: Path) -> int:
            for i, hint in enumerate(prefer):
                if hint in str(path.relative_to(self.root)):
                    return i
            return len(prefer)

        for path in sorted(self.files(), key=rank):
            rel = path.relative_to(self.root)
            if ("tests" in rel.parts) != tests:
                continue
            try:
                whole = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            at = whole.find(token)
            if at >= 0:
                return str(rel), whole.count("\n", 0, at) + 1
        return None

    def line_of(self, rel: str, token: str) -> int:
        path = self.root / rel
        if not path.is_file():
            return 0
        for i, text in enumerate(
            path.read_text(encoding="utf-8", errors="replace").split("\n"), 1
        ):
            if token in text:
                return i
        return 0

    @memo
    def packages(self) -> tuple[str, ...]:
        """Top-level python packages that ship prompts or an ontology pack."""
        found = []
        if not self.exists():
            return ()
        for child in sorted(self.root.iterdir()):
            if (
                child.is_dir()
                and not child.name.startswith((".", "_"))
                and ((child / "prompts").is_dir() or (child / "ontology").is_dir())
            ):
                found.append(child.name)
        return tuple(found)

    @memo
    def prompts(self) -> dict[str, dict]:
        """Served prompts: stem -> {path, title, role, goal, directive, ...}."""
        found = {}
        for pkg in self.packages():
            for path in sorted((self.root / pkg / "prompts").glob("*.json")):
                try:
                    doc = json.loads(path.read_text(encoding="utf-8"))
                except ValueError:
                    continue
                identity = doc.get("identity", {}) or {}
                inst = doc.get("instructions", {}) or {}
                found[path.stem] = {
                    "path": f"{pkg}/prompts/{path.name}",
                    "title": doc.get("title") or identity.get("role") or path.stem,
                    "role": identity.get("role", ""),
                    "goal": identity.get("goal", ""),
                    "description": doc.get("description", ""),
                    "directive": inst.get("core_directive", ""),
                    "workflow": list(inst.get("workflow", []) or []),
                    "guardrails": list(inst.get("guardrails", []) or []),
                    "data_locations": list(inst.get("data_locations", []) or []),
                    "is_agent": "agent" in doc or path.stem.startswith("builtin-"),
                    "approval_required": list(
                        (
                            ((doc.get("agent") or {}).get("guardrails") or {}).get(
                                "approval_required"
                            )
                        )
                        or []
                    ),
                    "rules": [
                        {"polarity": polarity_of(where), "text": text}
                        for where, text in json_items(doc)
                        if polarity_of(where) in ("must_not", "must")
                        or where.startswith("/instructions/guardrails")
                    ],
                    "text": flatten_json(doc),
                }
        return found

    @memo
    def declared_tools(self) -> frozenset[str]:
        """The tools the connector itself registers: decorated server functions and the contract tables, nothing derived.

        ``tools`` adds names written in prompts and names derived from API client methods, which is right for checking
        that a named tool is real and wrong for counting what a connector serves."""
        names: set[str] = set()
        for pkg in self.packages():
            base = self.root / pkg
            declared = [base / "connector_contracts.py", base / "connector_sources.py"]
            declared += sorted((base / "contracts").glob("*.py"))
            for path in declared:
                if path.is_file():
                    names.update(TOOL_ARG.findall(path.read_text(encoding="utf-8")))
            for path in base.rglob("*.py"):
                names.update(
                    DECORATED.findall(
                        path.read_text(encoding="utf-8", errors="replace")
                    )
                )
        for path in sorted((self.root / "content" / "snapshots").glob("*.tools.json")):
            try:
                snap = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            names.update(
                f"{snap.get('app', path.name)}_{t['name']}"
                for t in snap.get("tools", [])
            )
        return frozenset(names)

    @memo
    def tools(self) -> frozenset[str]:
        """Tool names the connector declares (SDK-checked contracts, sources)
        plus operations derived from its API client methods."""
        names: set[str] = set()
        methods: set[str] = set()
        for pkg in self.packages():
            base = self.root / pkg
            for name in ("connector_contracts.py", "connector_sources.py"):
                path = base / name
                if path.is_file():
                    names.update(TOOL_ARG.findall(path.read_text(encoding="utf-8")))
            for path in base.glob("*.py"):
                names.update(
                    DECORATED.findall(
                        path.read_text(encoding="utf-8", errors="replace")
                    )
                )
            for path in base.glob("api*.py"):
                methods.update(METHOD.findall(path.read_text(encoding="utf-8")))
            api_dir = base / "api"
            if api_dir.is_dir():
                for path in api_dir.glob("*.py"):
                    methods.update(METHOD.findall(path.read_text(encoding="utf-8")))
        # Served names the connector's own prompts and skills write in code
        # font: kept when their first word is shared by five or more of them
        # (a tool family), so a single stray word is never taken for a tool.
        backticked = re.compile(r"`([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`")
        coded: set[str] = set()
        for pkg in self.packages():
            base = self.root / pkg
            for path in sorted(base.glob("prompts/*.json")) + sorted(
                base.glob("skills/*/SKILL.md")
            ):
                coded.update(
                    backticked.findall(
                        path.read_text(encoding="utf-8", errors="replace")
                    )
                )
        heads: dict[str, int] = {}
        for name in coded:
            heads[name.split("_")[0]] = heads.get(name.split("_")[0], 0) + 1
        names.update(n for n in coded if heads[n.split("_")[0]] >= 5)
        methods = {m for m in methods if not m.startswith("_")}
        prefixes: dict[str, int] = {}
        for name in names:
            for method in methods:
                if name.endswith("_" + method):
                    prefix = name[: -len(method) - 1]
                    prefixes[prefix] = prefixes.get(prefix, 0) + 1
        if prefixes:
            prefix = max(prefixes, key=prefixes.get)
            names.update(f"{prefix}_{m}" for m in methods)
        return frozenset(names)

    @memo
    def builtin_triggers(self) -> dict[str, frozenset[str]]:
        """What starts each built-in agent, as the agent catalogue of this tree declares it."""
        found: dict[str, frozenset[str]] = {}
        for path in sorted(self.root.glob("*/builtin_agents/catalog.json")):
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            for agent in doc.get("agents", []):
                found[agent.get("prompt", "")] = frozenset(agent.get("triggers", []))
        return found

    @memo
    def tool_effects(self) -> dict[str, str]:
        """The effect class the connector itself declares for a tool, and only that.

        Sources: the connector contracts' EFFECTS table (read, write or destructive), the MCP tool annotations in the server code (destructive, read only, or
        neither) and the approval lists and guardrail lines of the connector's prompts
        (approval_required). A tool with neither is absent: its effect is undeclared."""
        found: dict[str, str] = {}
        table_class = {
            "read": "read",
            "write": "write_safe",
            "destructive": "destructive",
        }
        for pkg in self.packages():
            base = self.root / pkg
            contracts = base / "connector_contracts.py"
            if contracts.is_file():
                try:
                    module = ast.parse(contracts.read_text(encoding="utf-8"))
                except SyntaxError:
                    module = ast.Module(body=[], type_ignores=[])
                for node in module.body:
                    if (
                        isinstance(node, ast.Assign | ast.AnnAssign)
                        and any(
                            isinstance(t, ast.Name) and t.id == "EFFECTS"
                            for t in (
                                node.targets
                                if isinstance(node, ast.Assign)
                                else [node.target]
                            )
                        )
                        and isinstance(node.value, ast.Dict)
                    ):
                        for k, v in zip(
                            node.value.keys, node.value.values, strict=True
                        ):
                            if (
                                isinstance(k, ast.Constant)
                                and isinstance(v, ast.Constant)
                                and v.value in table_class
                            ):
                                found[k.value] = table_class[v.value]
            for path in base.glob("*.py"):
                try:
                    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if not (
                        isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr == "tool"
                    ):
                        continue
                    kw = {k.arg: k.value for k in node.keywords if k.arg}
                    name, notes = kw.get("name"), kw.get("annotations")
                    if not (
                        isinstance(name, ast.Constant)
                        and isinstance(name.value, str)
                        and isinstance(notes, ast.Dict)
                    ):
                        continue
                    hints = {
                        k.value: v.value
                        for k, v in zip(notes.keys, notes.values, strict=True)
                        if isinstance(k, ast.Constant) and isinstance(v, ast.Constant)
                    }
                    if name.value in found:
                        continue
                    if hints.get("destructiveHint") is True:
                        found[name.value] = "destructive"
                    elif hints.get("readOnlyHint") is True:
                        found[name.value] = "read"
                    elif "destructiveHint" in hints or "readOnlyHint" in hints:
                        found[name.value] = "write_safe"
        for tool in self.prompt_approvals():
            found.setdefault(tool, "approval_required")
        return found

    @memo
    def prompt_approvals(self) -> frozenset[str]:
        """Tools the connector's own prompts say need a person's agreement first."""
        asking = re.compile(r"agreement|approval|confirm", re.IGNORECASE)
        ident = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
        listed: set[str] = set()
        for prompt in self.prompts().values():
            lines = list(prompt["approval_required"]) + [
                g for g in prompt["guardrails"] if asking.search(g)
            ]
            for line in lines:
                listed.update(ident.findall(line))
        return frozenset(listed)

    @memo
    def agent_tools(self) -> frozenset[str]:
        """The tools the connector's own agents list (``agent.tools`` of a prompt)."""
        names: set[str] = set()
        for pkg in self.packages():
            for path in sorted((self.root / pkg).glob("prompts/*.json")):
                try:
                    doc = json.loads(path.read_text(encoding="utf-8"))
                except ValueError:
                    continue
                agent = doc.get("agent") if isinstance(doc, dict) else None
                listed = agent.get("tools") if isinstance(agent, dict) else None
                names.update(t for t in listed or [] if isinstance(t, str))
        return frozenset(names)

    @memo
    def documented_tools(self) -> frozenset[str]:
        """Tools the connector itself documents: named in its contracts, its
        data sources, its skills or its prompts. A use case may only name a
        tool the connector documents, so a derived name is never enough."""
        words: set[str] = set()
        ident = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
        for pkg in self.packages():
            base = self.root / pkg
            files = [base / "connector_contracts.py", base / "connector_sources.py"]
            files += sorted(base.glob("skills/*/SKILL.md")) + sorted(
                base.glob("prompts/*.json")
            )
            for path in files:
                if path.is_file():
                    words.update(
                        ident.findall(
                            path.read_text(encoding="utf-8", errors="replace")
                        )
                    )
        return (frozenset(words) & self.tools()) | self.agent_tools()

    def tool_prefix(self) -> str:
        names = sorted(self.tools())
        if not names:
            return ""
        counts: dict[str, int] = {}
        for name in names:
            head = name.split("_")[0]
            counts[head] = counts.get(head, 0) + 1
        return max(counts, key=counts.get)

    @memo
    def classes(self) -> dict[str, tuple[str, ...]]:
        """Pack classes: local name -> parent curies, from ontology/*.ttl."""
        return parse_classes(
            [
                path
                for pkg in self.packages()
                for path in sorted((self.root / pkg / "ontology").glob("*.ttl"))
                if "shapes" not in path.name
            ]
        )

    @memo
    def crates(self) -> frozenset[str]:
        crates = self.root / "crates"
        if not crates.is_dir():
            return frozenset()
        return frozenset(p.name for p in crates.iterdir() if p.is_dir())

    @memo
    def awaited_operations(self) -> frozenset[str]:
        """The operations a tree of arbora declares and does not offer yet."""
        if self.operations_file is None or not self.operations_file.is_file():
            return frozenset()
        dumped = json.loads(self.operations_file.read_text(encoding="utf-8"))
        return frozenset(k for k, v in dumped.items() if v.get("awaited"))

    @memo
    def operations(self) -> dict:
        """The operations a tree of arbora serves, from its own registry (dump_operations.py):
        id -> {effect, scopes, handler}. There is no second, scanned source."""
        if self.operations_file is not None and self.operations_file.is_file():
            dumped = json.loads(self.operations_file.read_text(encoding="utf-8"))
            return {
                k: {
                    "effect": v["effect"],
                    "scopes": set(v["scopes"]),
                    "handler": v.get("handler", ""),
                }
                for k, v in dumped.items()
                if not v.get("awaited")
            }
        raise OperationsDumpMissing(
            f"no operations dump for {self.root}: run dump_operations.py with an environment "
            "that has this tree's arbora installed"
        )

    @memo
    def operation_tested(self) -> frozenset[str]:
        """Operation ids named in a test of the tree."""
        ops = self.operations()
        named: set[str] = set()
        tests = self.root / "tests"
        if tests.is_dir():
            # one text for the whole test tree: naming an operation in any file counts
            text = "\0".join(
                path.read_text(encoding="utf-8", errors="replace")
                for path in sorted(tests.rglob("*.py"))
            )
            for op_id, spec in ops.items():
                handler = str(spec.get("handler", "")).rpartition(".")[2]
                # a test names the operation by id, or calls the handler that serves it; the
                # refusal handler of an operation waiting on an engine scope serves nothing
                served = (
                    bool(handler)
                    and not handler.startswith("refuse_")
                    and handler in text
                )
                if f'"{op_id}"' in text or f"'{op_id}'" in text or served:
                    named.add(op_id)
        return frozenset(named)

    @memo
    def served_methods(self) -> frozenset[str]:
        """Methods a user can call: the variants of the engine's served method catalogue."""
        found: set[str] = set()
        for path in sorted(
            (
                self.root
                / "crates"
                / "medulla-protocol-types"
                / "src"
                / "protocol"
                / "method"
            ).glob("*.rs")
        ):
            for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
                match = re.match(
                    r"\s{4}([A-Z][A-Za-z0-9]+)\s*[{(,]?\s*(?:\{|,|\()?\s*$", line
                )
                if match:
                    found.add(match.group(1))
        return frozenset(found)

    @memo
    def served_tested(self) -> frozenset[str]:
        """Served methods named in a test under a served-tests path (a test bound to the call)."""
        names: set[str] = set()
        crates = self.root / "crates"
        if not crates.is_dir():
            return frozenset()
        for path in crates.rglob("*.rs"):
            rel = str(path.relative_to(crates))
            if "served" in rel and ("test" in rel):
                names.update(
                    re.findall(
                        r"\b[A-Z][A-Za-z0-9]+\b",
                        path.read_text(encoding="utf-8", errors="replace"),
                    )
                )
        return frozenset(names) & self.served_methods()

    @memo
    def core_classes(self) -> dict[str, tuple[str, ...]]:
        onto = self.root / "crates" / "medulla-core" / "ontology"
        if not onto.is_dir():
            return {}
        return parse_classes(
            [p for p in sorted(onto.glob("*.ttl")) if "shapes" not in p.name]
        )

    @memo
    def spec_rows(self) -> frozenset[str]:
        rows: set[str] = set()
        for path in self.root.glob("specs/**/requirements.md"):
            rows.update(
                SPEC_ROW.findall(path.read_text(encoding="utf-8", errors="replace"))
            )
        return frozenset(rows)


def parse_classes(paths: list[Path]) -> dict[str, tuple[str, ...]]:
    """owl:Class declarations of Turtle files: name -> parent curies."""
    found: dict[str, tuple[str, ...]] = {}
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="replace")
        heads = list(CLASS_HEAD.finditer(text))
        for index, head in enumerate(heads):
            end = heads[index + 1].start() if index + 1 < len(heads) else len(text)
            block = text[head.start() : end]
            parents = []
            for match in SUBCLASS.finditer(block + "\n"):
                parents.extend(f"{p}{n}" for p, n in CURIE.findall(match.group(1)))
            found[head.group(2)] = tuple(parents)
    return found


class Repo:
    """A fetched repository: its meta plus its main and release trees."""

    def __init__(self, root: Path):
        self.root = root
        meta = root / "meta.json"
        self.meta = (
            json.loads(meta.read_text(encoding="utf-8")) if meta.is_file() else {}
        )
        self.name = root.name
        self.main = Tree(root / "main", root / "operations-main.json")
        override = Sources.main_overrides.get(root.name)
        self.next = (
            Tree(override) if override else self.main
        )  # the tree of the next release, where given
        self.release = Tree(root / "release", root / "operations-release.json")

    @memo
    def prompts(self) -> dict[str, dict]:
        """The prompts on main and the released ones that main has no file for.

        A connector derives most prompts when its package is built, so the file of a
        released prompt can be gone from main. ``which`` names the tree with the file.
        """
        trees = {"release": self.release, "main": self.main}
        return {
            stem: {**prompt, "which": which}
            for which, tree in trees.items()
            if tree.exists()
            for stem, prompt in tree.prompts().items()
        }

    def prompt_text(self, stem: str) -> str:
        prompt = self.prompts()[stem]
        path = self.tree(prompt["which"]).root / prompt["path"]
        return path.read_text(encoding="utf-8", errors="replace")

    def locate(self, rel: str, quote: str) -> dict | None:
        """Where main states a rule. A prompt that is derived at the build has no file on
        main; its rule is read in the release, where the built file is."""
        derived = "prompts" in Path(rel).parts and not (self.main.root / rel).is_file()
        which = "release" if derived else "main"
        found = self.tree(which).locate(rel, quote)
        return found and {**found, "which": which}

    def history(self) -> list[tuple[tuple[int, ...], str, "Tree"]]:
        """The older released versions fetched for the release table, oldest first."""
        found = []
        base = self.root / "history"
        for path in base.iterdir() if base.is_dir() else ():
            if re.fullmatch(r"\d+\.\d+\.\d+", path.name):
                found.append(
                    (tuple(int(p) for p in path.name.split(".")), path.name, Tree(path))
                )
        found.sort(key=lambda row: row[0])
        return found

    @property
    def exists(self) -> bool:
        return bool(self.meta) and self.main.exists()

    @property
    def active(self) -> bool:
        return self.exists and self.meta.get("archived") is False

    def tree(self, which: str) -> Tree:
        return self.release if which == "release" else self.main


class Sources:
    # A repository whose "main" is read from another checkout (the tree of the next release).
    main_overrides: ClassVar[dict[str, Path]] = {}

    def __init__(self, root: Path):
        self.root = root
        self._repos: dict[tuple[str, Path | None], Repo] = {}

    def repo(self, name: str) -> Repo:
        """The repository, read once: what its trees say does not change during a build."""
        key = (name, self.main_overrides.get(name))
        if key not in self._repos:
            self._repos[key] = Repo(self.root / name)
        return self._repos[key]
