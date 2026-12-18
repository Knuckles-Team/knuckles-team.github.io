"""Check the connector texts file: shape and plain wording. Tool lists are not kept here."""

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
    "known",
}
BANNED = ("to the arbora ecosystem", "mcp", "arbora", "!", "agent2agent")


def check(entries: list[dict]) -> list[str]:
    """Return the problems of the entries."""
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
        extra = sorted(set(entry) - FIELDS)
        if extra:
            problems.append(
                f"{repo}: carries {extra}; tool lists come from the connector's own source, not from this file"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy", type=Path)
    args = parser.parse_args(argv)
    entries = json.loads(args.copy.read_text(encoding="utf-8"))
    problems = check(entries)
    for line in problems:
        print(line, file=sys.stderr)
    print(f"connector copy: {len(entries)} entries, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
