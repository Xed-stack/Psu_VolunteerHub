# Batch document workflow

18 December 2026 · Chromium · Disposable local databases

| Role | Document readers | Clicks before → after | Typed fields before → after | Dropdowns | Selected files |
| --- | --- | ---: | ---: | ---: | ---: |
| Coordinator | On | 29 → 24 | 4 → 4 | 3 | 4 |
| Coordinator | Off | 29 → 24 | 22 → 22 | 3 | 4 |
| Director | On | 10 → 10 | 3 → 3 | 0 | 1 |
| Director | Off | 10 → 10 | 6 → 6 | 0 | 1 |

Compare the [previous workflow](REI_FOUR_FORM_WORKFLOW_2026-12-18.md) and [batch action log](REI_BATCH_ACTIONS_2026-12-18.csv). Closeout went from seven clicks to three. Choosing the three files together saved two clicks. Verifying them together saved two more. Applying matching form decisions automatically saved one report click.

The script opened stage URLs directly. Counts exclude sign-in, stage navigation, opening and reading files, operating the OS picker, field focus and separate accessibility and reassignment checks. Each typed value or replacement counts once. Both scenarios include one correction and the optional five-year recommendation. Turning readers off disables proposal, PDF, results and attendance suggestions. Both scenarios retain automatic applicability.

## Checks

- Published the call, recorded the campus memo, accepted the submission and endorsed the masterlist. Exactly one Director confirmation was recorded. Department submission and volunteer registration used test clients.
- Published the activity, reused and verified the proposal, recorded attendance and advanced the local test clock past the activity end. Selected evaluation, survey and terminal report together using synthetic data in the PSU layouts. Checked the original filenames and a manual reassignment. Saving stayed disabled while the file was unassigned.
- Verified the three uploaded documents in one action and created a private Q2 draft. Checked four editable decisions, four reasons and four matching activity files. Checked five expected and eight actual values. The Coordinator selected Conducted and entered 24 encounters.
- Added a five-year review to Recommendations. Endorsed v1, returned it, checked v2 draft privacy, revised services and re-endorsed. The v1 snapshot stayed unchanged and all four attachments carried over. Checked analytics, simulated external endorsement and tested the ZIP containing PDF, XLSX and CSV.
- At 390 px, checked focus, keyboard navigation, 44 px minimum height and page width for the batch picker, save and verification controls. Tested Chromium only.

Uploads save independently so a failed file can be retried. Verification checks the whole selection before writing. The Coordinator remains responsible for checking file contents and reviewing the draft.
