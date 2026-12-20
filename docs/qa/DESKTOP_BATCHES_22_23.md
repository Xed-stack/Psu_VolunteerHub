# Five-year recommendations and evidence-assisted corrections

One 1366 × 768 Chromium walkthrough with synthetic data reached the final dashboards. All 66 checkpoints fit the page width. The [action log](DESKTOP_BATCHES_22_23.csv) follows [batch 21](DESKTOP_BATCHES_20_21.md) with one fewer click and one fewer click checkpoint. The quarterly draft already contained the five-year recommendation.

| Role | Action clicks | Typed characters | Offscreen click targets | Combined vertical gap |
| --- | ---: | ---: | ---: | ---: |
| Coordinator | 19 → 18 | 30 → 30 | 1 → 1 | 1,131 → 856 px |
| Director | 5 → 5 | 0 → 0 | 0 → 0 | 0 → 0 px |
| Volunteer | 3 → 3 | 0 → 0 | 0 → 0 | 0 → 0 px |

Counts include checkboxes and exclude navigation between stages, dropdowns, file pickers, setup and separate test probes. Each gap is the minimum distance to reveal a full click target before the harness scrolls to it. This excludes reading, scrolling between inputs and actual wheel travel.

The five internal forms, explicit consent, attendance, one Director confirmation, 24 beneficiary encounters, correction, resubmission and ZIP integrity passed. The recommendation preserved “Repeat” and included one reminder for May 12, 2032. The Director requested more detail about services. The verified source repeated “Two workshops”, so the Coordinator entered “Two guided reading workshops” manually. This accounts for 28 characters. The other two were the encounter count.

The remaining 856 px gap was for Conducted. After the walkthrough, focus was deferred until the draft fields settled. A focused desktop retest with a verified PDF placed Conducted at y=235 with a 0 px gap and visible focus on Recommendations. That separate result is excluded from the table.

Focused browser checks covered removing and restoring two follow-ups together, preserving the terminal source, editing manually, two correction requests, choosing verified wording and clearing its source marker on manual override. Seven targeted tests passed, including date handling, exclusions, stale evidence, draft recovery and confirmation integrity. TypeScript, the production build and Git whitespace checks passed. Mobile and other browsers were outside this run.
