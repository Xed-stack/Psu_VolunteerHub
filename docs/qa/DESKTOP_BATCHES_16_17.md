# Desktop forms and verified source review

One 1366 × 768 Chromium walkthrough reached 67 checkpoints with synthetic records. No page overflowed horizontally. The same [actions](DESKTOP_BATCHES_16_17.csv) as [batch 15](DESKTOP_BATCH_15.md) covered the annual call, proposal, one Director confirmation, posting, Volunteer consent, attendance, five internal forms, quarterly correction, resubmission, external endorsement and ZIP integrity.

| Role | Action clicks | Typed characters | Offscreen targets before → after | Combined gap before → after |
| --- | ---: | ---: | ---: | ---: |
| Coordinator | 20 → 20 | 30 → 30 | 5 → 4 | 7,209 → 3,176 px |
| Director | 5 → 5 | 0 → 0 | 1 → 1 | 527 → 538 px |
| Volunteer | 3 → 3 | 0 → 0 | 1 → 0 | 144 → 0 px |

The table records the full walkthrough. Afterward, a desktop upload adjustment brought the Director evidence form into view automatically. A focused Chromium retest placed the confirmation button at y=564–608 with a 0 px gap. Upload left the masterlist endorsed. One explicit click confirmed it.

Counts include checkboxes and exclude file pickers, dropdowns, setup and navigation between stages. Each gap measures the minimum vertical distance required to show the whole click target before the harness scrolls to it. This excludes scrolling between fields, reading, sticky header coverage and actual wheel travel.

Posting height fell from 4,699 to 2,407 px, quarterly reporting from 7,666 to 6,201 px and consent from 1,169 to 927 px. The five-year recommendation and posting review still required the largest scrolls. The single-activity scenario retained planned and actual results, 24 beneficiary encounters and the corrected service description.

Nine targeted tests, TypeScript, the React build and whitespace checks passed. Mobile and other browsers were outside this run.
