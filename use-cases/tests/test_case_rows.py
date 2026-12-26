"""Each written use case and its row in the spec say the same (ORG-CATALOGUE-R048)."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SPEC = (ROOT.parent / "specs/usecase-catalogue/requirements.md").read_text()
ROWS = {
    m[2]: line
    for line in SPEC.splitlines()
    if (
        m := re.match(r"\| `(ORG-CATALOGUE-R[\d.]+)` \|.*?[Cc]ase `([a-z0-9-]+)`", line)
    )
}
CASES = {
    case["id"]: case
    for path in sorted((ROOT / "data").glob("usecases*.json"))
    for case in json.loads(path.read_text()).get("use_cases", [])
}
OWN = [
    case for case, line in ROWS.items() if re.search(r"-R04[89]\.", line.split("|")[1])
]


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", text).replace("|", "/").strip()


# spec: ORG-CATALOGUE-R048
def test_every_written_case_has_one_row():
    assert set(CASES) == set(ROWS), set(CASES) ^ set(ROWS)
    named = re.findall(
        r"^\| `ORG-CATALOGUE-R[\d.]+` \|.*?[Cc]ase `([a-z0-9-]+)`", SPEC, re.MULTILINE
    )
    assert len(named) == len(set(named)), "two rows ask for one case"


# spec: ORG-CATALOGUE-R048.1
# spec: ORG-CATALOGUE-R048.2
# spec: ORG-CATALOGUE-R048.3
# spec: ORG-CATALOGUE-R048.4
# spec: ORG-CATALOGUE-R048.5
# spec: ORG-CATALOGUE-R048.6
# spec: ORG-CATALOGUE-R048.7
# spec: ORG-CATALOGUE-R048.8
# spec: ORG-CATALOGUE-R048.9
# spec: ORG-CATALOGUE-R048.10
# spec: ORG-CATALOGUE-R048.11
# spec: ORG-CATALOGUE-R048.12
# spec: ORG-CATALOGUE-R048.13
# spec: ORG-CATALOGUE-R048.14
# spec: ORG-CATALOGUE-R048.15
# spec: ORG-CATALOGUE-R048.16
# spec: ORG-CATALOGUE-R048.17
# spec: ORG-CATALOGUE-R048.18
# spec: ORG-CATALOGUE-R048.19
# spec: ORG-CATALOGUE-R048.20
# spec: ORG-CATALOGUE-R048.21
# spec: ORG-CATALOGUE-R048.22
# spec: ORG-CATALOGUE-R048.23
# spec: ORG-CATALOGUE-R048.24
# spec: ORG-CATALOGUE-R048.25
# spec: ORG-CATALOGUE-R048.26
# spec: ORG-CATALOGUE-R048.27
# spec: ORG-CATALOGUE-R048.28
# spec: ORG-CATALOGUE-R048.29
# spec: ORG-CATALOGUE-R048.30
# spec: ORG-CATALOGUE-R048.31
# spec: ORG-CATALOGUE-R048.32
# spec: ORG-CATALOGUE-R048.33
# spec: ORG-CATALOGUE-R048.34
# spec: ORG-CATALOGUE-R048.35
# spec: ORG-CATALOGUE-R048.36
# spec: ORG-CATALOGUE-R048.37
# spec: ORG-CATALOGUE-R048.38
# spec: ORG-CATALOGUE-R048.39
# spec: ORG-CATALOGUE-R048.40
# spec: ORG-CATALOGUE-R048.41
# spec: ORG-CATALOGUE-R048.42
# spec: ORG-CATALOGUE-R048.43
# spec: ORG-CATALOGUE-R048.44
# spec: ORG-CATALOGUE-R048.45
# spec: ORG-CATALOGUE-R048.46
# spec: ORG-CATALOGUE-R048.47
# spec: ORG-CATALOGUE-R048.48
# spec: ORG-CATALOGUE-R048.49
# spec: ORG-CATALOGUE-R048.50
# spec: ORG-CATALOGUE-R048.51
# spec: ORG-CATALOGUE-R048.52
# spec: ORG-CATALOGUE-R048.53
# spec: ORG-CATALOGUE-R048.54
# spec: ORG-CATALOGUE-R048.55
# spec: ORG-CATALOGUE-R048.56
# spec: ORG-CATALOGUE-R048.57
# spec: ORG-CATALOGUE-R048.58
# spec: ORG-CATALOGUE-R048.59
# spec: ORG-CATALOGUE-R048.60
# spec: ORG-CATALOGUE-R048.61
# spec: ORG-CATALOGUE-R048.62
# spec: ORG-CATALOGUE-R048.63
# spec: ORG-CATALOGUE-R048.64
# spec: ORG-CATALOGUE-R048.65
# spec: ORG-CATALOGUE-R048.66
# spec: ORG-CATALOGUE-R048.67
# spec: ORG-CATALOGUE-R048.68
# spec: ORG-CATALOGUE-R048.69
# spec: ORG-CATALOGUE-R048.70
# spec: ORG-CATALOGUE-R048.71
# spec: ORG-CATALOGUE-R048.72
# spec: ORG-CATALOGUE-R048.73
# spec: ORG-CATALOGUE-R048.74
# spec: ORG-CATALOGUE-R048.75
# spec: ORG-CATALOGUE-R048.76
# spec: ORG-CATALOGUE-R048.77
# spec: ORG-CATALOGUE-R048.78
# spec: ORG-CATALOGUE-R048.79
# spec: ORG-CATALOGUE-R048.80
# spec: ORG-CATALOGUE-R048.81
# spec: ORG-CATALOGUE-R048.82
# spec: ORG-CATALOGUE-R048.83
# spec: ORG-CATALOGUE-R048.84
# spec: ORG-CATALOGUE-R048.85
# spec: ORG-CATALOGUE-R048.86
# spec: ORG-CATALOGUE-R048.87
# spec: ORG-CATALOGUE-R048.88
# spec: ORG-CATALOGUE-R048.89
# spec: ORG-CATALOGUE-R048.90
# spec: ORG-CATALOGUE-R048.91
# spec: ORG-CATALOGUE-R048.92
# spec: ORG-CATALOGUE-R048.93
# spec: ORG-CATALOGUE-R048.94
# spec: ORG-CATALOGUE-R048.95
# spec: ORG-CATALOGUE-R048.96
# spec: ORG-CATALOGUE-R048.97
# spec: ORG-CATALOGUE-R048.98
# spec: ORG-CATALOGUE-R048.99
# spec: ORG-CATALOGUE-R048.100
# spec: ORG-CATALOGUE-R048.101
# spec: ORG-CATALOGUE-R048.102
# spec: ORG-CATALOGUE-R048.103
# spec: ORG-CATALOGUE-R048.104
# spec: ORG-CATALOGUE-R048.105
# spec: ORG-CATALOGUE-R048.106
# spec: ORG-CATALOGUE-R048.107
# spec: ORG-CATALOGUE-R048.108
# spec: ORG-CATALOGUE-R048.109
# spec: ORG-CATALOGUE-R048.110
# spec: ORG-CATALOGUE-R048.111
# spec: ORG-CATALOGUE-R048.112
# spec: ORG-CATALOGUE-R048.113
# spec: ORG-CATALOGUE-R048.114
# spec: ORG-CATALOGUE-R048.115
# spec: ORG-CATALOGUE-R048.116
# spec: ORG-CATALOGUE-R048.117
# spec: ORG-CATALOGUE-R048.118
# spec: ORG-CATALOGUE-R048.119
# spec: ORG-CATALOGUE-R048.120
# spec: ORG-CATALOGUE-R048.121
# spec: ORG-CATALOGUE-R048.122
# spec: ORG-CATALOGUE-R048.123
# spec: ORG-CATALOGUE-R048.124
# spec: ORG-CATALOGUE-R048.125
# spec: ORG-CATALOGUE-R048.126
# spec: ORG-CATALOGUE-R048.127
# spec: ORG-CATALOGUE-R048.128
# spec: ORG-CATALOGUE-R048.129
# spec: ORG-CATALOGUE-R048.130
# spec: ORG-CATALOGUE-R048.131
# spec: ORG-CATALOGUE-R048.132
# spec: ORG-CATALOGUE-R048.133
# spec: ORG-CATALOGUE-R048.134
# spec: ORG-CATALOGUE-R048.135
# spec: ORG-CATALOGUE-R048.136
# spec: ORG-CATALOGUE-R048.137
# spec: ORG-CATALOGUE-R048.138
# spec: ORG-CATALOGUE-R048.139
# spec: ORG-CATALOGUE-R048.140
# spec: ORG-CATALOGUE-R049.1
# spec: ORG-CATALOGUE-R049.2
# spec: ORG-CATALOGUE-R049.3
# spec: ORG-CATALOGUE-R049.4
# spec: ORG-CATALOGUE-R049.5
# spec: ORG-CATALOGUE-R049.6
# spec: ORG-CATALOGUE-R049.7
# spec: ORG-CATALOGUE-R049.8
# spec: ORG-CATALOGUE-R049.9
# spec: ORG-CATALOGUE-R049.10
# spec: ORG-CATALOGUE-R049.11
# spec: ORG-CATALOGUE-R049.12
# spec: ORG-CATALOGUE-R049.13
# spec: ORG-CATALOGUE-R049.14
# spec: ORG-CATALOGUE-R049.15
# spec: ORG-CATALOGUE-R049.16
# spec: ORG-CATALOGUE-R049.17
# spec: ORG-CATALOGUE-R049.18
# spec: ORG-CATALOGUE-R049.19
# spec: ORG-CATALOGUE-R049.20
# spec: ORG-CATALOGUE-R049.21
# spec: ORG-CATALOGUE-R049.22
# spec: ORG-CATALOGUE-R049.23
# spec: ORG-CATALOGUE-R049.24
# spec: ORG-CATALOGUE-R049.25
# spec: ORG-CATALOGUE-R049.26
# spec: ORG-CATALOGUE-R049.27
# spec: ORG-CATALOGUE-R049.28
# spec: ORG-CATALOGUE-R049.29
@pytest.mark.parametrize("case_id", OWN)
def test_each_case_equals_its_row(case_id):
    line, case = ROWS[case_id], CASES[case_id]
    assert f'Question: "{plain(case["question"])}" Steps:' in line
    steps = re.split(r"\(\d+\) ", re.search(r"Steps: (.*) Approvals:", line)[1])[1:]
    assert len(steps) == len(case["steps"])
    approved = {a["step"] for a in case.get("approvals", [])}
    for text, step in zip(steps, case["steps"], strict=True):
        assert text.startswith(plain(step["label"]).rstrip(".")), text
        assert not step.get("tool") or f"with `{step['tool']}`" in text, text
        assert ("(approval)" in text) == (step["id"] in approved), text
