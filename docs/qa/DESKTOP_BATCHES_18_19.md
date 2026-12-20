# Posting review and quarterly recommendations

One desktop Chromium walkthrough at 1366 × 768 completed 67 checkpoints with synthetic data. No page overflowed horizontally. The [action log](DESKTOP_BATCHES_18_19.csv) follows the [batch 17](DESKTOP_BATCHES_16_17.md) sequence, including restoring a posting draft and using a recurring activity template.

| Role | Action clicks | Typed characters | Offscreen click targets | Combined vertical gap |
| --- | ---: | ---: | ---: | ---: |
| Coordinator | 20 → 20 | 30 → 30 | 4 → 2 | 3,176 → 1,349 px |
| Director | 5 → 5 | 0 → 0 | 0 → 0 | 0 → 0 px |
| Volunteer | 3 → 3 | 0 → 0 | 0 → 0 | 0 → 0 px |

Each gap is the minimum distance to bring the entire click target into the viewport before automation scrolls. This excludes reading, scrolling between inputs, sticky control overlap and actual wheel travel. Clicks include checkboxes and exclude dropdowns, file pickers, setup and stage navigation. The Director baseline uses batch 17’s focused retest after the upload fix. This walkthrough confirmed that result across the full flow.

The posting page grew from 2,407 to 2,459 px. The required checkbox remained unchecked after reload and its gap fell from 1,108 to 0 px. The quarterly draft shrank from 6,201 to 5,800 px. The recommendation gap fell from 1,785 to 1,131 px and Conducted from 65 to 0 px. The new Review recommendations link was visible. The measured route omitted it to keep the same click sequence. Choosing post-activity files still required 218 px.

The walkthrough verified one Director confirmation, publication, explicit consent, attendance, five internal forms, saved results including 24 beneficiary encounters, a single follow-up note after repeated activation, correction and resubmission, external endorsement and ZIP integrity. Seven targeted tests, TypeScript, the production build and Git whitespace checks passed. Other browsers, mobile and larger activity lists were outside this run.
