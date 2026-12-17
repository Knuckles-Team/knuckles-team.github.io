"""Fetch the real repositories the use cases are checked against.

Spec: ORG-CATALOGUE-R009 (every named thing is real) and R016 (availability
is computed from released versus main sources).

For every repository named on the command line (or in the use-case data when
none is given) this writes, under the output root:

    <root>/<repo>/main/      the default branch, shallow
    <root>/<repo>/release/   the newest released version tag, when one exists
    <root>/<repo>/meta.json  archived flag, default branch, commit, release tag

medulla and arbora are fetched in full on main plus their release tag because
the verifier reads crate names, the core ontology and the built-in prompts.
The script needs git and, for the archived flag, the GitHub CLI or a
GITHUB_TOKEN; without either the archived flag is recorded as unknown and the
verifier refuses to treat the repository as active.

Standard library only.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ORG = "Knuckles-Team"
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
CORE = ("medulla", "arbora", "scion-sdk")
TAG = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")


def run(cmd: list[str], cwd: Path | None = None) -> str:
    done = subprocess.run(
        cmd, cwd=cwd, check=True, capture_output=True, text=True, timeout=900
    )
    return done.stdout


def newest_release_tag(repo: str) -> str:
    """The highest plain x.y.z tag (pre-release and dev tags are not releases)."""
    out = run(
        ["git", "ls-remote", "--tags", "--refs", f"https://github.com/{ORG}/{repo}.git"]
    )
    best = None
    for line in out.splitlines():
        name = line.split("refs/tags/")[-1]
        match = TAG.match(name)
        if match:
            key = tuple(int(part) for part in match.groups())
            if best is None or key > best[0]:
                best = (key, name)
    return best[1] if best else ""


def archived_flag(repo: str) -> bool | None:
    """True or False from the GitHub API; None when it cannot be asked."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    try:
        if token:
            request = urllib.request.Request(
                f"https://api.github.com/repos/{ORG}/{repo}",
                headers={
                    "Authorization": f"Bearer {token}",
                    "User-Agent": "usecase-verify",
                },
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                return bool(json.load(response)["archived"])
        out = run(["gh", "api", f"repos/{ORG}/{repo}", "--jq", ".archived"])
        return out.strip() == "true"
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        return None


def release_tags(repo: str) -> list[str]:
    """Every plain x.y.z tag, oldest first (the release table)."""
    out = run(
        ["git", "ls-remote", "--tags", "--refs", f"https://github.com/{ORG}/{repo}.git"]
    )
    names = {
        line.split("refs/tags/")[-1].lstrip("v")
        for line in out.splitlines()
        if "refs/tags/" in line
    }
    plain = [n for n in names if re.fullmatch(r"\d+\.\d+\.\d+", n)]
    return sorted(plain, key=lambda n: tuple(int(p) for p in n.split(".")))


def fetch_history(
    repo: str, target: Path, main: Path, newest: str, count: int
) -> list[str]:
    """Older released versions, so the build can say which version first had a tool."""
    older = [t for t in release_tags(repo) if t != newest.lstrip("v")][-count:]
    got = []
    for tag in older:
        ref = next((r for r in (tag, "v" + tag)), tag)
        try:
            run(
                [
                    "git",
                    "fetch",
                    "--quiet",
                    "--depth",
                    "1",
                    "origin",
                    f"refs/tags/{ref}:refs/tags/{ref}",
                ],
                cwd=main,
            )
        except subprocess.CalledProcessError:
            ref = "v" + tag
            run(
                [
                    "git",
                    "fetch",
                    "--quiet",
                    "--depth",
                    "1",
                    "origin",
                    f"refs/tags/{ref}:refs/tags/{ref}",
                ],
                cwd=main,
            )
        dest = target / "history" / tag
        dest.mkdir(parents=True)
        archive = subprocess.run(
            ["git", "archive", ref],
            cwd=main,
            check=True,
            capture_output=True,
            timeout=900,
        )
        subprocess.run(["tar", "-x", "-C", str(dest)], input=archive.stdout, check=True)
        got.append(tag)
    return got


def fetch(repo: str, root: Path, history: int = 0) -> dict:
    target = root / repo
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    url = f"https://github.com/{ORG}/{repo}.git"
    main = target / "main"
    run(["git", "clone", "--quiet", "--depth", "1", url, str(main)])
    sha = run(["git", "rev-parse", "HEAD"], cwd=main).strip()
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=main).strip()
    tag = newest_release_tag(repo)
    if tag:
        run(
            [
                "git",
                "fetch",
                "--quiet",
                "--depth",
                "1",
                "origin",
                f"refs/tags/{tag}:refs/tags/{tag}",
            ],
            cwd=main,
        )
        rel = target / "release"
        rel.mkdir()
        archive = subprocess.run(
            ["git", "archive", tag],
            cwd=main,
            check=True,
            capture_output=True,
            timeout=900,
        )
        subprocess.run(["tar", "-x", "-C", str(rel)], input=archive.stdout, check=True)
    kept = fetch_history(repo, target, main, tag, history) if tag and history else []
    meta = {
        "history": kept,
        "repo": repo,
        "archived": archived_flag(repo),
        "default_branch": branch,
        "main_sha": sha,
        "release_tag": tag,
    }
    (target / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def repos_in_data() -> list[str]:
    """The core repositories plus every connector a use case names, over all data files."""
    names = set(CORE)
    for path in sorted(DATA.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for case in doc.get("use_cases", []):
            for step in case["steps"]:
                if step.get("connector"):
                    names.add(step["connector"])
            for agent in case.get("agents", []):
                names.add(agent.partition("/prompts/")[0])
    return sorted(names)


def repos_with_agents() -> list[str]:
    """Every active repository of the organization (the agents directory lists
    the prompts of all of them); the list comes from the GitHub API."""
    out = run(
        [
            "gh",
            "api",
            "--paginate",
            f"orgs/{ORG}/repos?per_page=100",
            "--jq",
            ".[] | select(.archived|not) | .name",
        ]
    )
    return sorted({n for n in out.split() if n and not n.startswith(".")} | set(CORE))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("repos", nargs="*")
    parser.add_argument(
        "--history",
        type=int,
        default=0,
        help="also fetch this many older released versions of each repository, for the minimum versions",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="every active repository, for the agents directory",
    )
    args = parser.parse_args()
    names = args.repos or (repos_with_agents() if args.all else repos_in_data())
    args.root.mkdir(parents=True, exist_ok=True)
    failed = []
    for name in names:
        try:
            meta = fetch(name, args.root)
            print(
                f"fetched {name} release={meta['release_tag'] or '-'} archived={meta['archived']}"
            )
        except (subprocess.SubprocessError, OSError) as error:
            failed.append(name)
            print(f"FAILED {name}: {error}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
