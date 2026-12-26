"""Each use case is tracked to the specs of its parts (ORG-CATALOGUE-R050)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import rows_of_parts as trace


class _Tree:
    def __init__(self, root):
        self.root = root


class _Sources:
    def __init__(self, root):
        self.main = _Tree(root)

    def repo(self, _name):
        return self


CASE = {
    "id": "a-case",
    "steps": [
        {"id": "a", "connector": "x-mcp", "tool": "x_list_things", "label": "List"},
        {"id": "b", "connector": "x-mcp", "tool": "x_get_thing", "label": "Get"},
        {"id": "c", "label": "Later", "planned": {"repo": "medulla", "row": "M-R001"}},
        {"id": "d", "label": "Think"},
    ],
}
OWN = "| `ORG-CATALOGUE-R900` | **A case.** Case `a-case`. | t |"


# spec: ORG-CATALOGUE-R050
def test_each_part_of_a_case_links_a_row_of_its_owner_and_back(tmp_path):
    spec = tmp_path / "specs/things/requirements.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("| `CONN-X-R001` | `x_list_things` lists. | t |\n")
    document = trace.trace([CASE], _Sources(tmp_path), OWN)
    entry = document["cases"]["a-case"]
    assert entry["row"] == "ORG-CATALOGUE-R900"
    assert [[r["row"] for r in p["rows"]] for p in entry["parts"]] == [
        ["CONN-X-R001"],
        [],
        ["M-R001"],
    ]
    assert trace.gaps(document) == [("x-mcp", "x_get_thing")]
    shown = [{"id": "a-case"}]
    trace.add_links(shown, document, lambda repo, row: f"{repo}/{row}")
    assert shown[0]["parts"][0]["rows"][0]["url"].endswith(
        "/x-mcp/blob/main/specs/things/requirements.md"
    )
    assert shown[0]["parts"][2]["rows"][0]["url"] == "medulla/M-R001"
