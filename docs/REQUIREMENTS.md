# Requirements, risks, tests

Every requirement has a reason (what goes wrong without it), tests that run on every change, and evidence from real recordings.
A test makes sure that every test named here exists. "Q" numbers are questions in [RESULTS.md](RESULTS.md).

| | requirement | what goes wrong without it | tests | evidence |
|---|---|---|---|---|
| R1 | Two recordings are aligned without trusting their time stamps. | Wrong start times stay in the data. | `test_start_drift_and_jumps`, `test_nothing_is_wrong` | Q1, Q2, Q4 |
| R2 | Jumps of a clock are found, placed and removed. | Half a night is shifted, and nobody sees it. | `test_start_drift_and_jumps`, `test_a_silent_reference`, `test_fewest_lines`, `test_a_clock_jump_shows_in_the_pulse` | Q1 (also with the pulse), Q2 |
| R3 | Recordings that do not belong together are refused. | Signals of one person get the sleep stages of another. | `test_another_night_is_refused`, `test_no_signal_is_refused` | Q3 |
| R4 | A wrong sampling rate in a header is found and corrected. | All frequencies are wrong by some percent. | `test_wrong_sampling_rate_in_the_header`, `test_four_devices` | Q2, Q4 |
| R5 | Left and right are checked. They are never exchanged without an answer of the site. | A model learns the wrong side of the head. | `test_which_device_has_the_sides_exchanged` | Q5 |
| R6 | A file with a name or a birth date is stopped, and the message does not repeat it. | Private data spread through mails and copies. | `test_a_message_never_repeats_a_name`, `test_letters_are_for_people`, `test_no_name_is_written_into_the_header` | Q5 |
| R7 | Broken and missing files are reported, not skipped. | Nights disappear without a trace. | `test_a_broken_upload_is_noticed`, `test_missing_files`, `test_a_night_that_cannot_be_used_does_not_stop_the_study` | Q5 |
| R8 | Every channel gets a quality word for every 30 seconds, with a reason. | Noise is used for training. | `test_every_word`, `test_holes_count_as_silent_and_all_stages_are_good`, `test_one_electrode_without_contact_is_not_a_wrong_unit` | Q6 (criterion not met, see [findings](FINDINGS.md#bad-signals-that-the-headband-did-not-notice)) |
| R9 | Scores must have the agreed codes, cover the night, start at the right epoch and belong to this night. | Labels are wrong although every file looks fine. | `test_scores_that_start_at_the_wrong_moment`, `test_scores_of_another_night`, `test_the_direction_of_late_scores_is_right`, `test_compare_files` | Q5, Q9 |
| R10 | A final stage always comes from a human. | Errors of a program become the truth for the next program. | `test_a_second_look_never_invents_a_stage` | Q8 |
| R11 | Each kind of mistake that a site can make is found by its check, and good nights are quiet. | Sites stop reading messages, or never get the right one. | `test_every_mistake_is_found`, `test_a_good_night_has_no_message` | Q5 |
| R12 | Only nights that may be used are stored. | Stopped nights are used by accident. | `test_only_nights_that_may_be_used_are_stored`, `test_every_night_gets_the_right_answer` | |
| R13 | Every stored night can be traced to its original files, the code and the agreement. | Nobody can say where a number comes from. | `test_the_record_shows_where_everything_comes_from` | |
| R14 | The same input gives the same data set. | Results cannot be repeated. | `test_the_same_input_gives_the_same_data_set` | |
| R15 | The data set can be read by the algorithm team's own tools. | Everybody writes their own converter. | `test_round_trip`, `test_the_tables_follow_the_onda_schemas`, and [onda.jl](../tests/onda.jl) in Julia | |
| R16 | The document for the sites says exactly what the program checks. | Sites are asked for one thing and judged by another. | `test_the_document_names_every_check`, `test_the_transfer_specification_is_up_to_date` | |
| R17 | Statistics respect that nights of one person are alike, and rates are defined as in the literature. | Results look more certain than they are. | `test_intervals_keep_the_nights_of_a_person_together`, `test_agreement_rates_by_hand`, `test_measures_of_a_night` | Q10 |
| R18 | Experts who read a stage differently from the others are noticed early. | Two groups of labels, and a model that learns both. | `test_the_expert_with_another_rule_is_found`, `test_the_moved_file_is_found`, `test_agreement_by_hand` | Q9, [report](SCORING_REPORT.md) |
| R19 | Experts do not know whose night they score, and every task finds its night again. | Scores are influenced by what the expert expects, or belong to the wrong night. | `test_an_expert_cannot_see_whose_night_it_is`, `test_every_night_is_scored_and_the_work_is_spread_evenly`, `test_the_answers_find_their_nights_again` | |
| R20 | A correction can be used and checked without this program. | Nobody outside can use the result or find a mistake in it. | `test_the_clock_table_can_be_used_without_this_package` | [corrections](../corrections/) |
| R21 | The entry test for experts keeps careless ones out, but not the good ones. | Labels are wrong, or nobody is left to score. | `test_the_entry_test_lets_experts_in_and_keeps_guesses_out` | [report](SCORING_REPORT.md#is-the-entry-test-fair) |
| R22 | Data used to build the methods are never used for results. | The results are too good. | `test_design_and_test_do_not_share_people` | [plan](ANALYSIS_PLAN.md) |
