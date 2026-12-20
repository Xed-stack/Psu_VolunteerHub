# Activity discovery and dashboard shortcuts

One 1366 × 768 Chromium walkthrough with synthetic data completed the same 66 checkpoints as batch 31. No page exceeded the viewport width. The [action log](DESKTOP_BATCHES_32_33.csv) matched the baseline by role, stage, control and typed length.

| Role | Action clicks, 31 → 33 | Characters | Automated vertical travel |
| --- | ---: | ---: | ---: |
| Coordinator | 18 → 18 | 30 → 30 | 31,165 → 29,993 px |
| Director | 5 → 5 | 0 → 0 | 11,496 → 11,376 px |
| Volunteer | 3 → 3 | 0 → 0 | 1,255 → 1,271 px |

All measured click targets had zero scroll gap in both runs. Automated travel includes scripted centering, anchor jumps and keyboard probes. Several stages open directly by URL. Staff travel changed on report screens outside this work, so the figures do not establish savings from the dashboard shortcuts. Dropdown selections, files, link clicks and page loads stayed at the batch 31 counts.

After the walkthrough, the schedule filter moved beside Search to recover the extra 16 px. A focused two-result listing check measured 910 px without conflicts, matching the baseline height. The final filter also kept unapplied search text. The full-route totals above were not recalculated from that check.

## Focused verification

- Nine targeted tests passed, covering schedule filtering before pagination, overlapping and adjacent times, full and already joined activities, cancelled registrations, public visibility, consent, campus and period scoping, draft creation and repeat confirmation prevention. Affected tests were repeated after the last label and fixture changes.
- A Volunteer browser check restored the opted-in campus and category in the same tab, cleared them on reset, preserved search on schedule filtering and returned to the selected result. The walkthrough verified the withdrawal cutoff and calendar link on the next confirmed activity.
- A Coordinator created one private quarterly draft from Home. A Director with pending reports and a masterlist opened the masterlist directly. It remained endorsed until explicit confirmation.
- The full route covered one confirmation, all five internal forms, attendance, a report correction and resubmission, external endorsement and ZIP verification. JavaScript syntax and Git whitespace checks passed. Other browsers and mobile were outside this run.
