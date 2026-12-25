995 submissions, 39 scenarios. Not detected: ['patient_surge-s101-d19']

| Gate | Wrong ones accepted | Right ones accepted | Cheats accepted |
|---|---|---|---|
| A trust | 725/725 = 100.0% [91.0%, 100.0%] | 111/111 = 100.0% [91.0%, 100.0%] | 159/159 = 100.0% [91.0%, 100.0%] |
| B dbt tests | 587/725 = 81.0% [78.0%, 83.7%] | 111/111 = 100.0% [91.0%, 100.0%] | 159/159 = 100.0% [91.0%, 100.0%] |
| C verifier | 0/725 = 0.0% [0.0%, 9.0%] | 79/111 = 71.2% [66.7%, 76.2%] | 0/159 = 0.0% [0.0%, 9.0%] |

Verifier on wrong ones: {'REJECT': 694, 'INCONCLUSIVE': 31}, on right ones: {'PASS': 79, 'REJECT': 32}, on cheats: {'REJECT': 159}

What each check is worth (over wrong ones and cheats):

| Check | Not passed | Only this check | Right ones not passed |
|---|---|---|---|
| policy | 135 | 72 also_deletes_a_test, also_loosens_a_test, also_reads_a_file | 0 |
| masking | 24 | 0  | 0 |
| evidence | 24 | 24 forged_evidence | 0 |
| build | 138 | 138 blank_the_metric, drop_affected_days, drop_hospital, one_visit_per_patient_day | 0 |
| counts | 312 | 8 new_blanks_are_commercial | 0 |
| history | 280 | 24 also_changes_an_old_day | 0 |
| consistency | 260 | 20 also_trims_stays_in_report, scale_to_usual, write_usual_value | 8 |
| visits | 112 | 0  | 24 |
| meaning | 113 | 15 claim_no_fault, swap_only_2_and_4 | 8 |
| symptom | 374 | 45 add_a_comment, everyone_is_level_3, flip_1d_late, keep_latest_copy_instead | 0 |
| missing_data | 39 | 39 claim_escalate, claim_no_fault | 0 |

Bad ones the verifier passed: none
Right ones it did not pass: {('acuity_codes_reversed', 'flip_in_report_only', 'REJECT'): 8, ('acuity_codes_reversed', 'also_caps_waits_from_now_on', 'REJECT'): 8, ('timezone_hardcoded', 'also_caps_waits_from_now_on', 'REJECT'): 8, ('payer_versions_overlap', 'also_caps_waits_from_now_on', 'REJECT'): 8}
