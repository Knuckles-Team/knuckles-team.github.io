# Registered workflows seam

Provider: arbora ARBORA-FLEET-R099
Consumer: root-site ORG-CATALOGUE-R051
Consumer: root-site ORG-CATALOGUE-R052


## Wire shape

- Arbora serves each use case as the prompt `usecase/<id>` and as a registered workflow of the same name. The id is the id of the case in the published catalogue.
- The workflow document holds for each case its steps, the dependencies of each step, and the rounds for a number of agents that may work at the same time.
- Where a case has run, the document also holds the start and the end of each agent of its last run. It holds no answer and no data of a person.

## Refusal codes

- A published graph that differs from the registered workflow fails the build with `WORKFLOW_GRAPH_DIFFERS`.

## Owner rows

- ORG-CATALOGUE-R051 names the prompt and the workflow on the page of the case.
- ORG-CATALOGUE-R052 draws the picture from the workflow document.

## Authoritative types

- A step is `{id, after}`; `after` lists the ids of the steps whose results it needs.
- A round is a list of step ids. No step stands in a round before the steps it needs.
- The authority is the workflow that is registered in the engine; the page calculates no second graph once the document is served.

## Test vectors

- `use-cases/tests/test_long_cases.py::test_a_case_names_its_prompt_and_its_workflow` (planned) reads the names on the page of a case.
- `use-cases/tests/test_long_cases.py::test_the_picture_equals_the_registered_workflow` (planned) compares the picture with a workflow document, and with one that differs in one dependency.
