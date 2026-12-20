# Director review queue and Volunteer schedules

One Chromium walkthrough at 1366 × 768 completed all 66 checkpoints with synthetic data and no horizontal page overflow. The [action log](DESKTOP_BATCHES_24_25.csv) matches the [batch 23 walkthrough](DESKTOP_BATCHES_22_23.md) sequence.

| Role | Action clicks | Typed characters | Offscreen click targets | Combined vertical gap |
| --- | ---: | ---: | ---: | ---: |
| Coordinator | 18 → 18 | 30 → 30 | 1 → 0 | 856 → 0 px |
| Director | 5 → 5 | 0 → 0 | 0 → 0 | 0 → 0 px |
| Volunteer | 3 → 3 | 0 → 0 | 0 → 0 | 0 → 0 px |

The Coordinator difference confirms the focus fix made after the batch 23 walkthrough. It was already visible in that batch’s focused retest. Clicks include checkboxes and exclude navigation between stages, dropdowns, file pickers, optional downloads and setup. Each gap measures the minimum vertical distance to reveal a click target before automation scrolls. Reading, scrolling between inputs and actual wheel travel are outside this measure.

The full route included one masterlist confirmation, publication, explicit consent, attendance, five internal forms, quarterly reporting, correction and resubmission, external endorsement and ZIP integrity. The Director had one pending report, so no next-report navigation was needed.

Separate desktop checks covered three pending reports. Recorded evidence findings prefilled editable remarks, an edited note survived reload, and returning the first report opened the next without a navigation click. Clearing the option for the second return kept its saved decision onscreen. One report remained pending.

A confirmed overlapping registration displayed an advisory before joining. Consent stayed unchecked. The optional calendar file downloaded from registration details with 09:00–11:00 Philippine time encoded as 01:00–03:00 UTC. Calendar imports and subsequent schedule changes were outside this check. Downloads are snapshots.

Seven targeted tests, TypeScript, the production build and Git whitespace checks passed. Coverage included back-to-back schedules, withdrawals, private download access, return retries, queue filters and single confirmation. Other browsers and mobile were outside this run.
