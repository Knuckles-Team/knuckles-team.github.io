"""The use cases that follow from what each connector declares."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

import derive
import pytest
from fixture import build_sources
from sources import Sources

SOURCES = """
SOURCES = (
    source_meta(tool="demo_get_things", record_type="demo_SalesOrder", cursor_field="updated",
        edges=[{"contract": "thing-link", "role": "%s", "target_field": "key"}]),
    source_meta(tool="demo_get_newer_things", record_type="SalesOrder"),
)
"""
LINKS = """
ENTRIES = (LinkContract(name="thing-link", key_kind="thing", normalizer=keys.thing),)
"""


def _tree(tmp_path: Path) -> Path:
    root = build_sources(tmp_path / "src")
    (root / "demo-agent/main/demo_agent/connector_sources.py").write_text(
        SOURCES % "anchor", encoding="utf-8"
    )
    other = root / "other-mcp/main/other_mcp/connector_sources.py"
    other.parent.mkdir(parents=True)
    other.write_text(
        (SOURCES % "reference").replace("demo_SalesOrder", "Invoice"), encoding="utf-8"
    )
    (root / "other-mcp/meta.json").write_text(
        (root / "demo-agent/meta.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    links = root / "scion-sdk/main" / derive.LINKS
    links.parent.mkdir(parents=True, exist_ok=True)
    links.write_text(LINKS, encoding="utf-8")
    (root / "scion-sdk/meta.json").write_text(
        (root / "demo-agent/meta.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    return root


NAMES = {"demo-agent": "Demo", "other-mcp": "Other", "medulla": "Medulla"}


# spec: ORG-CATALOGUE-R045
def test_each_record_kind_agent_and_link_becomes_one_case(tmp_path):
    document = derive.derive(Sources(_tree(tmp_path)), NAMES)
    cases = {c["id"]: c for c in document["cases"]}

    order = cases["ask/demo-agent/sales-order"]
    assert (
        order["question"]
        == "Which sales orders are in Demo, and which of them changed last?"
    )
    assert order["tools"] == ["demo_get_newer_things", "demo_get_things"]

    job = cases["act/demo-agent/demo-steward"]
    assert job["question"] == "Look after the demo things."
    assert job["agent"] == "demo-agent/prompts/demo-steward"

    joined = cases["across/thing-link"]
    assert joined["connectors"] == ["demo-agent", "other-mcp"]
    assert joined["question"] == (
        "Which invoices belong to which sales orders, across Demo and Other?"
    )

    assert {c["proof"] for c in cases.values()} == {"not run"}
    assert document["without_act"] == ["other-mcp"]
    assert "medulla" not in document["systems"]

    body = derive.page_body(document, {"demo-agent": [("a-case", "A <case>")]})
    assert 'id="other-mcp"' in body
    assert '<a href="../#a-case">A &lt;case&gt;</a>' in body


# spec: ORG-CATALOGUE-R045
def test_a_case_id_given_twice_stops_the_build(tmp_path, monkeypatch):
    sources = Sources(_tree(tmp_path))
    once = derive.act_cases
    monkeypatch.setattr(derive, "act_cases", lambda *a: once(*a) * 2)
    with pytest.raises(ValueError, match="DERIVED_ID_TWICE"):
        derive.derive(sources, NAMES)


# spec: ORG-CATALOGUE-R045
def test_the_page_says_only_that_a_step_that_cannot_be_undone_asks(tmp_path):
    root = _tree(tmp_path)
    prompt = root / "demo-agent/main/demo_agent/prompts/demo-steward.json"
    doc = json.loads(prompt.read_text(encoding="utf-8"))
    doc["agent"]["tools"] = ["demo_get_things", "demo_delete_thing"]
    prompt.write_text(json.dumps(doc), encoding="utf-8")
    cases = derive.derive(Sources(root), NAMES)["cases"]
    job = next(c for c in cases if c["id"] == "act/demo-agent/demo-steward")
    assert job["asks_first"] == ["demo_delete_thing"]


@pytest.mark.parametrize(
    ("record_type", "stem", "label", "many"),
    [
        (
            "CmdbBusinessService",
            "servicenow",
            "CMDB business service",
            "CMDB business services",
        ),
        ("k8s-deployment", "", "Kubernetes deployment", "Kubernetes deployments"),
        ("uptimekuma", "uptime-kuma", "entry", "entries"),
        ("AdGuardRewrite", "adguard-home", "rewrite", "rewrites"),
        ("SearchIndex", "", "search index", "search indexes"),
        ("media", "", "media", "media"),
    ],
)
def test_a_record_type_reads_as_words(record_type, stem, label, many):
    assert derive.label_of(record_type, stem) == label
    assert derive.plural(label) == many
