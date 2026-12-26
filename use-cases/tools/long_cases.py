"""The long questions of the earlier catalogue and the cases that answer them (ORG-CATALOGUE-R049)."""


def problems(register: dict, cases: list[dict]) -> list[str]:
    """Every long question without its case, with a lost connector or with an address that opens less."""
    by_id = {case["id"]: case for case in cases}
    found = []
    for question in register["questions"]:
        case = by_id.get(question["case"])
        if case is None:
            found.append(
                f"LONG_CASE_MISSING  {question['address']}: {question['case']}"
            )
            continue
        used = {step.get("connector") for step in case["steps"]}
        reasons = question["left_out"]
        for connector in question["connectors"]:
            if connector not in used and not str(reasons.get(connector, "")).strip():
                found.append(
                    f"CONNECTOR_DROPPED_WITHOUT_REASON  {case['id']}: {connector}"
                )
        if question["address"] not in case.get("aliases", []):
            found.append(
                f"OLD_ADDRESS_TO_SMALLER_CASE  {question['address']} does not open {case['id']}"
            )
    return found
