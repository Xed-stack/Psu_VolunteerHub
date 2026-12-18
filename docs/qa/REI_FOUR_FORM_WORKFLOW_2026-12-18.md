# Four-form workflow retest

18 December 2026 · Chromium · Local disposable databases

## Staff actions

| Scenario | Role | Clicks | Typed fields | Dropdowns | Files selected |
| --- | --- | ---: | ---: | ---: | ---: |
| Previous five forms with autofill | Coordinator | 33 | 9 | 12 | 5 |
| Four forms with autofill | Coordinator | 29 | 4 | 3 | 4 |
| Four forms with readers disabled | Coordinator | 29 | 22 | 3 | 4 |
| Either workflow with autofill | Director | 10 | 3 | 0 | 1 |
| Four forms with readers disabled | Director | 10 | 6 | 0 | 1 |

See the [action log](REI_FOUR_FORM_ACTIONS_2026-12-18.csv) and [earlier baseline](REI_FIVE_FORM_WORKFLOW_2026-12-18.md). Counts include one correction and one optional five-year recommendation. The previous baseline used all five reviews before export. Its 23-click late path omitted three reviews and is unsuitable for comparison.

The script opened stage URLs directly. Counts omit sign-in, navigation between stages, reading files, field focus, test assertions and separate keyboard checks. Each typed value or replacement counts once. The control disabled proposal, form, PDF and attendance suggestions. Both runs used the same decision shortcut. Staff must review the documents themselves.

## Checks

- Published the annual call, read a 30-day campus memo with commitment 12, accepted a proposal, endorsed the masterlist and recorded exactly one Director confirmation. The department submission and volunteer registration used test clients.
- Published one activity and recorded attendance. Reused and verified the proposal. Uploaded the evaluation, survey and terminal report the day after completion. Repeated with evaluation and survey uploaded before close and verified afterwards. Both paths passed.
- Verified files explicitly. Applied all four matching decisions and checked that each had a reason and a verified file. The filled Word layouts supplied five expected and eight actual values. The Coordinator chose Conducted and entered 24 encounters.
- Added the 12 May 2032 impact review for the 12 May 2027 activity. The original recommendation remained. Repeating the action by keyboard added no duplicate. The date uses the scheduled end or the scheduled start if no end was recorded. A 29 February anniversary falls on 28 February in year five.
- Endorsed v1, returned it for correction, checked Director access was denied to draft v2, revised services and re-endorsed. The first snapshot stayed unchanged. All four files carried over. Analytics showed one campus out of nine. The selected v2 package passed ZIP integrity checks for PDF, XLSX and CSV. External endorsement was simulated locally.
- Checked keyboard focus, 44 px minimum targets and page width at 390 px for verification, matching decisions and the recommendation action. TypeScript and the React build passed.

## Test limits

The targeted run had 50 passes and one upload status mismatch. After the fix, all ten focused checks passed, including the failed case and two new N/A protections. The broader 1,641-test run was stopped early after failures. Separate reruns reproduced two annual-goal failures and one registration interest-card failure. No live database or external submission was used.
