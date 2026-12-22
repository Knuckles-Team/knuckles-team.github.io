# ORG-CATALOGUE — Quickstart

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Scenario for ORG-CATALOGUE-R007

1. Fetch the sources: `python3 use-cases/tools/fetch_sources.py --all --out SOURCES`.
2. Dump the operations of the release and of main with `use-cases/tools/dump_operations.py`.
3. Build: `python3 use-cases/tools/build.py --sources SOURCES --out OUT`.
4. Open `OUT/index.html`: the index offers who and what, search and featured examples.
5. Open one use case: the question, the example answer, the flow, the agents and the approvals follow in order.

Test command: `python3 -m pytest -q use-cases/tests/test_page_browser.py::test_detail_sections_come_in_order`.

## See what has no use case yet (`ORG-CATALOGUE-R023`, `ORG-CATALOGUE-R025`)

Run the build on the fetched trees and open `catalogue/coverage.json`. Expected: it lists the required use cases with their rows, the connectors with their draft counts, and each agent and tool group with no case.
