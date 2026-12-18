# ORG-CATALOGUE — Test specification

Governing spec: [spec.md](spec.md).

## Row test entries

- `ORG-CATALOGUE-R001`: `use-cases/tests/test_verify.py::test_graph_rules_reject_cycles_and_unapproved_acts` — Use cases are checked data, not prose.
- `ORG-CATALOGUE-R002`: `use-cases/tests/test_verify.py::test_invented_names_are_rejected` — Every named connector, tool, agent, record class and engine feature is real.
- `ORG-CATALOGUE-R003`: `use-cases/tests/test_verify.py::test_joins_need_a_shared_core_class` — Joins are one of three proven kinds.
- `ORG-CATALOGUE-R004`: `use-cases/tests/test_verify.py::test_availability_is_the_weakest_step`, `use-cases/tests/test_verify.py::test_an_operation_only_on_main_needs_the_next_release_and_cannot_claim_more`, `use-cases/tests/test_verify.py::test_an_operation_in_neither_dump_is_refused_and_a_missing_dump_is_named` — Availability is computed, never written.
- `ORG-CATALOGUE-R005`: `use-cases/tests/test_verify.py::test_an_unquoted_approval_rule_is_rejected` — Approval rules are quoted from where they are written.
- `ORG-CATALOGUE-R006`: `use-cases/tests/test_build.py::test_the_build_is_one_file_and_refuses_violations` — The page builds into one self-contained file and keeps the old anchors.
- `ORG-CATALOGUE-R007`: `use-cases/tests/test_page_browser.py::test_detail_sections_come_in_order` — The index and the detail page explain themselves to a stranger.
- `ORG-CATALOGUE-R008`: `use-cases/tests/test_page_browser.py::test_wires_match_dependencies_and_layout_holds` — The flow is drawn as the true dependency graph.
- `ORG-CATALOGUE-R009`: `use-cases/tests/test_build.py::test_the_build_is_one_file_and_refuses_violations`, `tests/test_use_case_publication.py::test_the_use_case_build_runs_before_the_site_is_published` — The build stops on a violation.
- `ORG-CATALOGUE-R010`: `use-cases/tests/test_page_browser.py::test_standing_jobs_are_listed_beside_questions` — Use cases are not only questions.
- `ORG-CATALOGUE-R011`: `use-cases/tests/test_build.py::test_the_agents_directory_comes_from_the_prompts` — The agents directory is generated from the shipped prompts.
- `ORG-CATALOGUE-R012`: `use-cases/tests/test_verify.py::test_data_files_merge_and_conflicts_fail` — The data splits into files and the index scales.
- `ORG-CATALOGUE-R013`: `use-cases/tests/test_verify.py::test_an_agent_must_list_the_tool_of_its_step` — Every step is something that can really run, and the page says only what is enforced.
- `ORG-CATALOGUE-R014`: `use-cases/tests/test_verify.py::test_an_operation_step_is_checked_against_the_served_operations` — A step can be a served arbora operation, and "after your yes" is its own edge.
- `ORG-CATALOGUE-R015`: `use-cases/tests/test_build.py::test_the_build_publishes_one_versioned_catalogue` — The page publishes one versioned catalogue and its schema.
- `ORG-CATALOGUE-R016`: `use-cases/tests/test_verify.py::test_an_owner_case_names_the_core_use_case_it_serves` — Core use cases are mapped; `use-cases/tests/test_verify.py::test_a_door_step_needs_a_test_in_arbora` — door steps need a test.
- `ORG-CATALOGUE-R017`: `use-cases/tests/test_verify.py::test_the_meet_of_every_pair_of_availabilities_is_the_weaker` — the three-by-three meet table holds; `::test_a_record_with_a_stored_availability_is_refused` and `::test_a_missing_part_is_a_refusal_not_a_value` — availability is derived only.
- `ORG-CATALOGUE-R018`: `use-cases/tests/test_verify.py::test_asks_follows_the_declared_effect_of_each_step` — the flag equals the declared effect class for every step; `::test_a_record_with_a_hand_set_asks_is_refused` — ASKS_STORED; `::test_a_step_with_no_declared_effect_is_refused` — EFFECT_UNDECLARED; `::test_a_guardrail_that_asks_where_the_effect_does_not_is_refused` — ASKS_EFFECT_DISAGREE.

## Failure modes

| Row | Invalid input | Missing dependency | Concurrency or race | Partial failure | Retry and idempotency | Timeout or limit | Authz boundary | Upgrade, migration, rollback |
|---|---|---|---|---|---|---|---|---|
| `ORG-CATALOGUE-R017` | ORG-CATALOGUE-R017 (a record that stores an availability is refused AVAILABILITY_STORED) | ORG-CATALOGUE-R004 (a missing operations dump is refused by name) | n/a: the build reads fixed trees once | n/a: the build writes the catalogue once after every check | ORG-CATALOGUE-R017 (the same trees give the same availability) | n/a: a read of local trees | n/a: no principal is served | n/a: no stored state |
| `ORG-CATALOGUE-R018` | ORG-CATALOGUE-R018 (a record that holds an asks field is refused ASKS_STORED) | ORG-CATALOGUE-R018 (a step with no declared effect is refused EFFECT_UNDECLARED) | n/a: the build reads fixed trees once | n/a: the build writes the catalogue once after every check | ORG-CATALOGUE-R018 (the same declarations give the same flag) | n/a: a read of local trees | n/a: no principal is served | n/a: no stored state |
