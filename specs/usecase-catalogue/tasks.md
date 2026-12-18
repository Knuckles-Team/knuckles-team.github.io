# ORG-CATALOGUE — Implementation tasks

Governing spec: [spec.md](spec.md). Design: [plan.md](plan.md). Rows: [requirements.md](requirements.md).

- [ ] T001 [US1] ORG-CATALOGUE-R001 Use cases are checked data, not prose. Bound to use-cases/tests/test_verify.py::test_graph_rules_reject_cycles_and_unapproved_acts.
- [ ] T002 [US1] ORG-CATALOGUE-R002 Every named connector, tool, agent, record class and engine feature is real. Bound to use-cases/tests/test_verify.py::test_invented_names_are_rejected.
- [ ] T003 [US1] ORG-CATALOGUE-R003 Joins are one of three proven kinds. Bound to use-cases/tests/test_verify.py::test_joins_need_a_shared_core_class.
- [ ] T004 [US1] ORG-CATALOGUE-R004 Availability is computed, never written. Bound to use-cases/tests/test_verify.py::test_availability_is_the_weakest_step, use-cases/tests/test_verify.py::test_an_operation_only_on_main_needs_the_next_release_and_cannot_claim_more and use-cases/tests/test_verify.py::test_an_operation_in_neither_dump_is_refused_and_a_missing_dump_is_named.
- [ ] T005 [US1] ORG-CATALOGUE-R005 Approval rules are quoted from where they are written. Bound to use-cases/tests/test_verify.py::test_an_unquoted_approval_rule_is_rejected.
- [ ] T006 [US1] ORG-CATALOGUE-R006 The page builds into one self-contained file and keeps the old anchors. Bound to use-cases/tests/test_build.py::test_the_build_is_one_file_and_refuses_violations.
- [ ] T007 [US1] ORG-CATALOGUE-R007 The index and the detail page explain themselves to a stranger. Bound to use-cases/tests/test_page_browser.py::test_detail_sections_come_in_order.
- [ ] T008 [US1] ORG-CATALOGUE-R008 The flow is drawn as the true dependency graph. Bound to use-cases/tests/test_page_browser.py::test_wires_match_dependencies_and_layout_holds.
- [ ] T009 [US1] ORG-CATALOGUE-R009 The publication builds from fetched sources and stops on violation. Bound to use-cases/tests/test_build.py::test_the_build_is_one_file_and_refuses_violations and tests/test_use_case_publication.py::test_the_use_case_build_runs_before_the_site_is_published.
- [ ] T010 [US1] ORG-CATALOGUE-R010 Standing jobs are listed beside questions. Bound to use-cases/tests/test_page_browser.py::test_standing_jobs_are_listed_beside_questions.
- [ ] T011 [US1] ORG-CATALOGUE-R011 The agents directory is generated from the shipped prompts. Bound to use-cases/tests/test_build.py::test_the_agents_directory_comes_from_the_prompts.
- [ ] T012 [US1] ORG-CATALOGUE-R012 The data splits into files and the index scales. Bound to use-cases/tests/test_verify.py::test_data_files_merge_and_conflicts_fail.
- [ ] T013 [US1] ORG-CATALOGUE-R013 Every step is something that can really run, and the page says only what is enforced. Bound to use-cases/tests/test_verify.py::test_an_agent_must_list_the_tool_of_its_step.
- [ ] T014 [US1] ORG-CATALOGUE-R014 A step can be a served arbora operation, and "after your yes" is its own edge. Bound to use-cases/tests/test_verify.py::test_an_operation_step_is_checked_against_the_served_operations.
- [ ] T015 [US1] ORG-CATALOGUE-R015 The build publishes the use cases as one versioned catalogue document and its JSON Schema. Bound to use-cases/tests/test_build.py::test_the_build_publishes_one_versioned_catalogue.
- [ ] T016 [US1] ORG-CATALOGUE-R016 Each core case names the core use case it serves, and a step can be one of arbora's standard door lists. Bound to use-cases/tests/test_verify.py::test_an_owner_case_names_the_core_use_case_it_serves.
- [ ] T017 [US1] ORG-CATALOGUE-R017 Availability is one closed three-value ordering with one meet function, and the source data stores none. Bound to use-cases/tests/test_verify.py::test_the_meet_of_every_pair_of_availabilities_is_the_weaker
- [ ] T018 [US1] ORG-CATALOGUE-R018 Whether a step asks a person is computed from the declared effect of its operation or tool, never set by hand. Bound to use-cases/tests/test_verify.py::test_asks_follows_the_declared_effect_of_each_step
- [ ] T019 [US1] ORG-CATALOGUE-R019 An older case reads as one concrete scenario. Bound to use-cases/tests/test_scenarios.py::test_each_older_case_is_a_scenario_with_a_role_a_situation_and_a_prompt.
- [ ] T020 [US1] ORG-CATALOGUE-R020 Every old `#uc-q<N>` address opens a case. Bound to use-cases/tests/test_scenarios.py::test_every_old_address_opens_one_case_and_none_is_left_over.
