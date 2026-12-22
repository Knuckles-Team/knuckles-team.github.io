# Register seam: scion-sdk

Consumer: root-site ORG-CATALOGUE-R037.5
Consumer: root-site ORG-CATALOGUE-R037.3
Consumer: root-site ORG-CATALOGUE-R040.4
Consumer: root-site ORG-CATALOGUE-R021
Consumer: root-site ORG-CATALOGUE-R022
Consumer: root-site ORG-CATALOGUE-R037.3
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R650.1.2
Consumer: root-site ORG-CATALOGUE-R037.2
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R960
Consumer: root-site ORG-CATALOGUE-R030.1
Provider: scion-sdk SCION-CONNECTOR-CONTROL-R960
Consumer: root-site ORG-CATALOGUE-R030.3
Consumer: root-site ORG-CATALOGUE-R037.3
Consumer: root-site ORG-CATALOGUE-R040.4
Consumer: root-site ORG-CATALOGUE-R023
Consumer: root-site ORG-CATALOGUE-R034.1

## Wire shape

The catalogue reads two files of each connector's newest released wheel: `<package>/prompts/derived/_use_cases.json` with the drafts and `<package>/prompts/derived/_coverage.json` with tools, groups, agents and the acting agent. The derived prompts are beside them. No repository commits any of them. A step takes its kind from the served effect of its tool.

## Refusal codes

`WHEEL_DIGEST`, `DRAFTS_UNREADABLE`, `TOOL_KIND`, `EFFECT_UNDECLARED` and `PLANNED_ROW`.

## Authoritative types

The provider rows own the types. The catalogue holds no copy; it checks the names against the fetched trees.

## Test vectors

`use-cases/tests/test_register.py::test_a_case_with_a_planned_part_is_planned_until_the_part_is_on_main` (planned) and one test per case in the same file.
