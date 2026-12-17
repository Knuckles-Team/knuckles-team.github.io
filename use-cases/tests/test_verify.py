"""The verifier rejects what the sources do not contain (ORG-CATALOGUE-R001..R005)."""

import copy
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "tools"))

import pytest
import verify
from fixture import CASE, build_sources, doc_with, write_doc


@pytest.fixture()
def sources(tmp_path):
    return build_sources(tmp_path / "src")


def run(tmp_path, sources, doc):
    report, results = verify.verify(write_doc(tmp_path / "d.json", doc), sources)
    return {e["code"] for e in report.errors}, results


def mutated(mutate):
    case = copy.deepcopy(CASE)
    mutate(case)
    return doc_with(**case)


def test_a_true_use_case_passes(tmp_path, sources):
    codes, results = run(tmp_path, sources, doc_with())
    assert codes == set()
    assert results[0]["computed"] == "works_today"


def test_graph_rules_reject_cycles_and_unapproved_acts(tmp_path, sources):
    codes, _ = run(
        tmp_path, sources, mutated(lambda c: c["steps"][0].update(after=["c"]))
    )
    assert "STEP_CYCLE" in codes
    codes, _ = run(tmp_path, sources, mutated(lambda c: c.update(approvals=[])))
    assert "ACT_WITHOUT_APPROVAL" in codes
    codes, _ = run(
        tmp_path, sources, mutated(lambda c: c["steps"][2].update(after=["zzz"]))
    )
    assert "STEP_DEPENDENCY_UNKNOWN" in codes


def test_invented_names_are_rejected(tmp_path, sources):
    for field, value, code in (
        ("tool", "demo_get_unicorns", "TOOL_UNKNOWN"),
        ("records", "Unicorn", "RECORD_CLASS"),
        ("agent", "demo-agent/prompts/made-up", None),
    ):
        codes, _ = run(
            tmp_path,
            sources,
            mutated(
                lambda c, field=field, value=value: c["steps"][0].update({field: value})
            ),
        )
        assert codes, field
        if code:
            assert code in codes
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c["steps"][1]["engine"].update(crate="medulla-unicorn")),
    )
    assert "ENGINE_CRATE" in codes
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c["steps"][0].update(connector="no-such-agent")),
    )
    assert "CONNECTOR_MISSING" in codes


def test_a_read_step_cannot_name_a_write_tool(tmp_path, sources):
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c["steps"][0].update(tool="demo_delete_thing")),
    )
    assert "TOOL_KIND" in codes


def test_availability_is_the_weakest_step(tmp_path, sources):
    _, results = run(
        tmp_path,
        sources,
        mutated(lambda c: c["steps"][0].update(tool="demo_get_newer_things")),
    )
    assert results[0]["computed"] == "next_release"
    codes, _ = run(
        tmp_path,
        sources,
        mutated(
            lambda c: (
                c.update(availability={"claim": "works_today"})
                or c["steps"][0].update(tool="demo_get_newer_things")
            )
        ),
    )
    assert "AVAILABILITY_MISMATCH" in codes


def test_planned_needs_an_existing_row(tmp_path, sources):
    planned = {
        "id": "p",
        "kind": "read",
        "label": "Later",
        "short": "later",
        "planned": {"repo": "medulla", "row": "MEDULLA-NOPE-R001"},
        "after": [],
    }
    codes, _ = run(tmp_path, sources, mutated(lambda c: c["steps"].append(planned)))
    assert "PLANNED_ROW" in codes


def test_an_unquoted_approval_rule_is_rejected(tmp_path, sources):
    def bad(c):
        c["approvals"][0]["rules"][1]["quote"] = "Everything is allowed."

    codes, _ = run(tmp_path, sources, mutated(bad))
    assert "APPROVAL_QUOTE" in codes

    def other_tool(c):
        c["steps"][3]["tool"] = "demo_get_things"
        c["steps"][3]["kind"] = "act"

    codes, _ = run(tmp_path, sources, mutated(other_tool))
    assert "APPROVAL_TOOL" in codes or "TOOL_KIND" in codes


def test_an_answer_statement_needs_evidence(tmp_path, sources):
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c["answer"]["statements"][0].update({"from": ["nope"]})),
    )
    assert "ANSWER_EVIDENCE" in codes


def test_private_wording_is_rejected(tmp_path, sources):
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c.update(summary="Runs on /home/apps/workspace")),
    )
    assert "PUBLIC_PRIVATE" in codes


def test_joins_need_a_shared_core_class(tmp_path, sources):
    join = {
        "kind": "shared-class",
        "between": ["a", "b"],
        "at": "c",
        "core_class": "Record",
        "on": "a record",
    }
    codes, _ = run(tmp_path, sources, mutated(lambda c: c["joins"].append(join)))
    assert codes, "a join over a class the engine does not have must fail"


def test_a_quote_keeps_the_meaning_of_its_heading(tmp_path, sources):
    def never(c):
        c["approvals"][0]["rules"].append(
            {
                "repo": "demo-agent",
                "path": "demo_agent/prompts/demo-steward.json",
                "quote": "Delete a thing without asking.",
            }
        )

    _, results = run(tmp_path, sources, mutated(never))
    kinds = {m["polarity"] for m in results[0]["rules"]["d"]}
    assert {"must_not", "approval"} <= kinds
    codes, _ = run(
        tmp_path,
        sources,
        mutated(
            lambda c: (never(c), c["approvals"][0]["rules"][-1].update(polarity="must"))
        ),
    )
    assert "APPROVAL_POLARITY" in codes


def test_an_agent_must_do_a_step_and_prose_states_no_counts(tmp_path, sources):
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c["agents"].append("demo-agent/prompts/demo-spare")),
    )
    assert "AGENT_UNUSED" in codes
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c.update(summary="Three systems answer at once.")),
    )
    assert "NUMBER_IN_PROSE" in codes


def test_data_files_merge_and_conflicts_fail(tmp_path):
    import json

    first = {
        "who": [{"id": "ops", "label": "IT operations"}],
        "wants": [],
        "systems": {},
        "use_cases": [{"id": "a", "aliases": ["uc-q1"]}],
    }
    second = {
        "who": [{"id": "ops", "label": "IT operations"}],
        "wants": [],
        "systems": {},
        "use_cases": [{"id": "b", "aliases": []}],
    }
    (tmp_path / "usecases-1.json").write_text(json.dumps(first))
    (tmp_path / "usecases-2.json").write_text(json.dumps(second))
    merged = verify.load_doc(tmp_path)
    assert [c["id"] for c in merged["use_cases"]] == ["a", "b"] and len(
        merged["who"]
    ) == 1
    second["who"][0]["label"] = "Operations"
    (tmp_path / "usecases-2.json").write_text(json.dumps(second))
    with pytest.raises(verify.DataError):
        verify.load_doc(tmp_path)
    second["who"][0]["label"] = "IT operations"
    second["use_cases"][0]["id"] = "a"
    (tmp_path / "usecases-2.json").write_text(json.dumps(second))
    with pytest.raises(verify.DataError):
        verify.load_doc(tmp_path)


def test_an_engine_step_needs_a_served_method_with_a_bound_test(tmp_path, sources):
    def with_served(name):
        def change(case):
            for step in case["steps"]:
                if step.get("engine"):
                    step["engine"]["served"] = name

        return change

    for name, code in (
        (None, "ENGINE_NOT_SERVED"),
        ("NoSuchCall", "ENGINE_NOT_SERVED"),
        ("DemoUntested", "ENGINE_UNTESTED"),
    ):
        codes, _ = run(tmp_path, sources, mutated(with_served(name)))
        assert code in codes, name


def test_an_agent_must_list_the_tool_of_its_step(tmp_path, sources):
    def other_tool(case):
        case["steps"][0] = dict(case["steps"][0], tool="demo_get_newer_things")

    codes, _ = run(tmp_path, sources, mutated(other_tool))
    assert "AGENT_LACKS_TOOL" in codes


def test_general_promises_are_refused_in_prose(tmp_path, sources):
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda case: case.update(summary="Reading never changes anything.")),
    )
    assert "GENERAL_PROMISE" in codes


def test_an_operation_step_is_checked_against_the_served_operations(tmp_path, sources):
    def operation(op_id, effect, scope, kind="read"):
        def change(case):
            case["steps"][1] = {
                "id": "b",
                "kind": kind,
                "label": "Ask arbora",
                "short": "the answer",
                "operation": {"id": op_id, "effect": effect, "scope": scope},
                "after": [],
            }

        return change

    codes, _ = run(
        tmp_path, sources, mutated(operation("demo.ask", "read", "demo:read"))
    )
    assert not codes & {
        "OPERATION_UNKNOWN",
        "OPERATION_EFFECT",
        "OPERATION_SCOPE",
        "OPERATION_KIND",
        "OPERATION_UNTESTED",
    }
    for args, code in (
        (("demo.nope", "read", "demo:read"), "OPERATION_UNKNOWN"),
        (("demo.ask", "write", "demo:read"), "OPERATION_EFFECT"),
        (("demo.ask", "read", "other:scope"), "OPERATION_SCOPE"),
        (("demo.unnamed", "read", "demo:read"), "OPERATION_UNTESTED"),
        (("demo.write", "write", "demo:write"), "OPERATION_KIND"),
    ):
        codes, _ = run(tmp_path, sources, mutated(operation(*args)))
        assert code in codes, args


def test_only_a_changing_step_can_wait_for_your_yes(tmp_path, sources):
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda case: case["steps"][1].update({"after_yes": ["a"]})),
    )
    assert "YES_EDGE_KIND" in codes


def test_an_input_step_says_where_it_comes_from(tmp_path, sources):
    def add(source):
        def change(case):
            case["steps"].insert(
                0,
                {
                    "id": "who",
                    "kind": "input",
                    "label": "Say which one",
                    "short": "the one",
                    "after": [],
                    "source": source,
                },
            )

        return change

    codes, _ = run(
        tmp_path, sources, mutated(add({"from": "person", "ref": "the name"}))
    )
    assert "INPUT_SOURCE" not in codes and "INPUT_STEP" not in codes
    codes, _ = run(tmp_path, sources, mutated(add({"from": "step", "ref": "nowhere"})))
    assert "INPUT_SOURCE" in codes
    codes, _ = run(tmp_path, sources, mutated(add({})))
    assert "INPUT_SOURCE" in codes


def test_an_owner_case_names_the_core_use_case_it_serves(tmp_path, sources):
    doc = doc_with(owner=True)
    doc["core_use_cases"] = [
        {"id": "core-1", "n": 1, "title": "One"},
        {"id": "core-2", "n": 2, "title": "Two"},
    ]
    codes, _ = run(tmp_path, sources, doc)
    assert "CORE_USE_CASE" in codes and "CORE_UNCOVERED" in codes
    doc = doc_with(owner=True, core_use_case=1)
    doc["core_use_cases"] = [
        {"id": "core-1", "n": 1, "title": "One"},
        {"id": "core-2", "n": 2, "title": "Property"},
    ]
    codes, _ = run(tmp_path, sources, doc)
    assert not codes & {"CORE_USE_CASE", "CORE_UNCOVERED"}


def test_a_door_step_needs_a_test_in_arbora(tmp_path, sources):
    def door(case):
        case["steps"][1] = {
            "id": "b",
            "kind": "read",
            "label": "Read the list",
            "short": "the list",
            "door": {
                "surface": "prompts/list",
                "test": "tests/nowhere.py::test_nothing",
            },
            "after": [],
        }

    codes, _ = run(tmp_path, sources, mutated(door))
    assert "DOOR_UNTESTED" in codes


def _dump(sources, which, ops):
    (sources / "arbora" / f"operations-{which}.json").write_text(
        json.dumps(ops), encoding="utf-8"
    )


def _operation_case(case):
    case["steps"][1] = {
        "id": "b",
        "kind": "read",
        "label": "Ask arbora",
        "short": "the answer",
        "operation": {"id": "demo.ask", "effect": "read", "scope": "demo:read"},
        "after": [],
    }


def test_an_operation_in_the_release_dump_works_today(tmp_path, sources):
    codes, results = run(tmp_path, sources, mutated(_operation_case))
    assert not codes
    assert results[0]["computed"] == "works_today"


def test_an_operation_only_on_main_needs_the_next_release_and_cannot_claim_more(
    tmp_path, sources
):
    released = {"demo.write": {"effect": "write", "scopes": ["demo:write"]}}
    main = {**released, "demo.ask": {"effect": "read", "scopes": ["demo:read"]}}
    _dump(sources, "release", released)
    _dump(sources, "main", main)
    codes, results = run(tmp_path, sources, mutated(_operation_case))
    assert not codes
    assert results[0]["computed"] == "next_release"
    codes, _ = run(
        tmp_path,
        sources,
        mutated(
            lambda c: (
                _operation_case(c),
                c.update(availability={"claim": "works_today"}),
            )
        ),
    )
    assert "AVAILABILITY_MISMATCH" in codes


def test_an_operation_in_neither_dump_is_refused_and_a_missing_dump_is_named(
    tmp_path, sources
):
    _dump(sources, "release", {})
    _dump(sources, "main", {})
    codes, _ = run(tmp_path, sources, mutated(_operation_case))
    assert "OPERATION_UNKNOWN" in codes
    (sources / "arbora" / "operations-main.json").unlink()
    codes, _ = run(tmp_path, sources, mutated(_operation_case))
    assert "OPERATION_DUMP" in codes
