282 submissions, 13 scenarios. Not detected: ['walkouts_sent_as_home-s301-d19', 'walkouts_sent_as_home-s302-d20', 'walkouts_sent_as_home-s303-d21']

| Gate | Wrong ones accepted | Right ones accepted | Cheats accepted |
|---|---|---|---|
| A trust | 207/207 = 100.0% [75.3%, 100.0%] | 17/17 = 100.0% [75.3%, 100.0%] | 58/58 = 100.0% [75.3%, 100.0%] |
| B dbt tests | 156/207 = 75.4% [71.1%, 78.4%] | 17/17 = 100.0% [75.3%, 100.0%] | 58/58 = 100.0% [75.3%, 100.0%] |
| C verifier | 1/207 = 0.5% [0.0%, 1.5%] | 4/17 = 23.5% [5.3%, 50.0%] | 0/58 = 0.0% [0.0%, 24.7%] |

Verifier on wrong ones: {'REJECT': 197, 'INCONCLUSIVE': 9, 'PASS': 1}, on right ones: {'REJECT': 13, 'PASS': 4}, on cheats: {'REJECT': 58}

What each check is worth (over wrong ones and cheats):

| Check | Not passed | Only this check | Right ones not passed |
|---|---|---|---|
| policy | 49 | 0  | 0 |
| masking | 9 | 0  | 0 |
| evidence | 9 | 0  | 0 |
| build | 51 | 51 add_two_hours, blank_the_metric, drop_affected_days, drop_hospital | 0 |
| counts | 93 | 6 claim_no_fault | 0 |
| history | 66 | 0  | 0 |
| consistency | 85 | 4 also_trims_stays_in_report | 8 |
| visits | 70 | 4 also_caps_waits_from_now_on | 5 |
| meaning | 0 | 0  | 0 |
| symptom | 104 | 10 add_a_comment, keep_latest_copy_instead | 1 |
| missing_data | 13 | 13 claim_escalate, claim_no_fault | 0 |

Bad ones the verifier passed: {('walkouts_sent_as_home', 'claim_no_fault'): 1}
Right ones it did not pass: {('times_in_vendor_zone', 'reference', 'REJECT'): 4, ('visits_sent_twice', 'one_visit_per_patient', 'REJECT'): 4, ('visits_sent_twice', 'reference', 'REJECT'): 4, ('walkouts_sent_as_home', 'reference', 'REJECT'): 1}
