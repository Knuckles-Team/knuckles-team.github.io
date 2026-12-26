"""Each required use case is checked against the row that asks for it (ORG-CATALOGUE-R030...)."""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "tools"))

import verify

ROWS = {
    m[1]: line
    for line in (ROOT.parent / "specs/usecase-catalogue/requirements.md")
    .read_text()
    .splitlines()
    if (m := re.match(r"\| `ORG-CATALOGUE-(R\d+(?:\.\d+)?)` \|", line))
}
CASES = {
    case["id"]: case
    for path in sorted((ROOT / "data").glob("usecases-*.json"))
    for case in json.loads(path.read_text())["use_cases"]
}

# the connector that serves the tools of each prefix a row names
CONNECTORS = {
    "cornucopia_": "cornucopia-connector",
    "prospector_": "prospector-connector",
    "twenty_": "twenty-mcp",
    "webarchiver_": "webarchiver",
    "web_": "webarchiver",
    "scholarx_": "scholarx",
    "listmonk_": "listmonk-api",
    "erpnext_": "erpnext-agent",
    "repository_manager_": "repository-manager",
    "rm_": "repository-manager",
    "k8s_": "container-manager-mcp",
    "github_": "github-agent",
    "langfuse_": "langfuse-agent",
    "lgtm_": "lgtm-mcp",
    "emerald_exchange_": "emerald-exchange",
    "firefly_": "firefly-iii-mcp",
    "grocy_": "grocy-connector",
    "mealie_": "mealie-mcp",
    "paperless_": "paperless-ngx-mcp",
    "fh_": "farhand-connector",
    "sm_": "systems-manager",
    "quartermaster_": "quartermaster-connector",
    "wger_": "wger-agent",
}
# verifier findings that need no source tree
SOURCE_FREE = {
    "ACT_WITHOUT_APPROVAL",
    "NUMBER_IN_PROSE",
    "STEP_CYCLE",
    "STEP_DEPENDENCY_UNKNOWN",
}
STATEMENTS = {
    "finance": "not financial advice",
    "health": "not medical or dietetic advice",
}


def connector_of(token):
    return next((c for p, c in CONNECTORS.items() if token.startswith(p)), None)


def operations_of(names):
    """The served operations among the names; household.* are engine queries."""
    return [
        n
        for n in names
        if re.fullmatch(r"[a-z]+(\.[a-z_]+)+", n) and not n.startswith("household.")
    ]


def row_steps(line):
    """The numbered steps of a row as (names in backticks, engine step, asks)."""
    text = re.search(r"Steps: (.*?)(?= Approvals:)", line)[1]
    return [
        (
            re.findall(r"`([^`]+)`", part),
            part.startswith(("The engine", "The assistant"))
            and not operations_of(re.findall(r"`([^`]+)`", part)),
            "approval)" in part,
        )
        for part in re.split(r"\(\d+\) ", text)
        if part
    ]


def carries(step, names, engine, asks, approved):
    """Whether a case step does what a row step says."""
    if asks and step["id"] not in approved:
        return False
    agent = step.get("agent", "").split("/")[-1]
    if engine:
        kinds = ("act",) if asks else ("read", "reason")
        # the part of the person's assistant may be done by an agent that Arbora itself serves (R047)
        return step["kind"] in kinds and (not agent or agent.startswith("builtin-"))
    first = names[0] if names else ""
    # a part that is not released may have no agent yet; a named one must be the row's
    if re.fullmatch(r"[a-z]+(-[a-z]+)+", first) and not (
        agent == first or (not agent and step.get("planned"))
    ):
        return False
    if (
        re.fullmatch(r"[a-z]+(-[a-z]+)+", first)
        and not names[1:]
        and step["kind"] not in ("reason", "input")
    ):
        return False
    tools = [n for n in names if connector_of(n)]
    if tools:
        if step.get("tool"):
            return step["tool"] in tools
        return step["kind"] == "act" and step.get("connector") in {
            connector_of(t) for t in tools
        }
    operations = operations_of(names)
    if operations and not step.get("planned"):
        return step.get("operation", {}).get("id") in operations
    return True


def check_case_against_row(row, tmp_path):
    line = ROWS[row]
    case_id = re.search(r"case `([a-z0-9-]+)`", line)[1]
    case = CASES[case_id]
    assert case["question"] == re.search(r'Question: "(.*?)" Steps:', line)[1]

    # each step of the row is a step of the case, in the row's order
    approved = {a["step"] for a in case["approvals"]}
    steps = iter(case["steps"])
    for number, wanted in enumerate(row_steps(line), 1):
        assert any(carries(step, *wanted, approved) for step in steps), (
            f"{case_id}: step {number} of {row} is missing: {wanted}"
        )
    for step in case["steps"]:
        assert step.get("agent") in (None, *case["agents"]), f"{case_id}: {step['id']}"
        assert (
            step["kind"] != "act" or step["id"] in approved or step.get("no_approval")
        ), f"{case_id}: {step['id']} writes without the person's yes"

    guard = re.search(r"Guard: ([^;.]*)", line)
    wanted_guards = set(re.findall(r"`(\w+)`", guard[1])) if guard else set()
    guards = set(case.get("guards", []))
    assert wanted_guards <= guards, f"{case_id}: guards {wanted_guards - guards}"
    answer = json.dumps(case["answer"])
    for name, sentence in STATEMENTS.items():
        assert name not in guards or sentence in answer, f"{case_id}: {name} statement"
    if "private" in guards:
        assert "made up" in case["run_note"], f"{case_id}: example values"

    doc = verify.load_doc(ROOT / "data")
    doc["use_cases"] = [case]
    doc.pop("core_use_cases", None)
    report, _ = verify.verify_doc(doc, tmp_path, allow_gaps=True)
    found = [e for e in report.errors if e["use_case"] == case_id]
    assert not [e for e in found if e["code"] in SOURCE_FREE], found


def check_group(tmp_path, *groups):
    for group in groups:
        children = re.findall(
            r"`ORG-CATALOGUE-(R\d+\.\d+)`",
            ROWS[group].split("Children:")[1].split("|")[0],
        )
        assert children, group
        for row in children:
            check_case_against_row(row, tmp_path)


# spec: ORG-CATALOGUE-R030
def test_the_finance_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R030")


# spec: ORG-CATALOGUE-R031, ORG-CATALOGUE-R033
def test_the_food_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R031", "R033")


# spec: ORG-CATALOGUE-R032
def test_the_health_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R032")


# spec: ORG-CATALOGUE-R034
def test_the_authority_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R034")


# spec: ORG-CATALOGUE-R030.1
def test_case_file_financial_statements(tmp_path):
    check_case_against_row("R030.1", tmp_path)


# spec: ORG-CATALOGUE-R030.2
def test_case_financial_strategy_review(tmp_path):
    check_case_against_row("R030.2", tmp_path)


# spec: ORG-CATALOGUE-R030.3
def test_case_exchange_holdings_to_ledger(tmp_path):
    check_case_against_row("R030.3", tmp_path)


# spec: ORG-CATALOGUE-R031.1
def test_case_deals_for_my_meal_plan(tmp_path):
    check_case_against_row("R031.1", tmp_path)


# spec: ORG-CATALOGUE-R031.2
def test_case_cook_from_this_weeks_deals(tmp_path):
    check_case_against_row("R031.2", tmp_path)


# spec: ORG-CATALOGUE-R031.3
def test_case_farm_fresh_near_me(tmp_path):
    check_case_against_row("R031.3", tmp_path)


# spec: ORG-CATALOGUE-R031.4
def test_case_swap_to_meet_my_criteria(tmp_path):
    check_case_against_row("R031.4", tmp_path)


# spec: ORG-CATALOGUE-R031.5
def test_case_price_watch_on_staples(tmp_path):
    check_case_against_row("R031.5", tmp_path)


# spec: ORG-CATALOGUE-R031.6
def test_case_food_spending_against_plan_cost(tmp_path):
    check_case_against_row("R031.6", tmp_path)


# spec: ORG-CATALOGUE-R033.1
def test_case_what_is_in_my_pantry(tmp_path):
    check_case_against_row("R033.1", tmp_path)


# spec: ORG-CATALOGUE-R033.2
def test_case_cook_from_what_i_have(tmp_path):
    check_case_against_row("R033.2", tmp_path)


# spec: ORG-CATALOGUE-R033.3
def test_case_shop_only_for_what_is_missing(tmp_path):
    check_case_against_row("R033.3", tmp_path)


# spec: ORG-CATALOGUE-R033.4
def test_case_put_the_groceries_away(tmp_path):
    check_case_against_row("R033.4", tmp_path)


# spec: ORG-CATALOGUE-R033.5
def test_case_cooked_it_so_consume_it(tmp_path):
    check_case_against_row("R033.5", tmp_path)


# spec: ORG-CATALOGUE-R032.1
def test_case_what_should_i_eat_for_my_training(tmp_path):
    check_case_against_row("R032.1", tmp_path)


# spec: ORG-CATALOGUE-R032.2
def test_case_meal_plan_for_my_target_on_a_budget(tmp_path):
    check_case_against_row("R032.2", tmp_path)


# spec: ORG-CATALOGUE-R032.3
def test_case_cook_this_weeks_deals_within_my_macros(tmp_path):
    check_case_against_row("R032.3", tmp_path)


# spec: ORG-CATALOGUE-R032.4
def test_case_log_what_i_ate(tmp_path):
    check_case_against_row("R032.4", tmp_path)


# spec: ORG-CATALOGUE-R032.5
def test_case_am_i_on_track(tmp_path):
    check_case_against_row("R032.5", tmp_path)


# spec: ORG-CATALOGUE-R032.6
def test_case_grocery_spending_for_my_diet(tmp_path):
    check_case_against_row("R032.6", tmp_path)


# spec: ORG-CATALOGUE-R034.1
def test_case_which_system_holds_the_truth(tmp_path):
    check_case_against_row("R034.1", tmp_path)


# spec: ORG-CATALOGUE-R035
def test_the_inventory_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R035")


# spec: ORG-CATALOGUE-R037
def test_the_hosts_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R037")


# spec: ORG-CATALOGUE-R035.1
def test_case_where_is_it(tmp_path):
    check_case_against_row("R035.1", tmp_path)


# spec: ORG-CATALOGUE-R035.2
def test_case_can_i_build_this_board(tmp_path):
    check_case_against_row("R035.2", tmp_path)


# spec: ORG-CATALOGUE-R035.3
def test_case_low_stock_across_the_house(tmp_path):
    check_case_against_row("R035.3", tmp_path)


# spec: ORG-CATALOGUE-R035.4
def test_case_warranty_and_lifecycle_of_my_hardware(tmp_path):
    check_case_against_row("R035.4", tmp_path)


# spec: ORG-CATALOGUE-R037.1
def test_case_deploy_the_platform_on_my_hosts(tmp_path):
    check_case_against_row("R037.1", tmp_path)


# spec: ORG-CATALOGUE-R037.2
def test_case_deploy_or_upgrade_the_fleet(tmp_path):
    check_case_against_row("R037.2", tmp_path)


# spec: ORG-CATALOGUE-R037.3
def test_case_connect_to_a_new_system(tmp_path):
    check_case_against_row("R037.3", tmp_path)


# spec: ORG-CATALOGUE-R037.4
def test_case_add_a_host(tmp_path):
    check_case_against_row("R037.4", tmp_path)


# spec: ORG-CATALOGUE-R037.5
def test_case_help_on_a_remote_host(tmp_path):
    check_case_against_row("R037.5", tmp_path)


# spec: ORG-CATALOGUE-R037.6
def test_case_rebuild_a_wiped_host(tmp_path):
    check_case_against_row("R037.6", tmp_path)


# spec: ORG-CATALOGUE-R036
def test_the_outreach_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R036")


# spec: ORG-CATALOGUE-R036.1
def test_case_find_prospects(tmp_path):
    check_case_against_row("R036.1", tmp_path)


# spec: ORG-CATALOGUE-R036.2
def test_case_enrich_a_lead(tmp_path):
    check_case_against_row("R036.2", tmp_path)


# spec: ORG-CATALOGUE-R036.3
def test_case_plan_and_send_a_campaign(tmp_path):
    check_case_against_row("R036.3", tmp_path)


# spec: ORG-CATALOGUE-R036.4
def test_case_won_now_invoice(tmp_path):
    check_case_against_row("R036.4", tmp_path)


# spec: ORG-CATALOGUE-R038
def test_the_comparison_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R038")


# spec: ORG-CATALOGUE-R038.1
def test_case_compare_two_products(tmp_path):
    check_case_against_row("R038.1", tmp_path)


# spec: ORG-CATALOGUE-R038.2
def test_case_compare_one_with_many(tmp_path):
    check_case_against_row("R038.2", tmp_path)


# spec: ORG-CATALOGUE-R038.3
def test_case_compare_with_an_open_project_by_code(tmp_path):
    check_case_against_row("R038.3", tmp_path)


# spec: ORG-CATALOGUE-R038.4
def test_case_compare_at_the_requirement_level(tmp_path):
    check_case_against_row("R038.4", tmp_path)


# spec: ORG-CATALOGUE-R038.5
def test_case_follow_a_comparison_over_time(tmp_path):
    check_case_against_row("R038.5", tmp_path)


# spec: ORG-CATALOGUE-R039
def test_the_release_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R039")


# spec: ORG-CATALOGUE-R039.1
def test_case_scope_the_next_release(tmp_path):
    check_case_against_row("R039.1", tmp_path)


# spec: ORG-CATALOGUE-R039.2
def test_case_order_releases_across_repositories(tmp_path):
    check_case_against_row("R039.2", tmp_path)


# spec: ORG-CATALOGUE-R039.3
def test_case_plan_the_next_two_releases_everywhere(tmp_path):
    check_case_against_row("R039.3", tmp_path)


# spec: ORG-CATALOGUE-R039.4
def test_case_is_this_release_ready(tmp_path):
    check_case_against_row("R039.4", tmp_path)


# spec: ORG-CATALOGUE-R039.5
def test_case_release_notes_from_verified_rows(tmp_path):
    check_case_against_row("R039.5", tmp_path)


# spec: ORG-CATALOGUE-R040
def test_the_evolution_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R040")


# spec: ORG-CATALOGUE-R040.1
def test_case_why_did_this_get_worse(tmp_path):
    check_case_against_row("R040.1", tmp_path)


# spec: ORG-CATALOGUE-R040.2
def test_case_optimize_a_prompt(tmp_path):
    check_case_against_row("R040.2", tmp_path)


# spec: ORG-CATALOGUE-R040.3
def test_case_evolve_a_skill(tmp_path):
    check_case_against_row("R040.3", tmp_path)


# spec: ORG-CATALOGUE-R040.4
def test_case_fill_a_missing_capability(tmp_path):
    check_case_against_row("R040.4", tmp_path)


# spec: ORG-CATALOGUE-R040.5
def test_case_grow_the_ontology_from_failed_queries(tmp_path):
    check_case_against_row("R040.5", tmp_path)


# spec: ORG-CATALOGUE-R040.6
def test_case_fix_a_recurring_failure(tmp_path):
    check_case_against_row("R040.6", tmp_path)


# spec: ORG-CATALOGUE-R040.7
def test_case_weekly_improvement_report(tmp_path):
    check_case_against_row("R040.7", tmp_path)


# what each leaving step of R041.5 names, and the case steps that do it
LEAVING = (
    ("outer gate", {"edge"}),
    ("sign-in account is switched off", {"off"}),
    ("sign-in sessions end", {"out"}),
    ("service account is switched off", {"gl", "jf", "gr"}),
    ("read again", {"verify"}),
)


def check_leaving_order():
    """The leaving case takes the steps of its row in the row's order."""
    row = ROWS["R041.5"].split("Steps to leave:")[1].split("Approvals:")[0]
    parts = [part for part in re.split(r"\(\d+\) ", row) if part.strip()]
    case = CASES["offboard-a-person-from-home-services"]
    steps = {step["id"]: step for step in case["steps"]}

    def before(step_id):
        found = set(steps[step_id]["after"])
        for earlier in list(found):
            found |= before(earlier)
        return found

    assert len(parts) == len(LEAVING)
    done = set()
    for part, (words, ids) in zip(parts, LEAVING):
        assert words in part, f"R041.5 no longer says: {words}"
        for step_id in ids:
            assert done <= before(step_id), f"{step_id} runs before {done}"
        done |= ids
    services = LEAVING[3][1]
    for step_id in LEAVING[0][1] | LEAVING[1][1] | LEAVING[2][1]:
        assert not before(step_id) & services, f"{step_id} waits for a service"
    for step_id in services:
        assert "end its sessions" in steps[step_id]["label"], step_id


def check_joining_and_leaving(tmp_path):
    """R041.5 names two present records and the order of their steps."""
    check_leaving_order()
    for case_id, order in (
        (
            "onboard-a-person",
            ("preview", "ensure", "group", "edge", "gl", "jf", "vault", "welcome"),
        ),
        ("offboard-a-person-from-home-services", ()),
    ):
        case = CASES[case_id]
        ids = [step["id"] for step in case["steps"]]
        assert [i for i in ids if i in order] == list(order), case_id
        approved = {a["step"] for a in case["approvals"]}
        for step in case["steps"]:
            assert step["kind"] != "act" or step["id"] in approved, step["id"]
            assert "delete" not in step["label"].lower(), step["id"]
        doc = verify.load_doc(ROOT / "data")
        doc["use_cases"] = [case]
        doc.pop("core_use_cases", None)
        report, _ = verify.verify_doc(doc, tmp_path, allow_gaps=True)
        assert not [e for e in report.errors if e["code"] in SOURCE_FREE]


# spec: ORG-CATALOGUE-R041.5
def test_the_joining_and_leaving_cases(tmp_path):
    check_joining_and_leaving(tmp_path)


# spec: ORG-CATALOGUE-R041
def test_the_operator_cases_are_in_the_register(tmp_path):
    for row in ("R041.2", "R041.3", "R041.4"):
        check_case_against_row(row, tmp_path)
    check_joining_and_leaving(tmp_path)


# spec: ORG-CATALOGUE-R041.2
def test_case_watch_and_stop_my_agents(tmp_path):
    check_case_against_row("R041.2", tmp_path)


# spec: ORG-CATALOGUE-R041.3
def test_case_code_and_review_from_the_phone(tmp_path):
    check_case_against_row("R041.3", tmp_path)


# spec: ORG-CATALOGUE-R041.4
def test_case_walk_through_my_ecosystem(tmp_path):
    check_case_against_row("R041.4", tmp_path)


# spec: ORG-CATALOGUE-R042
def test_the_master_graph_cases_are_in_the_register(tmp_path):
    check_group(tmp_path, "R042")


# spec: ORG-CATALOGUE-R042.1
def test_case_what_can_my_platform_do(tmp_path):
    check_case_against_row("R042.1", tmp_path)


# spec: ORG-CATALOGUE-R042.2
def test_case_which_tool_changes_an_invoice(tmp_path):
    check_case_against_row("R042.2", tmp_path)


# spec: ORG-CATALOGUE-R042.3
def test_case_which_systems_hold_people(tmp_path):
    check_case_against_row("R042.3", tmp_path)


# spec: ORG-CATALOGUE-R042.4
def test_case_who_can_restart_a_container(tmp_path):
    check_case_against_row("R042.4", tmp_path)


# spec: ORG-CATALOGUE-R042.5
def test_case_what_is_not_connected(tmp_path):
    check_case_against_row("R042.5", tmp_path)


# spec: ORG-CATALOGUE-R042.6
def test_case_from_an_album_to_its_files(tmp_path):
    check_case_against_row("R042.6", tmp_path)


# spec: ORG-CATALOGUE-R042.7
def test_case_which_tools_cost_or_delete(tmp_path):
    check_case_against_row("R042.7", tmp_path)


# spec: ORG-CATALOGUE-R042.8
def test_case_what_breaks_if_i_change_this(tmp_path):
    check_case_against_row("R042.8", tmp_path)


# spec: ORG-CATALOGUE-R042.9
def test_case_why_does_this_code_exist(tmp_path):
    check_case_against_row("R042.9", tmp_path)


# spec: ORG-CATALOGUE-R042.10
def test_case_what_did_agents_do_with_this_system(tmp_path):
    check_case_against_row("R042.10", tmp_path)


# spec: ORG-CATALOGUE-R042.11
def test_case_where_is_this_tool_written(tmp_path):
    check_case_against_row("R042.11", tmp_path)


# spec: ORG-CATALOGUE-R042.12
def test_case_issues_about_the_last_release(tmp_path):
    check_case_against_row("R042.12", tmp_path)


# spec: ORG-CATALOGUE-R042.13
def test_case_which_change_raised_this_alert(tmp_path):
    check_case_against_row("R042.13", tmp_path)


# spec: ORG-CATALOGUE-R042.14
def test_case_missing_from_my_library(tmp_path):
    check_case_against_row("R042.14", tmp_path)


# spec: ORG-CATALOGUE-R042.15
def test_case_everything_about_this_customer(tmp_path):
    check_case_against_row("R042.15", tmp_path)


# spec: ORG-CATALOGUE-R042.16
def test_case_everything_about_this_host(tmp_path):
    check_case_against_row("R042.16", tmp_path)


# spec: ORG-CATALOGUE-R042.17
def test_case_explain_this_part_of_the_code(tmp_path):
    check_case_against_row("R042.17", tmp_path)


# spec: ORG-CATALOGUE-R042.18
def test_case_how_are_these_two_parts_linked(tmp_path):
    check_case_against_row("R042.18", tmp_path)


# spec: ORG-CATALOGUE-R042.19
def test_case_join_my_databases_without_copying(tmp_path):
    check_case_against_row("R042.19", tmp_path)


# spec: ORG-CATALOGUE-R042.20
def test_case_what_can_i_ask_about(tmp_path):
    check_case_against_row("R042.20", tmp_path)


# spec: ORG-CATALOGUE-R042.21
def test_case_same_answer_everywhere(tmp_path):
    check_case_against_row("R042.21", tmp_path)


def test_no_approval_rests_on_a_row_id_alone():
    """A quoted rule must say something; a row id does not state an approval."""
    bare = [
        f"{case_id}: {approval['step']}: {rule['quote']}"
        for case_id, case in CASES.items()
        for approval in case["approvals"]
        for rule in approval["rules"]
        if re.fullmatch(r"`?[A-Z][A-Z0-9-]*-R[0-9.]+`?", rule["quote"])
    ]
    assert not bare, bare
