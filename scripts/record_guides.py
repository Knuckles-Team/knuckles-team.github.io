#!/usr/bin/env python3
"""Record the Use and Build guides against a real release, in a clean directory (SITE-FRONT-R015).

The guides show a step only when a recording of it exists in ``site/data/recordings``. This script
makes the recordings, and it is run once by the person who owns the release, after the release is on
the package index. It installs the release into a new directory, plays the sentences of
``guide_plans.py`` through a real assistant, checks what each turn must have done, and writes the
recording only when every check holds. A failed check writes nothing and names the turn.

    record_guides.py use   --version <arbora version> --model <provider/model> --out site/data/recordings
    record_guides.py build --version <scion-sdk version>                      --out site/data/recordings

Needs ``uv`` and, for ``use``, ``opencode`` with a model that supports tool calls. Nothing it records
is edited afterwards: outputs are cut to a length and every path of the clean directory is replaced.
Standard library only.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guide_plans as plans

CUT = 1600
VERBS = ("find", "ask", "why", "write", "act", "manage")
SECRET = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}|ghp_[A-Za-z0-9]{20,}|Bearer\s+\S{12,})"
)


class RecordingFailed(SystemExit):
    """A check did not hold; nothing is written."""

    def __init__(self, what: str) -> None:
        super().__init__(f"RECORDING_FAILED: {what}")


def clean(text: str, root: Path, home: Path) -> str:
    """Replace the clean directory's paths and refuse text that holds a credential."""
    text = text.replace(str(root), "<project>").replace(str(home), "<home>")
    if SECRET.search(text):
        raise RecordingFailed("an output holds something that looks like a credential")
    return text


def cut(text: str, limit: int = CUT) -> str:
    return text if len(text) <= limit else text[:limit].rstrip() + "\n..."


SAMPLE_ENV = "RECORD_GUIDES_LOCAL_WHEEL"
VENV_ENV = "RECORD_GUIDES_LOCAL_VENV"


def run(
    cmd: list[str],
    cwd: Path,
    env: dict,
    *,
    timeout: int = 1800,
    stdin: str | None = None,
) -> tuple[int, str, float]:
    started = time.monotonic()
    # output goes to a file, not a pipe: a command that leaves a service running (arbora-sandbox up)
    # would otherwise keep the pipe open and never seem to finish
    with tempfile.TemporaryFile("w+", encoding="utf-8") as sink:
        done = subprocess.run(
            cmd,
            cwd=cwd,
            env=env,
            stdout=sink,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            input=stdin,
            check=False,
        )
        sink.seek(0)
        text = sink.read()
    return done.returncode, text.strip(), round(time.monotonic() - started, 1)


def verb_of(tool: str) -> str:
    """``arbora_find`` and ``find`` are both the verb ``find``."""
    last = re.split(r"[_.\-]", tool.lower())[-1]
    return last if last in VERBS else ""


def parse_events(stream: str) -> dict:
    """What an assistant turn said and did, from the JSON lines ``opencode run --format json`` prints."""
    session, texts, calls = "", [], []
    for line in stream.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        session = session or event.get("sessionID", "")
        part = event.get("part") or {}
        if event.get("type") == "text" and part.get("text"):
            texts.append(part["text"].strip())
        elif event.get("type") in ("tool_use", "tool") or part.get("type") == "tool":
            state = part.get("state") or {}
            if state.get("status") not in (None, "completed", "error"):
                continue
            output = state.get("output")
            calls.append(
                {
                    "tool": part.get("tool", ""),
                    "input": state.get("input") or {},
                    "output": output if isinstance(output, str) else json.dumps(output),
                }
            )
    return {"session": session, "saw": "\n\n".join(texts), "calls": calls}


def check_turn(turn: dict, got: dict) -> None:
    """Hold a recorded turn to what the plan says it must have done."""
    want = turn["expect"]
    verbs = {verb_of(c["tool"]) for c in got["calls"]}
    if want.get("tools_any") and not verbs & set(want["tools_any"]):
        raise RecordingFailed(
            f"turn {turn['id']}: the assistant used {sorted(verbs) or 'no Arbora tool'}"
        )
    if len(got["saw"]) < want.get("text_min_chars", 1):
        raise RecordingFailed(f"turn {turn['id']}: the assistant answered too little")
    changing = [c for c in got["calls"] if verb_of(c["tool"]) in ("write", "act")]
    if want.get("preview") and not any("plan_ref" in c["output"] for c in changing):
        raise RecordingFailed(
            f"turn {turn['id']}: no preview with a plan reference came back"
        )
    if want.get("executed") and not any(
        "execute" in json.dumps(c["input"]) and '"ok": false' not in c["output"].lower()
        for c in changing
    ):
        raise RecordingFailed(
            f"turn {turn['id']}: nothing was executed after the approval"
        )


def record_use(args: argparse.Namespace, work: Path) -> dict:
    home = work / "home"
    home.mkdir()
    # a private runtime directory directly under the user's own: a shared parent is refused
    runtime = Path(
        tempfile.mkdtemp(
            prefix="record-guide-",
            dir=os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}",
        )
    )
    env = {
        **os.environ,
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        # the sandbox keeps its state in the runtime directory: a recording gets its own
        "XDG_RUNTIME_DIR": str(runtime),
    }
    venv = work / "venv"
    spec = f"arbora[overstory]=={args.version}" if args.version else "arbora[overstory]"
    steps = [
        ["uv", "venv", "-q", str(venv)],
        ["uv", "pip", "install", "-q", "--python", str(venv / "bin/python"), spec],
    ]
    if os.environ.get(VENV_ENV):
        # a sample run: an environment that already holds the unreleased packages, for proving the script
        venv = Path(os.environ[VENV_ENV])
        steps = []
    for cmd in steps:
        code, out, _ = run(cmd, work, env)
        if code:
            raise RecordingFailed(f"{' '.join(cmd[:3])}: {cut(out, 400)}")
    env["PATH"] = f"{venv / 'bin'}:{env['PATH']}"
    code, version, _ = run(
        [
            str(venv / "bin/python"),
            "-c",
            "import importlib.metadata as m; print(m.version('arbora'))",
        ],
        work,
        env,
    )
    if code:
        raise RecordingFailed("arbora is not installed")
    rec: dict = {
        "release": {"arbora": version},
        "recorded": datetime.datetime.now(datetime.UTC).date().isoformat(),
        "turns": [],
    }
    code, npm_out, _ = run(plans.CITY_COMMAND.split(), work, env, timeout=300)
    if code:
        raise RecordingFailed(f"{plans.CITY_COMMAND}: {cut(npm_out, 400)}")
    code, up, seconds = run(["arbora-sandbox", "up"], work, env, timeout=900)
    try:
        if code:
            if os.environ.get(VENV_ENV):
                Path(os.environ["TMPDIR"], "last-failure.txt").write_text(up)
            raise RecordingFailed(f"arbora-sandbox up (exit {code}): {up[-700:]}")
        rec["install"] = {
            "output": cut(clean(up, work, home), 1200),
            "seconds": seconds,
        }
        code, out, _ = run(
            ["arbora", "plugin", "install", "--harness", "opencode"], work, env
        )
        if code:
            raise RecordingFailed(f"plugin install: {cut(out, 600)}")
        rec["connect"] = {"output": cut(clean(out, work, home), 800)}
        sessions: dict[str, str] = {}
        for turn in plans.USE_TURNS:
            cmd = ["opencode", "run", "--format", "json", "--auto", "-m", args.model]
            if sessions.get(turn["session"]):
                cmd += ["--session", sessions[turn["session"]]]
            cmd.append(turn["said"])
            code, stream, _ = run(cmd, work, env, timeout=900)
            got = parse_events(stream)
            if code and not got["calls"] and not got["saw"]:
                raise RecordingFailed(
                    f"turn {turn['id']}: opencode failed: {cut(stream, 400)}"
                )
            sessions.setdefault(turn["session"], got["session"])
            check_turn(turn, got)
            rec["turns"].append(
                {
                    "id": turn["id"],
                    "said": turn["said"],
                    "saw": clean(got["saw"], work, home),
                    "calls": [
                        {
                            "tool": c["tool"],
                            "input": json.loads(
                                clean(json.dumps(c["input"]), work, home)
                            ),
                            "output": cut(clean(c["output"], work, home)),
                        }
                        for c in got["calls"]
                    ],
                }
            )
    finally:
        run(["arbora-sandbox", "down"], work, env, timeout=300)
        shutil.rmtree(runtime, ignore_errors=True)
    return rec


_LIST_TOOLS = """
import asyncio, json, sys
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

async def main(entry, call):
    async with Client(StdioTransport(command="uv", args=["run", entry, "--transport", "stdio"])) as client:
        tools = sorted(t.name for t in await client.list_tools())
        result = {"tools": tools}
        if call:
            name, arguments = call.split(" ", 1)
            reply = await client.call_tool(name, json.loads(arguments), raise_on_error=False)
            result["call"] = reply.content[0].text if reply.content else ""
        print(json.dumps(result))

asyncio.run(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""))
"""


def _builder(version: str) -> list[str]:
    if os.environ.get(SAMPLE_ENV):
        # a sample run: the package comes from a local build, for proving the script before a release
        spec = f"scion-sdk[builder] @ {os.environ[SAMPLE_ENV]}"
        return ["uvx", "--from", spec, "scion-connector"]
    spec = f"scion-sdk[builder]=={version}" if version else "scion-sdk[builder]"
    return ["uvx", "--from", spec, "scion-connector"]


def _route(
    work: Path,
    env: dict,
    builder: list[str],
    name: str,
    make: list[list[str]],
    call: str = "",
) -> dict:
    started = time.monotonic()
    steps, outputs = [], {}
    for cmd in make:
        code, out, _ = run(cmd, work, env)
        if code:
            raise RecordingFailed(f"{' '.join(cmd[:4])}: {cut(out, 500)}")
        steps.append(out)
    project = work / f"{name}-connector"
    if not project.is_dir():
        raise RecordingFailed(f"the builder wrote no {project.name} directory")
    code, tests, _ = run(
        [
            "uv",
            "run",
            "--all-extras",
            *(["--with", os.environ[SAMPLE_ENV]] if os.environ.get(SAMPLE_ENV) else []),
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
        ],
        project,
        env,
    )
    last = next(
        (ln for ln in reversed(tests.splitlines()) if "passed" in ln or "failed" in ln),
        "",
    )
    if code or "failed" in last or "passed" not in last:
        if os.environ.get(SAMPLE_ENV):
            Path(os.environ["TMPDIR"], "last-failure.txt").write_text(tests)
        raise RecordingFailed(f"the generated tests did not pass: {tests[-1200:]}")
    script = work / f"{name}-tools.py"
    script.write_text(_LIST_TOOLS, encoding="utf-8")
    code, listed, _ = run(
        [
            "uv",
            "run",
            "--all-extras",
            *(["--with", os.environ[SAMPLE_ENV]] if os.environ.get(SAMPLE_ENV) else []),
            "python",
            str(script),
            f"{name}-connector",
            *([call] if call else []),
        ],
        project,
        env,
    )
    if code:
        raise RecordingFailed(f"the server did not list its tools: {cut(listed, 400)}")
    json_lines = [ln for ln in listed.splitlines() if ln.startswith("{")]
    if not json_lines:
        raise RecordingFailed(f"the server listed no tools: {cut(listed, 400)}")
    outputs = json.loads(json_lines[-1])
    outputs.update(
        {"new": clean("\n".join(steps), work, work), "tests": last.strip("= ")}
    )
    outputs["seconds"] = round(time.monotonic() - started)
    return outputs


def record_build(args: argparse.Namespace, work: Path) -> dict:
    env = {**os.environ, "HOME": str(work / "home")}
    (work / "home").mkdir()
    builder = _builder(args.version)
    code, version, _ = run(
        [
            "uvx",
            "--from",
            builder[2],
            "python",
            "-c",
            "import importlib.metadata as m; print(m.version('scion-sdk'))",
        ],
        work,
        env,
    )
    if code:
        raise RecordingFailed(f"the builder did not install: {cut(version, 400)}")
    rec: dict = {
        "release": {"scion-sdk": version.splitlines()[-1]},
        "recorded": datetime.datetime.now(datetime.UTC).date().isoformat(),
        "routes": {},
    }
    pet = work / "pet"
    pet.mkdir()
    rec["routes"]["openapi"] = _route(
        pet,
        env,
        builder,
        "petstore",
        [
            [
                *builder,
                "brief",
                "--openapi",
                plans.BUILD_PETSTORE_SCHEMA,
                "-o",
                "brief.yml",
            ],
            [*builder, "new", "brief.yml"],
        ],
    )
    sums = work / "sums"
    sums.mkdir()
    (sums / "brief.yml").write_text(plans.BUILD_CHECKSUM_BRIEF, encoding="utf-8")
    sample = sums / "sample.txt"
    sample.write_text("hello connector\n", encoding="utf-8")
    expected = subprocess.run(
        ["sha256sum", sample.name], cwd=sums, capture_output=True, text=True, check=True
    ).stdout.split()[0]
    route = _route(
        sums,
        env,
        builder,
        "file-checksum",
        [[*builder, "new", "brief.yml"]],
        call="file_checksum_hash_file " + json.dumps({"path": str(sample)}),
    )
    if expected not in route.get("call", ""):
        raise RecordingFailed("the tool's digest differs from the one sha256sum prints")
    route["call"] = clean(route["call"], sums, sums)
    route["digest_matches"] = True
    rec["routes"]["brief"] = route
    return rec


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("guide", choices=("use", "build"))
    parser.add_argument(
        "--version",
        default="",
        help="the release to install (default: the newest on the index)",
    )
    parser.add_argument(
        "--model", default="", help="opencode model, provider/model (use only)"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--check",
        action="store_true",
        help="print the plan and the tools it needs, run nothing",
    )
    args = parser.parse_args(argv)
    if args.check:
        needs = ["uv"] + (["opencode"] if args.guide == "use" else [])
        print(
            json.dumps(
                {
                    "guide": args.guide,
                    "turns": [t["said"] for t in plans.USE_TURNS]
                    if args.guide == "use"
                    else [],
                    "missing": [n for n in needs if not shutil.which(n)],
                }
            )
        )
        return 0
    if args.guide == "use" and not args.model:
        parser.error("use needs --model")
    with tempfile.TemporaryDirectory(prefix="record-guide-") as tmp:
        rec = (record_use if args.guide == "use" else record_build)(args, Path(tmp))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / f"{args.guide}.json").write_text(
        json.dumps(rec, indent=2) + "\n", encoding="utf-8"
    )
    print(f"recorded {args.guide}: {json.dumps(rec['release'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
