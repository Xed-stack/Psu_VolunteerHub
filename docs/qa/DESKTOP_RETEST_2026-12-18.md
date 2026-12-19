# Desktop retest for batches 5 and 6

Chromium completed 71 checkpoints at each size with synthetic records in isolated local databases. The run followed the annual call, campus memo, public proposal, findings, masterlist, Director evidence and confirmation, posting, Volunteer registration, attendance, evidence, quarterly report, correction, re-endorsement, analytics and ZIP export. It also opened tracking, attention and home screens.

## Action visibility

| Role | 1366 × 768 before → after | 1440 × 900 before → after |
| --- | ---: | ---: |
| Coordinator | 5 → 16 of 17 | 7 → 16 of 17 |
| Director | 2 → 2 of 7 | 2 → 2 of 7 |
| Volunteer | 2 → 2 of 3 | 1 → 1 of 3 |
| Total | 9 → 20 of 27 | 10 → 19 of 27 |

The [baseline](DESKTOP_BUTTONS_2026-12-18.csv) and [retest](DESKTOP_RETEST_2026-12-18.csv) use the same rule. Before the harness scrolls, an enabled matching action must fit completely inside the viewport with an unobstructed center. The 27 checkpoints exclude public submission, checkboxes, typing, file selections and dropdowns. All 54 measured actions were 44 CSS pixels high. Neither run showed page-wide overflow.

The scripted path used 21 Coordinator clicks and 78 typed characters, 7 Director clicks and no typing, and 4 Volunteer clicks. It opens some screens by URL and targets fields directly. These counts exclude optional jumps, picker interactions and navigation between test stages. They do not measure time saved.

## What changed

- The [Director editor](desktop-retest-2026-12-18/approval.jpg) expands across the table. Save-only and confirm are separate. The selected navigation label rendered white with external fonts blocked. A separate two-revision run checked short and long names at widths 1093, 1366, 1440, 1536 and 1920 with 100% and 125% CSS zoom. No button text overflowed. Selecting a subset removed combined confirmation. Shared PDF autofill and full-list confirmation produced one confirmation record.
- The [masterlist action](desktop-retest-2026-12-18/endorse.jpg) stays with the saved version and revision count. Keyboard shortcuts reached memo receipt, approval evidence, the activity description and an unmarked participant without submitting. Publication still needs an explicit click.
- The [evidence panel](desktop-retest-2026-12-18/verify.jpg) brings the selected files and subsequent review into view. Individual verification stays available. The run checked the proposal and three post-activity documents, their reuse, decisions and reasons, and the expected and actual results. Five-year impact review stayed in recommendations.
- The [report actions](desktop-retest-2026-12-18/report.jpg) distinguish required fields from optional details. Clearing a reason or an expected result directed keyboard focus to that field. Complete required fields led to review. The requested correction focused services delivered, and the original frozen version remained unchanged.

## Remaining limitations

The optional five-year recommendation still requires scrolling. The Director annual-call action became visible. After reloading the report with a saved remark, the browser started at the top in both runs, leaving Return for correction below the viewport. In the baseline the browser retained the previous scroll position. The approval shortcut was visible, but the direct-path score counts the final confirmation itself. Package actions, Volunteer discovery and consent still need separate review. Mobile and other browser engines were outside this desktop pass.

TypeScript, the React build and 38 targeted workflow tests passed, including incomplete coverage, separate approval records, repeated confirmation, private files and frozen revisions. The full repository test suite was outside this pass.
