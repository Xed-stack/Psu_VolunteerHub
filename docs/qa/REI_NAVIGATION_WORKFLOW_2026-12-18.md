# Planning autofill, correction remarks and draft recovery

18 December 2026 · Chromium · Local disposable databases

Compare the [previous workflow](REI_STREAMLINED_WORKFLOW_2026-12-18.md) and the [action log](REI_NAVIGATION_ACTIONS_2026-12-18.csv). The original proposal and four evidence layouts were unchanged.

| Scenario | Role | Action clicks | Typed fields | Characters | Dropdowns | Files |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Previous | Coordinator | 21 | 4 | 78 | 3 | 4 |
| Previous | Director | 7 | 3 | 47 | 0 | 1 |
| Same files, standard remark | Coordinator | 21 | 4 | 78 | 3 | 4 |
| Same files, standard remark | Director | 7 | 2 | 12 | 1 | 1 |
| Planning PDF and standard remark | Coordinator | 21 | 4 | 78 | 3 | 4 |
| Planning PDF and standard remark | Director | 7 | 0 | 0 | 1 | 2 |
| Readers disabled, custom remark | Coordinator | 21 | 22 | 270 | 3 | 4 |
| Readers disabled, custom remark | Director | 7 | 6 | 80 | 0 | 1 |

The standard remark asks for details of each service delivered. The previous custom note specified two services. A Director needing exact wording can edit the remark. The optional PDF supplied a planning ID and university target. Without it both fields remained manual.

The audit counts dropdown choices and file selections separately. It excludes sign-in, stage navigation, reading, field focus, OS picker actions and extra validation checks. Direct stage URLs were used except where testing redirects. The publication redirect and correction focus reduced navigation without changing the count of action clicks. Department submission and registration used test clients.

## Checks

- All three scenarios covered annual call, campus intake, submission, review, endorsement, exactly one Director confirmation, publication, registration, attendance, four verified documents and quarterly reporting. Checked the five-year recommendation, return, private correction, preserved earlier snapshot, re-endorsement, analytics, simulated external endorsement and ZIP integrity for PDF, XLSX and CSV.
- Repeated the planning scenario after navigation guard changes. Replacing the planning PDF refreshed an untouched suggestion and preserved a manual edit. The review checkbox stayed unchecked after recovery. Publication opened proposal evidence. A single services remark focused the actual services field in the revised draft.
- Restored activity preparation details and an unsent Director remark after reloading the same tab. Recovery is scoped by account and record version for up to eight hours. Files and confirmations are excluded. Use Save draft for durable activity storage. Quarterly report recovery remains separate.
- Checked keyboard focus, 44 px minimum targets and page width at 390 px for the planning file control, remark selector and correction shortcut. Browser testing covered Chromium only.
