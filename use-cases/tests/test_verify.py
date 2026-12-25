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


# spec: ORG-CATALOGUE-R001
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


# spec: ORG-CATALOGUE-R037.5
def test_an_act_without_approval_needs_the_owners_sentence_for_it(tmp_path, sources):
    def freed(quote):
        def mutate(case):
            case["approvals"] = []
            case["steps"][3]["no_approval"] = {
                "repo": "demo-agent",
                "path": "specs/demo/requirements.md",
                "quote": quote,
            }

        return mutated(mutate)

    codes, _ = run(tmp_path, sources, freed("`stop` needs no approval"))
    assert "ACT_WITHOUT_APPROVAL" not in codes
    assert "APPROVAL_QUOTE" in codes  # the sentence must also be in the source
    codes, _ = run(tmp_path, sources, freed("`stop` ends the session"))
    assert "ACT_WITHOUT_APPROVAL" in codes


# spec: ORG-CATALOGUE-R002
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


# spec: ORG-CATALOGUE-R004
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
    assert "AVAILABILITY_STORED" in codes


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


# spec: ORG-CATALOGUE-R005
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


# spec: ORG-CATALOGUE-R003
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


# spec: ORG-CATALOGUE-R012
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


# spec: ORG-CATALOGUE-R013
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


# spec: ORG-CATALOGUE-R014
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


# spec: ORG-CATALOGUE-R016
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


# spec: ORG-CATALOGUE-R004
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
    assert "AVAILABILITY_STORED" in codes


# spec: ORG-CATALOGUE-R004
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


# spec: ORG-CATALOGUE-R017
def test_the_meet_of_every_pair_of_availabilities_is_the_weaker():
    order = list(verify.Availability)
    assert [a.value for a in order] == ["planned", "next_release", "works_today"]
    for i, a in enumerate(order):
        for j, b in enumerate(order):
            assert verify.weakest([a, b]) is order[min(i, j)]
    assert verify.weakest([]) is verify.Availability.WORKS_TODAY


def test_a_record_with_a_stored_availability_is_refused(tmp_path, sources):
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c.update(availability={"claim": "works_today"})),
    )
    assert "AVAILABILITY_STORED" in codes


def test_a_missing_part_is_a_refusal_not_a_value(tmp_path, sources):
    codes, results = run(
        tmp_path,
        sources,
        mutated(lambda c: c["steps"][0].update(tool="demo_get_nothing")),
    )
    assert "TOOL_UNKNOWN" in codes
    assert all(v in set(verify.Availability) for v, _ in results[0]["reasons"])


def _annotate(sources, tool, **hints):
    for tree in ("main", "release"):
        path = sources / "demo-agent" / tree / "demo_agent" / "server.py"
        path.write_text(
            "@mcp.tool(\n"
            f'    name="{tool}",\n'
            f"    annotations={hints!r},\n"
            ")\nasync def f():\n    return 1\n",
            encoding="utf-8",
        )


# spec: ORG-CATALOGUE-R018
def test_asks_follows_the_declared_effect_of_each_step(tmp_path, sources):
    src = verify.Sources(sources)
    step = {"kind": "act", "connector": "demo-agent", "tool": "demo_delete_thing"}
    assert verify.declared_effect(step, src) == "approval_required"
    _annotate(sources, "demo_delete_thing", destructiveHint=True)
    src = verify.Sources(sources)
    assert verify.declared_effect(step, src) == "destructive"
    for effect, asks in {
        "read": False,
        "write_safe": False,
        "approval_required": True,
        "destructive": True,
        "publishing": True,
        None: False,
    }.items():
        assert verify.asks_for(effect) is asks
    op = {"kind": "act", "operation": {"id": "demo.write"}}
    assert verify.declared_effect(op, src) == "write_safe"
    _, results = run(tmp_path, sources, doc_with())
    assert results[0]["asks"] == {"d": True}


def test_a_record_with_a_hand_set_asks_is_refused(tmp_path, sources):
    codes, _ = run(
        tmp_path,
        sources,
        mutated(lambda c: c["approvals"][0].update(asks=False)),
    )
    assert "ASKS_STORED" in codes


def test_a_step_with_no_declared_effect_is_refused(tmp_path, sources):
    for tree in ("main", "release"):
        for path in (sources / "demo-agent" / tree / "demo_agent" / "prompts").glob(
            "*.json"
        ):
            doc = json.loads(path.read_text())
            doc["agent"]["guardrails"]["approval_required"] = []
            doc["instructions"]["guardrails"] = []
            path.write_text(json.dumps(doc))
    codes, _ = run(tmp_path, sources, doc_with())
    assert "EFFECT_UNDECLARED" in codes


def test_a_guardrail_that_asks_where_the_effect_does_not_is_refused(tmp_path, sources):
    _annotate(sources, "demo_delete_thing", readOnlyHint=True)
    codes, _ = run(tmp_path, sources, doc_with())
    assert "ASKS_EFFECT_DISAGREE" in codes


STANDING = {
    "when": "weekly audit",
    "agent": "demo-agent/prompts/demo-steward",
    "operations": ["schedules.create", "schedules.runs"],
}


def test_a_standing_job_uses_a_trigger_its_agent_declares(tmp_path, sources):
    codes, results = run(
        tmp_path, sources, mutated(lambda c: c.update(standing=dict(STANDING)))
    )
    assert codes == set()
    assert results[0]["computed"] == "works_today"
    bad = dict(STANDING, when="every minute")
    codes, _ = run(tmp_path, sources, mutated(lambda c: c.update(standing=bad)))
    assert "STANDING_TRIGGER" in codes


def test_a_standing_job_needs_the_served_schedule_operations(tmp_path, sources):
    bad = dict(STANDING, operations=["schedules.create", "demo.write"])
    codes, _ = run(tmp_path, sources, mutated(lambda c: c.update(standing=bad)))
    assert "STANDING_OPERATION" in codes
    other = dict(STANDING, agent="demo-agent/prompts/demo-spare")
    codes, _ = run(tmp_path, sources, mutated(lambda c: c.update(standing=other)))
    assert "STANDING_AGENT" in codes


def test_the_effects_table_of_a_connector_declares_a_tool_effect(sources):
    for tree in ("main", "release"):
        path = sources / "demo-agent" / tree / "demo_agent" / "connector_contracts.py"
        path.write_text(
            path.read_text()
            + '\nEFFECTS = {"demo_get_things": "read", "demo_delete_thing": "destructive"}\n'
        )
    src = verify.Sources(sources)
    step = {"kind": "act", "connector": "demo-agent", "tool": "demo_delete_thing"}
    assert verify.declared_effect(step, src) == "destructive"
    read = {"kind": "read", "connector": "demo-agent", "tool": "demo_get_things"}
    assert verify.declared_effect(read, src) == "read"


def test_a_case_names_only_defined_who_and_wants(tmp_path, sources):
    codes, _ = run(tmp_path, sources, mutated(lambda c: c.update(wants=["do"])))
    assert "THEME_UNKNOWN" in codes


def test_a_standing_trigger_not_yet_declared_is_planned_while_its_row_exists(
    tmp_path, sources
):
    row = {
        "when": "a new trigger",
        "agent": "demo-agent/prompts/demo-steward",
        "operations": ["schedules.create", "schedules.runs"],
    }
    planned = dict(row, planned={"repo": "arbora", "row": "ARBORA-DEMO-R001"})
    codes, _ = run(tmp_path, sources, mutated(lambda c: c.update(standing=planned)))
    assert codes == {"PLANNED_ROW"}


def test_a_gap_is_planned_under_allow_gaps_and_other_violations_still_fail(
    tmp_path, sources
):
    for tree in ("main", "release"):
        for path in (sources / "demo-agent" / tree / "demo_agent" / "prompts").glob(
            "*.json"
        ):
            doc = json.loads(path.read_text())
            doc["agent"]["guardrails"]["approval_required"] = []
            doc["instructions"]["guardrails"] = []
            path.write_text(json.dumps(doc))
    report, results = verify.verify_doc(doc_with(), sources, allow_gaps=True)
    assert not report.errors
    codes = {g["code"] for g in report.gaps}
    assert "EFFECT_UNDECLARED" in codes and codes <= verify.GAP_CODES
    assert results[0]["computed"] == "planned"
    broken = mutated(lambda c: c["steps"][0].update(tool="demo_get_nothing"))
    report, _ = verify.verify_doc(broken, sources, allow_gaps=True)
    assert "TOOL_UNKNOWN" in {e["code"] for e in report.errors}


def test_store_is_a_write_verb():
    """ORG-CATALOGUE-R005: a connector whose create operations are named store_* has act steps
    that name a write, and a store_* tool in a read step is refused as a write."""
    assert verify.verb_of("firefly_iii_store_transaction", "firefly_iii") == "store"
    assert "store" in verify.ACT_VERBS
    assert "store" not in verify.READ_VERBS


# spec: ORG-CATALOGUE-R001
def test_a_write_without_a_write_verb_is_still_a_write():
    for tool in ("rm_git_clone", "rm_git_commit"):
        assert verify.tool_kind_fault("act", tool, "rm") is None
        assert "writes" in verify.tool_kind_fault("read", tool, "rm")
    assert "act" in verify.tool_kind_fault("act", "demo_get_thing", "demo")
    assert verify.tool_kind_fault("read", "demo_get_thing", "demo") is None


# spec: ORG-CATALOGUE-R002
def test_a_stated_write_is_an_act_and_a_stated_read_frees_no_write():
    fault = verify.tool_kind_fault
    assert fault("act", "demo_export_files", "demo") is not None
    assert fault("act", "demo_export_files", "demo", "approval_required") is None
    assert fault("act", "demo_get_thing", "demo", "read") is not None
    assert fault("read", "demo_delete_thing", "demo", "read") is not None
    assert fault("read", "trino_run_query", "trino") is None
    assert fault("act", "trino_run_query", "trino") is not None


# spec: ORG-CATALOGUE-R002
def test_a_tool_an_agent_lists_is_a_tool_and_an_unlisted_one_is_not(tmp_path, sources):
    root = verify.Sources(sources).repo("demo-agent").main.root
    prompt = next(root.glob("*/prompts/demo-steward.json"))
    doc = json.loads(prompt.read_text(encoding="utf-8"))
    doc.setdefault("agent", {})["tools"] = ["handshake", 7]
    prompt.write_text(json.dumps(doc), encoding="utf-8")
    tree = verify.Sources(sources).repo("demo-agent").main
    assert "handshake" in tree.documented_tools()
    assert "wave" not in tree.documented_tools()


# spec: ORG-CATALOGUE-R001
def test_a_question_that_arbora_does_not_accept_is_planned_or_refused(
    tmp_path, sources
):
    listed = sources / "arbora/main/arbora/api/ops/development.py"
    listed.parent.mkdir(parents=True, exist_ok=True)
    listed.write_text('Question = Literal[\n    "next_unblocked_task",\n]\n')

    def ask(question, **extra):
        operation = {"id": "spec.query", "effect": "read", "question": question}
        step = {"operation": operation, **extra}
        codes, _ = run(tmp_path, sources, mutated(lambda c: c["steps"][0].update(step)))
        return codes

    assert "QUESTION_UNKNOWN" in ask("release_order")
    assert "QUESTION_MISSING" in ask("")
    assert "QUESTION_UNKNOWN" not in ask("next_unblocked_task")
    planned = {"planned": {"repo": "this", "row": "ORG-CATALOGUE-R001"}}
    assert "QUESTION_UNKNOWN" not in ask("release_order", **planned)


def test_a_repository_is_read_once_for_a_build(sources):
    known = verify.Sources(sources)
    assert known.repo("demo-agent") is known.repo("demo-agent")
    assert known.repo("demo-agent") is not verify.Sources(sources).repo("demo-agent")
