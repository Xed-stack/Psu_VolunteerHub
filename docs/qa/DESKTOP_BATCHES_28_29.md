# Desktop handoffs and verified report values

One complete 1366 × 768 Chromium walkthrough reached 66 checkpoints with synthetic data. No checkpoint exceeded the viewport width. An earlier run stopped at reporting when the test harness tried to create a second page in a single-page browser context. The completed run used an isolated page for that check.

| Role | Action clicks, 27 → 29 | Characters, 27 → 29 | Scroll to reveal click targets, 27 → 29 |
| --- | ---: | ---: | ---: |
| Coordinator | 18 → 18 | 30 → 30 | 0 → 0 px |
| Director | 5 → 5 | 0 → 0 | 0 → 0 px |
| Volunteer | 3 → 3 | 0 → 0 | 0 → 0 px |

The [action log](DESKTOP_BATCHES_28_29.csv) matched batch 27 by role, stage, control and input length. Clicks include checkboxes. The scroll gap measures the minimum movement needed to reveal each measured click target before the automation centers it. The Coordinator entered two digits for encounters and 28 characters for a more specific service description. The verified text did not supply that detail.

## Additional observations

| Role | Dropdowns | Files supplied | Link clicks | Document loads | Automated vertical travel |
| --- | ---: | ---: | ---: | ---: | ---: |
| Coordinator | 1 | 4 | 2 | 23 | 32,465 px |
| Director | 1 | 2 | 0 | 13 | 12,069 px |
| Volunteer | 0 | 0 | 2 | 11 | 1,255 px |

Link clicks can overlap action clicks. File counts include batch uploads. The script opened some stages directly. Document loads include those jumps and reloads. Travel sums observed changes in window scroll position, including focus probes, anchor jumps and automated centering. These figures cannot establish human scrolling or navigation savings. Batch 27 had no equivalent travel baseline.

## Checks

- The full route included one explicit Director confirmation, publication, registration with consent, attendance, all five internal forms, quarterly reporting, return, correction, resubmission and ZIP verification.
- The publication screen offered registration management. The Volunteer registration screen showed My activities, details and calendar download together.
- A separate two-campus check opened another endorsed masterlist from the confirmed record without changing its status or creating approval evidence.
- API tests simulated conflicting verified beneficiary counts for individual and batch verification. An isolated browser response supplied two alternatives. The field started blank, selecting one attached its source, and typing a replacement cleared that source. The main route used the original files.
- Eight focused test cases passed, including a repeat check of the role-specific redirect. The preview test now controls the clock immediately before and at the scheduled start. TypeScript, the production build and Git whitespace checks passed.

Other browsers and mobile were outside this desktop check.
