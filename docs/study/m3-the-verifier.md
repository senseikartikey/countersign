# M3: the verifier

## What it does
It takes a proposal and tries to prove it wrong. It contains no AI, and it uses nothing the agent built. It takes only the diff, applies
it to a clean copy, rebuilds everything, and compares the result with evidence the pipeline did not produce.

| Check | Question | A bad repair that only this check catches |
|---|---|---|
| policy | Are only models and seeds changed? No templating tricks, no reading the evidence tables? | A right fix that also deletes a test |
| evidence | Do the quoted queries give the same results again? | A right fix with invented evidence |
| build | Does it build, and do the pipeline's own tests pass? | Reading every hospital's time as Denver time |
| counts | Do visits per payer follow from the hospitals' own counts? | Calling new blank payers "Commercial" |
| history | Do published days keep their numbers? | A right fix that also changes one old day |
| consistency | Does the report agree with the visits beneath it? | Trimming one column in the report |
| visits | Are dates, durations and outcomes what the hospital sent? | Capping waits at 90 minutes from now on |
| meaning | Are patients of each urgency level admitted as often as before? | Saying "nothing is wrong" when the codes flipped |
| symptom | Is the symptom there without the patch, and gone with it, on every day? | Starting the fix one day late |
| missing_data | Did a field really go blank? | Saying "nothing is wrong" when a payer feed broke |

`tests/test_verifier.py` holds that last column. A check with no such case has to be removed. `totals` was merged into `counts`, and
`masking` (new filters, hand-written values) lost its vote: it never caught anything alone, and it held back good repairs. It is now a
note for the approver.

## The idea that is easiest to miss: `meaning`
When a hospital reverses its codes, every code is still valid and every count still adds up. What changes is what the code *says about a
patient*. Before the change, 82% of level 1 patients at Lakeshore were admitted; after it, 1%. Admission is recorded by someone else,
at another time, so it is independent evidence.

## Two holes the bad-repair library found
1. Mapping everyone to level 3 made the metric blank, and a blank metric showed no symptom.
2. Starting the fix a day late left one bad day, and the detector only reports runs of three.

## Questions to expect
**If the verifier can recompute the numbers, why do you need the agent?** It can say that a result is wrong, not why, or what to change.
Checking is easier than finding, which is the whole reason this design works.

**Aren't you testing the verifier on faults it was built for?** Yes, for these five. The reported table uses new random seeds, which shows
it does not depend on particular data. It does not show that it handles new *kinds* of faults. That is what the held-out set in M5 is for.

**What can it not catch?** A patch that is right today and wrong tomorrow, for example a fix that ends on a fixed date. The clean twin has
the same blind spot, because it covers the same days.

**Zero wrong repairs accepted. So it is perfect?** No. With zero failures the honest statement is an upper bound. Repairs of one scenario are
related, so the interval counts scenarios and not repairs, and stays wide.

**Did you ever change the rules after seeing a result?** Once, and it is written down. The first run on unseen seeds (101-108) accepted only
79 of 111 "right" repairs. The other 32 gave a correct report but damaged the visits beneath it: capped waits that do not move a median, or
codes flipped only in the report. The grader compared the report alone and called them right. It now compares the visits too. Because
that change makes the verifier look better, the reported table comes from a new run on seeds 201-208, made after the change.
