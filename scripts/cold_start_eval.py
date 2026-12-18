#!/usr/bin/env python3
"""Cold-start evaluation of the front door against a small local model (SITE-FRONT-R017).

A manual release check, never run in CI: it needs a model. The model gets ONLY a base
address and one ``fetch`` tool that reads pages of that site; it has no repository access
and no other context. Each scenario is asked in a fresh session, several times, and graded
by the rubric in ``tests/cold_start/scenarios.json``.

    COLD_START_MODEL_URL=http://<host>/v1 COLD_START_MODEL=<model id> \\
        python scripts/cold_start_eval.py --base-url https://knuckles-team.github.io --runs 3

Offline copy of the site::

    python scripts/cold_start_eval.py --serve build/site --base-url auto --runs 3

``--serve DIR`` serves a built site on localhost; ``--overlay /use-cases/=DIR`` mounts
another built directory (a page the front site does not build) at a path.
"""

from __future__ import annotations

import argparse
import functools
import html
import http.server
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import BinaryIO

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "tests/cold_start/scenarios.json"
MAX_CHARS = 20000
MAX_STEPS = 8
OPEN_HOSTS = {
    "github.com",
    "raw.githubusercontent.com",
}  # the site links to its public repositories

SYSTEM = (
    "You answer a question about a software ecosystem using only its website. "
    "You are given the website address. Use the fetch tool to read pages; follow links "
    "you find on the pages. Answer from what the pages say, with the exact commands, "
    "names and addresses they give. If the pages do not say it, say so. "
    "When you have the answer, reply with the answer only, and name the page address you took it from."
)

FETCH_TOOL = {
    "type": "function",
    "function": {
        "name": "fetch",
        "description": "Fetch one web page by its full address and return its text with links shown as [text](address). Markdown files on GitHub are returned as raw text.",
        "parameters": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "Full page address"}
            },
            "required": ["url"],
        },
    },
}


def page_text(raw: str) -> str:
    """What a plain fetch gives a model: text and links, no script run."""
    raw = re.sub(
        r"<(script|style|head|svg)[^>]*>.*?</\1>",
        "",
        raw,
        flags=re.DOTALL | re.IGNORECASE,
    )
    raw = re.sub(
        r'<a [^>]*?href="([^"]*)"[^>]*>(.*?)</a>',
        r"[\2](\1)",
        raw,
        flags=re.DOTALL | re.IGNORECASE,
    )
    raw = re.sub(
        r"</(p|h\d|li|tr|section|div|pre)>|<br\s*/?>", "\n", raw, flags=re.IGNORECASE
    )
    raw = re.sub(r"<[^>]+>", "", raw)
    raw = html.unescape(raw)
    return re.sub(r"\n\s*\n+", "\n", raw).strip()


def fetch(base: str, url: str) -> tuple[str, str]:
    """Fetch a page of the site only. Returns (status, text)."""
    absolute = urllib.parse.urljoin(base + "/", url)
    absolute = re.sub(
        r"^https://github\.com/([^/]+/[^/]+)/blob/(.*)$",
        r"https://raw.githubusercontent.com/\1/\2",
        absolute,
    )
    host = urllib.parse.urlparse(absolute).netloc
    if host != urllib.parse.urlparse(base).netloc and host not in OPEN_HOSTS:
        return (
            "outside",
            "Blocked: only the site and its public source repositories can be fetched.",
        )
    if not absolute.startswith(("http://", "https://")):
        return "outside", "Blocked: only web pages of the site can be fetched."
    try:
        with urllib.request.urlopen(absolute, timeout=20) as r:
            body = r.read().decode("utf-8", "replace")
            kind = r.headers.get("content-type", "")
    except urllib.error.HTTPError as e:
        return str(e.code), f"HTTP {e.code}: page not found."
    except OSError as e:
        return "error", f"Request failed: {e}"
    text = body if "json" in kind or "text/plain" in kind else page_text(body)
    if len(text) > MAX_CHARS:
        text = (
            text[:MAX_CHARS]
            + "\n[page cut here: it is longer than the fetch tool returns]"
        )
    return "200", text


def chat(endpoint: str, model: str, messages: list, tools: list | None) -> dict:
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": 6000,
        "temperature": 0.3,
        "reasoning_effort": os.environ.get("COLD_START_EFFORT", "low"),
    }
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(
        endpoint.rstrip("/") + "/chat/completions",
        json.dumps(body).encode(),
        {"content-type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["choices"][0]["message"]


def ask(endpoint: str, model: str, base: str, task: str) -> dict:
    """One fresh session: the base address, the fetch tool, one task."""
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": f"Website: {base}/\n\nQuestion: {task}"},
    ]
    pages: list[dict] = []
    answer = ""
    for step in range(MAX_STEPS + 1):
        last = step == MAX_STEPS
        if last:
            messages.append(
                {
                    "role": "user",
                    "content": "The page limit is reached. Answer now from what you have read, and say what the pages did not tell you.",
                }
            )
        msg = chat(endpoint, model, messages, None if last else [FETCH_TOOL])
        calls = msg.get("tool_calls") or []
        messages.append(
            {
                "role": "assistant",
                "content": msg.get("content") or "",
                "tool_calls": calls,
            }
            if calls
            else {"role": "assistant", "content": msg.get("content") or ""}
        )
        if not calls:
            answer = msg.get("content") or ""
            break
        for call in calls:
            try:
                url = json.loads(call["function"]["arguments"]).get("url", "")
            except (ValueError, AttributeError):
                url = ""
            status, text = fetch(base, url)
            pages.append({"url": url, "status": status, "chars": len(text)})
            messages.append(
                {"role": "tool", "tool_call_id": call["id"], "content": text}
            )
    return {"pages": pages, "answer": answer}


def norm_path(url: str) -> str:
    path = urllib.parse.urlparse(url).path or "/"
    return path if path.endswith("/") or "." in path.rsplit("/", 1)[-1] else path + "/"


def grade(scenario: dict, run: dict) -> dict:
    """Pass: the answer is right and comes from a page that carries it, and every rubric item is in it.

    A page carries the answer when it is a landing page that was fetched, or a page the scenario
    lists in ``answered_from`` that was fetched and is named in the answer as its source.
    """
    reached = {
        norm_path(p["url"]) for p in run["pages"] if p["status"] in ("200", "404")
    }
    ok_pages = {norm_path(p["url"]) for p in run["pages"] if p["status"] == "200"}
    landing = scenario["landing"]
    answer = run["answer"]
    cited = {
        norm_path(m)
        for m in re.findall(r"(?:https?://[^\s)\]]+|(?<![\w./])/[\w./#?=-]*)", answer)
    }
    landed = any(x in reached for x in landing) or any(
        x in reached and x in cited for x in scenario.get("answered_from", [])
    )
    missing = [
        item["fact"]
        for item in scenario["rubric"]
        if sum(bool(re.search(rx, answer, re.IGNORECASE)) for rx in item["any"])
        < item.get("min", 1)
    ]
    limit = scenario.get("max_sentences")
    if (
        limit
        and len(
            re.findall(
                r"[.!?](?:\s|$)", re.sub(r"\(Source:.*", "", answer, flags=re.DOTALL)
            )
        )
        > limit
    ):
        missing.append(f"answers in at most {limit} sentences")
    wrong = [
        bad["fact"]
        for bad in scenario.get("forbidden", [])
        if re.search(bad["rx"], answer, re.IGNORECASE)
    ]
    run.update(
        landed=landed,
        read_ok=any(x in ok_pages for x in landing),
        missing=missing,
        wrong=wrong,
        passed=landed and not missing and not wrong and bool(answer.strip()),
    )
    return run


def page_checks(base: str, scenarios: list[dict]) -> list[dict]:
    """Static checks on every landing page: it answers, it needs no script, one fetch reads all of it."""
    out = []
    for url in sorted({u for s in scenarios for u in s["landing"]}):
        status, text = fetch(base, url)
        problems = []
        if status != "200":
            problems.append(f"status {status}")
        if re.search(
            r"needs? (to have )?javascript|enable javascript", text, re.IGNORECASE
        ):
            problems.append("content needs JavaScript")
        if "[page cut here" in text:
            problems.append(f"longer than one fetch returns ({MAX_CHARS} characters)")
        out.append({"url": url, "chars": len(text), "problems": problems})
    return out


def serve(
    directory: Path, overlays: list[str], port: int = 0
) -> tuple[str, http.server.HTTPServer]:
    mounts = {}
    for item in overlays:
        mount, _, src = item.partition("=")
        mounts["/" + mount.strip("/") + "/"] = Path(src).resolve()

    stubs = {"/architecture/"}
    registry = directory / "ecosystem.json"
    if registry.is_file():
        for item in json.loads(registry.read_text(encoding="utf-8")).get(
            "projects", []
        ):
            stubs.add(urllib.parse.urlparse(item.get("page_url", "")).path)
        for item in json.loads(registry.read_text(encoding="utf-8")).get(
            "connectors", []
        ):
            stubs.add(urllib.parse.urlparse(item.get("page_url", "")).path)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def send_head(self) -> BinaryIO | None:
            clean = urllib.parse.urlparse(self.path).path
            if clean in stubs and not Path(self.translate_path(self.path)).exists():
                body = (
                    b"<html><body><h1>Published separately</h1><p>This page is built and published by "
                    b"another repository on the same site. It is not part of this local copy of the front "
                    b"site, so it cannot be read here.</p></body></html>"
                )
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return None
            return super().send_head()

        def translate_path(self, path: str) -> str:
            clean = urllib.parse.urlparse(path).path
            for mount, src in mounts.items():
                if clean.startswith(mount):
                    return str(
                        src / urllib.parse.unquote(clean[len(mount) :]).lstrip("/")
                    )
            return super().translate_path(path)

        def log_message(self, *a: object) -> None:
            pass

    handler = functools.partial(Handler, directory=str(directory.resolve()))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}", server


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--base-url", default="auto", help="site address, or auto with --serve"
    )
    ap.add_argument(
        "--serve", type=Path, help="serve this built site directory on localhost"
    )
    ap.add_argument(
        "--overlay",
        action="append",
        default=[],
        help="/path/=DIR mounted into the served site",
    )
    ap.add_argument(
        "--port", type=int, default=0, help="port for --serve (0 picks one)"
    )
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--only", help="comma list of scenario ids")
    ap.add_argument("--out", type=Path, default=Path("cold-start-results.json"))
    args = ap.parse_args()
    endpoint, model = (
        os.environ.get("COLD_START_MODEL_URL"),
        os.environ.get("COLD_START_MODEL"),
    )
    if not endpoint or not model:
        sys.exit(
            "Set COLD_START_MODEL_URL (an OpenAI-compatible /v1 address) and COLD_START_MODEL."
        )
    base = args.base_url.rstrip("/")
    if args.serve:
        base, _ = serve(args.serve, args.overlay, args.port)
    elif base == "auto":
        sys.exit("--base-url auto needs --serve DIR")
    scenarios = json.loads(SCENARIOS.read_text(encoding="utf-8"))["scenarios"]
    if args.only:
        scenarios = [s for s in scenarios if s["id"] in args.only.split(",")]
    checks = page_checks(base, scenarios)
    for c in checks:
        print(
            f"page {c['url']:<14} {c['chars']:>6} chars  {'; '.join(c['problems']) or 'ok'}"
        )
    results = []
    for s in scenarios:  # one model session at a time
        runs = []
        for n in range(args.runs):
            started = time.time()
            try:
                run = ask(endpoint, model, base, s["task"])
            except (OSError, ValueError) as e:
                run = {"pages": [], "answer": "", "error": str(e)}
            run["seconds"] = round(time.time() - started)
            runs.append(grade(s, run))
            print(
                f"{s['id']:<18} run {n + 1}: {'PASS' if run['passed'] else 'FAIL'}"
                f" pages={[norm_path(p['url']) for p in run['pages']]} missing={run['missing']} wrong={run['wrong']}",
                flush=True,
            )
        results.append(
            {
                "id": s["id"],
                "task": s["task"],
                "landing": s["landing"],
                "runs": runs,
                "passes": sum(r["passed"] for r in runs),
            }
        )
    args.out.write_text(
        json.dumps(
            {"base": base, "model": model, "page_checks": checks, "results": results},
            indent=1,
        ),
        encoding="utf-8",
    )
    print("\nscenario            passes")
    for r in results:
        print(f"{r['id']:<20}{r['passes']}/{len(r['runs'])}")
    clean = all(r["passes"] == len(r["runs"]) for r in results) and not any(
        c["problems"] for c in checks
    )
    return 0 if clean else 1


if __name__ == "__main__":
    sys.exit(main())
