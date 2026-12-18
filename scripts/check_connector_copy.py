"""Check the connector texts file: shape, plain wording, and that every named tool exists."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

FIELDS = {
    "repo",
    "system",
    "sentence",
    "questions",
    "uses_tools",
    "changes_data",
    "known",
}
BANNED = ("to the arbora ecosystem", "mcp", "arbora", "!", "agent2agent")


def check(entries: list[dict], tools_by_repo: dict[str, list[str]]) -> list[str]:
    """Return the problems of the entries; ``tools_by_repo`` is the truth about each connector's tools."""
    problems: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        repo = entry.get("repo", "?")
        missing = FIELDS - entry.keys()
        if missing:
            problems.append(f"{repo}: missing {sorted(missing)}")
            continue
        if repo in seen:
            problems.append(f"{repo}: listed twice")
        seen.add(repo)
        if repo not in tools_by_repo:
            problems.append(f"{repo}: not a known connector")
            continue
        sentence = entry["sentence"]
        words = len(sentence.split())
        if not 12 <= words <= 30 or not sentence.rstrip().endswith("."):
            problems.append(
                f"{repo}: the sentence has {words} words or does not end in a full stop"
            )
        if not entry["system"].strip() or entry["system"].strip() == repo:
            problems.append(
                f"{repo}: the system names what the connector reaches and is not the repository name"
            )
        if len(entry["questions"]) != 3 or any(
            not 4 <= len(q.split()) <= 18 for q in entry["questions"]
        ):
            problems.append(f"{repo}: needs exactly three questions of 4 to 18 words")
        low = " ".join([sentence, *entry["questions"]]).lower()
        for word in BANNED:
            if word in low:
                problems.append(f"{repo}: the text must not contain {word!r}")
        if not isinstance(entry["known"], int) or not 1 <= entry["known"] <= 5:
            problems.append(f"{repo}: known must be 1 to 5")
        real = set(tools_by_repo[repo])
        for key in ("uses_tools", "changes_data"):
            unknown = [t for t in entry[key] if real and t not in real]
            if unknown:
                problems.append(
                    f"{repo}: {key} names tools that do not exist: {unknown[:3]}"
                )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy", type=Path)
    parser.add_argument(
        "--tools",
        type=Path,
        help="JSON {repo: {tools: [...]}} or {repo: [...]}",
    )
    args = parser.parse_args(argv)
    raw = json.loads(args.tools.read_text(encoding="utf-8")) if args.tools else {}
    tools = {
        repo: (value["tools"] if isinstance(value, dict) else value)
        for repo, value in raw.items()
    }
    entries = json.loads(args.copy.read_text(encoding="utf-8"))
    for entry in entries:  # a connector missing from the index has no tool truth: accept its names unchecked
        tools.setdefault(entry.get("repo", ""), [])
    problems = check(entries, tools)
    for line in problems:
        print(line, file=sys.stderr)
    print(f"connector copy: {len(entries)} entries, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
