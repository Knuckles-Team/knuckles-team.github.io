"""The Pages workflow builds the use-case directory before it publishes (ORG-CATALOGUE-R009)."""

import importlib.util
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github/workflows/pages.yml"


def steps() -> list[str]:
    """The workflow's steps as text, in order."""
    text = WORKFLOW.read_text(encoding="utf-8")
    return re.split(r"(?m)^      - (?=name:|uses:)", text)[1:]


def position(parts: list[str], needle: str) -> int:
    found = [i for i, part in enumerate(parts) if needle in part]
    assert found, f"the Pages workflow has no step that runs or uses {needle}"
    return found[0]


# spec: ORG-CATALOGUE-R009
def test_the_use_case_build_runs_before_the_site_is_published():
    parts = steps()
    fetch = position(parts, "use-cases/tools/fetch_sources.py")
    dump = position(parts, "use-cases/tools/dump_operations.py")
    for which in ("release", "main"):
        assert any(
            "dump_operations.py" in part and f"--which {which}" in part
            for part in parts
        ), f"no step dumps the operations of the {which} tree"
    build = position(parts, "use-cases/tools/build.py")
    site = position(parts, "scripts/build_site.py")
    publish = position(parts, "actions/upload-pages-artifact")
    assert fetch < dump < build < site < publish


def test_the_site_publishes_the_directory_the_use_case_build_wrote():
    parts = steps()
    out = re.search(
        r"use-cases/tools/build\.py[^\n]*?--out\s+(\S+)",
        parts[position(parts, "use-cases/tools/build.py")],
        re.DOTALL,
    )
    assert out, "the use-case build step names no --out directory"
    site = parts[position(parts, "scripts/build_site.py")]
    assert re.search(r"--use-cases\s+" + re.escape(out.group(1)) + r"(\s|$)", site)


# spec: ORG-CATALOGUE-R009
def test_a_host_rule_of_an_engine_that_is_not_out_yet_does_not_stop_the_site():
    """Main may name engine operations that the newest published engine lacks."""
    path = ROOT / "use-cases/tools/dump_operations.py"
    spec = importlib.util.spec_from_file_location("dump_operations", path)
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)

    def with_host_rule(ops):
        if stale := factory.HOST_ONLY - {op.id for op in ops}:
            raise ValueError(f"names no operation: {sorted(stale)}")
        return [op.id for op in ops if op.id in factory.HOST_ONLY]

    factory = SimpleNamespace(
        HOST_ONLY=frozenset({"known", "awaited"}), _with_host_rule=with_host_rule
    )
    ops = [SimpleNamespace(id="known"), SimpleNamespace(id="free")]
    with pytest.raises(ValueError, match="awaited"):
        factory._with_host_rule(ops)
    tool.spare_awaited_host_rules(factory)
    assert factory._with_host_rule(iter(ops)) == ["known"]


# spec: ORG-CATALOGUE-R009
def test_an_agent_whose_prompt_is_derived_at_build_stays_on_the_site(
    tmp_path, monkeypatch
):
    """Main has no file for a derived prompt; the released file still shows the agent."""
    monkeypatch.syspath_prepend(str(ROOT / "use-cases/tools"))
    sources = importlib.import_module("sources")
    repo = tmp_path / "tool-connector"
    for tree, stems in (("release", ("old", "both")), ("main", ("both",))):
        prompts = repo / tree / "tool_connector/prompts"
        prompts.mkdir(parents=True)
        (prompts.parent / "__init__.py").write_text("")
        (repo / tree / "pyproject.toml").write_text('[project]\nname = "x"\n')
        for stem in stems:
            text = json.dumps({"title": f"{stem} of {tree}", "agent": {"tools": []}})
            (prompts / f"{stem}.json").write_text(text)
    (repo / "meta.json").write_text(json.dumps({"main_sha": "1", "release_tag": "v1"}))
    found = sources.Repo(repo)
    assert {s: (p["which"], p["title"]) for s, p in found.prompts().items()} == {
        "old": ("release", "old of release"),
        "both": ("main", "both of main"),
    }
    assert "old of release" in found.prompt_text("old")


# spec: ORG-CATALOGUE-R009
def test_an_operation_that_main_holds_back_is_a_gap_and_not_an_error(
    tmp_path, monkeypatch
):
    monkeypatch.syspath_prepend(str(ROOT / "use-cases/tools"))
    sources = importlib.import_module("sources")
    verify = importlib.import_module("verify")
    dump = tmp_path / "operations-main.json"
    served = {"effect": "read", "scopes": ["a:read"], "handler": "h"}
    dump.write_text(json.dumps({"a.get": served, "b.get": {"awaited": True}}))
    tree = sources.Tree(tmp_path, dump)
    assert set(tree.operations()) == {"a.get"}
    assert tree.awaited_operations() == {"b.get"}
    for allow_gaps, where in ((True, "gaps"), (False, "errors")):
        report = verify.Report(allow_gaps)
        report.fail("case", "OPERATION_AWAITED", "step: b.get")
        assert [e["code"] for e in getattr(report, where)] == ["OPERATION_AWAITED"]


# spec: ORG-CATALOGUE-R009
def test_a_rule_of_a_derived_prompt_is_read_in_the_release(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "use-cases/tools"))
    sources = importlib.import_module("sources")
    rule = json.dumps({"guardrails": ["Ask before a purchase."]})
    for tree, path in (("release", "a/prompts/b.json"), ("main", "a/prompts/c.json")):
        (tmp_path / tree / path).parent.mkdir(parents=True)
        (tmp_path / tree / path).write_text(rule)
    (tmp_path / "main/a/prompts/old.json").write_text("{}")
    (tmp_path / "release/a/prompts/old.json").write_text(rule)
    repo = sources.Repo(tmp_path)
    for path, which in (("a/prompts/b.json", "release"), ("a/prompts/c.json", "main")):
        found = repo.locate(path, "Ask before a purchase.")
        assert found and found["which"] == which
    assert repo.locate("a/prompts/old.json", "Ask before a purchase.") is None
