"""The build is one self-contained file and refuses unverified claims (ORG-CATALOGUE-R006, R009)."""

import copy
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
USE_CASES = HERE.parent
REPO = USE_CASES.parent
sys.path.insert(0, str(HERE))

from fixture import CASE, build_sources, doc_with, write_doc


def build(tmp_path, doc):
    sources = build_sources(tmp_path / "src")
    data = write_doc(tmp_path / "data.json", doc)
    out = tmp_path / "out"
    run = subprocess.run(
        [
            sys.executable,
            str(USE_CASES / "tools/build.py"),
            "--sources",
            str(sources),
            "--out",
            str(out),
            "--data",
            str(data),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return run, out / "index.html"


def embedded(html: str) -> dict:
    match = re.search(
        r'<script type="application/json" id="uc-data">(.*?)</script>', html, re.DOTALL
    )
    return json.loads(match.group(1).replace("<\\/", "</"))


# spec: ORG-CATALOGUE-R006
# spec: ORG-CATALOGUE-R009
def test_the_build_is_one_file_and_refuses_violations(tmp_path):
    run, page = build(tmp_path, doc_with())
    assert run.returncode == 0, run.stderr
    html = page.read_text(encoding="utf-8")
    assert not re.search(
        r'(?:src|href)="(?!#|\.\./|\./|https://github\.com/|https://knuckles-team\.github\.io/)',
        html.replace("</a>", ""),
    )
    assert "<link " not in html and "@import" not in html
    case = embedded(html)["cases"][0]
    assert case["avail"]["word"] == "works_today"
    assert case["stages"] == [["a", "b"], ["c"], ["d"]]
    assert case["agents"][0]["steps"] and "rules" not in case["agents"][0], (
        "a case carries its agent steps, not the prompt text"
    )
    texts = json.loads(
        (page.parent / "agents" / "demo-agent.json").read_text(encoding="utf-8")
    )
    assert texts["demo-steward"]["rules"], (
        "the prompt text is written once, to the repository's file"
    )
    assert case["answer"]["statements"][0]["evidence"][0]["step"] == "a"
    bad, page2 = build(
        tmp_path / "bad",
        doc_with(
            steps=[dict(CASE["steps"][0], tool="demo_get_unicorns")] + CASE["steps"][1:]
        ),
    )
    assert bad.returncode == 1 and "TOOL_UNKNOWN" in bad.stderr
    assert not page2.exists()


def test_the_published_data_has_unique_ids_and_aliases():
    sys.path.insert(0, str(USE_CASES / "tools"))
    import verify

    doc = verify.load_doc(USE_CASES / "data")
    ids = [c["id"] for c in doc["use_cases"]]
    aliases = [a for c in doc["use_cases"] for a in c.get("aliases", [])]
    assert len(ids) == len(set(ids))
    assert len(aliases) == len(set(aliases))
    assert all(re.fullmatch(r"uc-q\d+", a) for a in aliases)
    assert not set(aliases) & set(ids)


def test_the_design_tokens_equal_the_verified_block():
    lock = json.loads(
        (REPO / "scripts/site-tokens.lock.json").read_text(encoding="utf-8")
    )
    own = (USE_CASES / "site/tokens.css").read_text(encoding="utf-8")
    assert f"{lock['package']} {lock['version']}: verified against the lock" in own


def test_the_directory_does_not_reach_outside_itself():
    for path in USE_CASES.rglob("*"):
        if (
            path.is_file()
            and path.suffix in {".py", ".js", ".css", ".html", ".json"}
            and "tests" not in path.parts
        ):
            text = path.read_text(encoding="utf-8")
            assert "../scripts" not in text and "../catalogue" not in text, path.name


def test_the_styles_use_tokens_and_no_raw_colour():
    css = (USE_CASES / "site/app.css").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", css)
    assert "prefers-reduced-motion" in css


def test_every_style_variable_is_a_token_or_set_by_the_page():
    css = (USE_CASES / "site/app.css").read_text(encoding="utf-8")
    tokens = (USE_CASES / "site/tokens.css").read_text(encoding="utf-8")
    script = (USE_CASES / "site/app.js").read_text(encoding="utf-8")
    defined = set(re.findall(r"(--[a-z0-9-]+):", tokens + css)) | set(
        re.findall(r'"(--[a-z0-9-]+)"', script)
    )
    used = set(
        re.findall(r"var\((--[a-z0-9-]+)\)", css)
    )  # a variable with a fallback may be set by a shell
    assert used <= defined, sorted(used - defined)


def test_counts_and_polarity_come_from_the_data(tmp_path):
    run, page = build(tmp_path, doc_with())
    assert run.returncode == 0, run.stderr
    case = embedded(page.read_text(encoding="utf-8"))["cases"][0]
    assert case["parallelText"] == "2 systems, read together"
    assert case["agents"][0]["steps"][0]["n"] == 1
    plain = [r["plain"] for r in case["approvals"][0]["rules"]]
    assert any(p.startswith("Arbora shows you a preview") for p in plain)
    assert all(r["exact"] for r in case["approvals"][0]["rules"])
    assert case["flowIntro"].startswith("Two steps need nothing from each other")


def test_a_planned_use_case_cannot_be_featured(tmp_path):
    planned = {
        "id": "p",
        "kind": "read",
        "label": "Later",
        "short": "later",
        "planned": {"repo": "medulla", "row": "MEDULLA-X-R001"},
        "after": [],
    }
    doc = doc_with(
        featured=1,
        steps=[planned],
        approvals=[],
        agents=[],
        joins=[],
        answer={"intro": "x", "statements": [{"text": "x", "from": ["p"]}]},
    )
    run, _ = build(tmp_path, doc)
    assert run.returncode == 1


# spec: ORG-CATALOGUE-R011
def test_the_agents_directory_comes_from_the_prompts(tmp_path):
    run, page = build(tmp_path, doc_with())
    assert run.returncode == 0, run.stderr
    agents = embedded(page.read_text(encoding="utf-8"))["agents"]
    refs = {a["ref"]: a for a in agents}
    assert set(refs) == {
        "demo-agent/prompts/demo-spare",
        "demo-agent/prompts/demo-steward",
    }
    steward = refs["demo-agent/prompts/demo-steward"]
    texts = json.loads(
        (page.parent / "agents" / "demo-agent.json").read_text(encoding="utf-8")
    )
    assert steward["usecases"][0]["id"] == "demo" and texts["demo-steward"][
        "approval"
    ] == ["demo_delete_thing"]
    assert "directive" not in steward and steward["who"], (
        "the directory entry is light and filed by who asks"
    )
    assert (
        steward["avail"] == "works_today"
        and refs["demo-agent/prompts/demo-spare"]["usecases"] == []
    )


# spec: ORG-CATALOGUE-R015
def test_the_build_publishes_one_versioned_catalogue(tmp_path):
    from jsonschema import Draft202012Validator

    run, page = build(tmp_path, doc_with())
    assert run.returncode == 0, run.stderr
    out = page.parent / "catalogue"
    document = json.loads((out / "usecases.v2.json").read_text(encoding="utf-8"))
    schema = json.loads((out / "usecases.v2.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert list(Draft202012Validator(schema).iter_errors(document)) == []
    assert document["schema"] == "usecase-catalogue/2" and document["built_from"]["sha"]
    case = document["use_cases"][0]
    ids = {s["id"] for s in case["steps"]}
    assert all(dep in ids for s in case["steps"] for dep in s["after"])
    assert all(c["min_version"] for c in case["connectors"])
    assert {c["id"] for c in case["connectors"]} <= set(document["systems"])
    import hashlib

    digests = json.loads((out / "digests.json").read_text(encoding="utf-8"))["sha256"]
    for name, digest in digests.items():
        assert hashlib.sha256((out / name).read_bytes()).hexdigest() == digest


def test_the_page_lists_every_use_case_without_a_script(tmp_path):
    run, page = build(tmp_path, doc_with())
    assert run.returncode == 0, run.stderr
    html = page.read_text(encoding="utf-8")
    main = html.split('<main id="uc-app"', 1)[1].split("</main>", 1)[0]
    assert CASE["question"] in main
    assert 'href="./catalogue/usecases.v2.json"' in main
    assert "Works today" in main
    assert "needs JavaScript" not in html
    assert len(re.sub(r"<[^>]+>", "", main)) < 20000


def test_only_verified_publishes_the_proven_cases_and_names_the_rest(tmp_path):
    doc = doc_with()
    broken = copy.deepcopy(doc["use_cases"][0])
    broken.update(id="broken", aliases=["uc-q98"])
    broken["steps"][0]["tool"] = "demo_get_nothing"
    doc["use_cases"].append(broken)
    sources = build_sources(tmp_path / "src")
    data = write_doc(tmp_path / "data.json", doc)
    out = tmp_path / "out"
    omitted = tmp_path / "omitted.json"
    cmd = [
        sys.executable,
        str(USE_CASES / "tools/build.py"),
        "--sources",
        str(sources),
        "--out",
        str(out),
        "--data",
        str(data),
    ]
    strict = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert strict.returncode != 0 and not (out / "index.html").exists()
    lenient = subprocess.run(
        [*cmd, "--only-verified", "--omitted", str(omitted)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert lenient.returncode == 0, lenient.stderr
    assert "OMITTED 1: broken" in lenient.stdout
    assert json.loads(omitted.read_text()) == ["broken"]
    ids = [c["id"] for c in embedded((out / "index.html").read_text())["cases"]]
    assert ids == ["demo"]
    published = json.loads((out / "catalogue" / "usecases.v2.json").read_text())
    assert [c["id"] for c in published["use_cases"]] == ["demo"]


def test_a_release_candidate_writes_a_strict_catalogue_and_its_digest(tmp_path):
    sources = build_sources(tmp_path / "src")
    data = write_doc(tmp_path / "data.json", doc_with())
    target = tmp_path / "rc"
    cmd = [
        sys.executable,
        str(USE_CASES / "tools/build.py"),
        "--sources",
        str(sources),
        "--data",
        str(data),
        "--catalogue-out",
        str(target),
        "--catalogue-name",
        "usecases.v2.0.1.12.json",
    ]
    run = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stderr
    document = target / "usecases.v2.0.1.12.json"
    digest = json.loads((target / "usecases.v2.0.1.12.sha256.json").read_text())
    assert digest["sha256"] == hashlib.sha256(document.read_bytes()).hexdigest()
    assert digest["use_cases"] == 1
    assert sorted(p.name for p in target.iterdir()) == [
        "usecases.v2.0.1.12.json",
        "usecases.v2.0.1.12.sha256.json",
    ]
    lenient = subprocess.run(
        [*cmd, "--only-verified"], capture_output=True, text=True, check=False
    )
    assert lenient.returncode != 0
    broken = doc_with()
    broken["use_cases"][0]["steps"][0]["tool"] = "demo_get_nothing"
    write_doc(data, broken)
    strict = subprocess.run(cmd, capture_output=True, text=True, check=False)
    assert strict.returncode != 0 and "TOOL_UNKNOWN" in strict.stderr


# spec: ORG-CATALOGUE-R006
def test_every_old_anchor_whose_case_survives_opens_that_case():
    """The last old page held thirty questions; each one that still exists has its old address."""
    data = Path(__file__).resolve().parents[1] / "data"
    aliases = {}
    for path in sorted(data.glob("*.json")):
        for items in json.loads(path.read_text(encoding="utf-8")).values():
            if isinstance(items, list):
                for case in items:
                    if isinstance(case, dict):
                        for alias in case.get("aliases", []):
                            aliases[alias] = case["id"]
    assert aliases["uc-q14"] == "what-disturbs-the-home-network"
    assert aliases["uc-q15"] == "what-do-the-new-rules-oblige-us-to"
    assert aliases["uc-q19"] == "where-the-work-really-goes"
    assert {"uc-q1", "uc-q2", "uc-q17", "uc-q21"} <= set(aliases)


def _publish_all(tmp_path, doc):
    sources = build_sources(tmp_path / "src")
    data = write_doc(tmp_path / "data.json", doc)
    out = tmp_path / "out"
    omitted = tmp_path / "omitted.json"
    run = subprocess.run(
        [
            sys.executable,
            str(USE_CASES / "tools/build.py"),
            "--sources",
            str(sources),
            "--data",
            str(data),
            "--out",
            str(out),
            "--publish-all",
            "--omitted",
            str(omitted),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    return run, out, omitted


def test_publish_all_lists_every_case_with_an_honest_status(tmp_path):
    doc = doc_with()
    gapped = copy.deepcopy(doc["use_cases"][0])
    gapped.update(id="gapped", aliases=["uc-q97"])
    ghost = "demo-agent/prompts/demo-unpublished"
    gapped["agents"] = [*gapped["agents"], ghost]
    approving = {a["step"] for a in gapped.get("approvals", [])}
    mine = next(
        s for s in gapped["steps"] if s["kind"] == "reason" and s["id"] not in approving
    )
    mine["agent"] = ghost
    mine.pop("assistant", None)
    doc["use_cases"].append(gapped)
    run, out, omitted = _publish_all(tmp_path, doc)
    assert run.returncode == 0, run.stderr
    assert "PUBLISHED 2: available 1, planned 1" in run.stdout
    page = {c["id"]: c for c in embedded((out / "index.html").read_text())["cases"]}
    assert page["demo"]["avail"]["word"] == "works_today"
    assert page["gapped"]["avail"]["word"] == "planned"
    assert any("demo-unpublished" in m["text"] for m in page["gapped"]["missing"])
    kept = page["gapped"]
    assert "demo-agent/prompts/demo-unpublished" in [a["ref"] for a in kept["agents"]]
    assert [a["unreleased"] for a in kept["agents"] if "unpublished" in a["ref"]] == [
        True
    ]
    listed = json.loads(omitted.read_text())
    assert [x["id"] for x in listed] == ["gapped"]
    assert listed[0]["kind"] == "part_not_public_yet"
    served = json.loads((out / "catalogue" / "usecases.v2.json").read_text())
    assert [c["id"] for c in served["use_cases"]] == ["demo"]


def test_publish_all_never_publishes_a_case_with_an_unexplained_violation(tmp_path):
    doc = doc_with()
    broken = copy.deepcopy(doc["use_cases"][0])
    broken.update(id="broken", aliases=["uc-q96"])
    broken["steps"][0]["tool"] = "demo_get_nothing"
    doc["use_cases"].append(broken)
    run, out, _ = _publish_all(tmp_path, doc)
    assert run.returncode != 0 and "TOOL_UNKNOWN" in run.stderr
    assert not (out / "index.html").exists()


# spec: ORG-CATALOGUE-R019
def test_the_situation_is_on_the_detail_page_and_not_in_the_one_fetch_list(tmp_path):
    scene = "A tenant keeps a letter in the archive and asks what it says."
    run, page = build(tmp_path, doc_with(situation=scene))
    assert run.returncode == 0, run.stderr
    html = page.read_text(encoding="utf-8")
    assert embedded(html)["cases"][0]["situation"] == scene
    script = (USE_CASES / "site/app.js").read_text(encoding="utf-8")
    assert '"The situation"' in script and "c.situation" in script
    # the list that needs no script stays short enough for one fetch: the question, the systems, the state
    listed = re.search(r'<li id="demo">.*?</li>', html).group(0)
    assert scene not in listed and "Which demo things are stale" in listed


# spec: ORG-CATALOGUE-R020
def test_an_old_address_opens_without_a_script_and_with_one(tmp_path):
    run, page = build(tmp_path, doc_with())
    assert run.returncode == 0, run.stderr
    html = page.read_text(encoding="utf-8")
    assert '<span id="uc-q99"></span>' in html  # the list that needs no script
    assert "alias[a] = c.id" in (USE_CASES / "site/app.js").read_text(encoding="utf-8")


# spec: ORG-CATALOGUE-R011
def test_every_agent_page_has_a_static_target_in_the_page(tmp_path):
    run, page = build(tmp_path, doc_with())
    assert run.returncode == 0, run.stderr
    html = page.read_text(encoding="utf-8")
    ids = {a["id"] for a in embedded(html)["agents"]}
    assert ids
    for agent in ids:
        assert f'<span id="agent/{agent}"></span>' in html


# spec: SITE-FRONT-R025
def test_the_build_writes_connector_facts_from_the_fetched_sources_only(tmp_path):
    run, page = build(tmp_path, doc_with())
    assert run.returncode == 0, run.stderr
    facts = json.loads(
        (page.parent / "connector-facts.json").read_text(encoding="utf-8")
    )
    demo = facts["connectors"]["demo-agent"]
    assert facts["schema"] == "connector-facts/1"
    assert demo["archived"] is False and demo["version"] == "1.0.0"
    assert demo["tools_released"] == ["demo_delete_thing", "demo_get_things"]
    assert (
        "demo_get_newer_things" not in demo["tools_released"]
        and "demo_get_newer_things" in demo["tools_main"]
    )
    assert "resources" not in demo, (
        "a fact the sources do not hold is absent, never guessed"
    )


# spec: SITE-FRONT-R024
def test_declared_tools_counts_registered_tools_from_every_place_a_connector_declares_them(
    tmp_path,
):
    sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
    import sources

    root = tmp_path / "main"
    pkg = root / "demo_pkg"
    (pkg / "prompts").mkdir(parents=True)
    (pkg / "contracts").mkdir()
    (pkg / "contracts" / "one.py").write_text(
        'STEPS = (ToolStep("demo_alpha_one"), ToolStep("demo_alpha_two"))\n',
        encoding="utf-8",
    )
    (pkg / "server.py").write_text(
        '@mcp.tool(\n    title="x",\n)\nasync def handshake():\n    pass\n\n'
        "@server.tool()\ndef other_tool():\n    pass\n",
        encoding="utf-8",
    )
    snap = root / "content" / "snapshots"
    snap.mkdir(parents=True)
    (snap / "app.tools.json").write_text(
        json.dumps({"app": "app", "tools": [{"name": "go"}, {"name": "stop"}]}),
        encoding="utf-8",
    )
    found = sources.Tree(root).declared_tools()
    assert found == {
        "demo_alpha_one",
        "demo_alpha_two",
        "other_tool",
        "app_go",
        "app_stop",
        "handshake",
    }
