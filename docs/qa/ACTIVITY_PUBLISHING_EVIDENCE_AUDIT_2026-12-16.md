# Activity publishing, evidence and corrections

16 December 2026. Local working tree after the first workflow fixes. Chromium at 1440 × 900, signed-in Coordinator and Director sessions, separate temporary copies of the synthetic presentation snapshot, email suppressed. No hosted records were used.

## Counting method

Each leg starts at the named screen. Count one action for each link, button, checkbox or dismissal, including Escape. Exclude sign-in, scrolling, reading, typing, field focus, native file selection and menu value entry. Count opening and confirming each date dialog. Counts represent navigation and explicit decisions, not all physical clicks. Each handoff assumes the recipient starts at Home and the correct activity appears on the first page. Searching, paging and finding out that a task exists can take additional effort. Proposed counts are estimates.

## Correction loop on Community reading circle, activity 95

The Coordinator uploaded original.pdf to F1 before the activity ended. The Director requested a signature page. The Coordinator replaced it with revised.pdf. The Director verified the replacement and both roles showed Verified after reload.

| Leg | Observed controls | Current | Proposed |
| --- | --- | ---: | ---: |
| Coordinator uploads the original from Home | Activities, View details, Documents, Upload evidence, Save file | 5 | 5 |
| Director inspects and requests correction from Home | Activities, Open record, Documents, View Document, dismiss preview, Request Correction, submit reason | 7 | 4 |
| Coordinator replaces from Home | Activities, View details, Documents, Replace file, Save file | 5 | 3 |
| Director verifies from Home | Activities, Open record, Documents, View Document, Verify Document | 5 | 3 |

The correction portion totals 17 actions. A direct Home link to the exact form for each recipient and a correction action inside the preview would bring that to 10. Including the initial upload gives 22 and 15. The first Director link assumes the campus has chosen to send the upload for review. If initial uploads do not require a Director task, the correction estimate is 12 instead of 10.

### Findings

1. Neither Home surfaced the exact pending handoff for this upcoming activity. The request reason appeared twice on the Coordinator's evidence row. The Director could still select Request Correction on an already returned file. Show one reason beside Replace file and one task per current version. When a replacement arrives, retire the old task and route the reviewer to the new file. Keep the reason and explicit verification.
2. A separate run confirmed the same Coordinator who uploaded the replacement could verify it. Both roles then saw Verified. Current permissions allow this. Decide whether the Director must clear Director-requested changes before redesigning that step. If independent review is required, enforce it on the server and test both roles. Preserve the current upload identifier check.
3. The Coordinator saw missing evidence requirements before delivery alongside a message saying no action was due. Prioritize explicit correction requests over routine future requirements. Do not issue a reminder for every optional upload.

## Uploads and reporting

- **Pending files are cleared.** Select evaluation.pdf for F2 and impact.pdf for F3 on activity 95. Both file inputs contain their selections. Save F2. F2 persists, F3 returns to Missing and its input is empty. Retain other selections during a row save, or offer Save selected files with per-file results and retry. For three files on an open Documents screen, three selections and one save would take four actions instead of six. The batch estimate is separate from the correction counts.
- **Late evidence leads to a frozen report.** From Coordinator Home, Complete evidence, Upload evidence and Save file took three actions for Barangay reading follow-up, activity 96. Only the missing terminal report was available. The fourth action, Open report preparation, led to Q3 report 23. Its frozen list contained activities 53, 54 and 55. Activity 96 was absent. Distinguish evidence readiness from report inclusion. Link directly to inclusion for editable drafts. For a frozen report, show whether the activity was included and identify the authorized revision path if available. Preserve the frozen version.
- **Keep the direct path.** A single required upload already takes three actions from Home. Keep the required-file rules for ended activities and the ability to replace a file returned before closure.

## Publishing

From Coordinator Home, Prepare Activity opened proposal 17 with the title and unit populated. The sample needed description, location, schedule, category, slots, SDG and partnership details. After entering the details and confirming review, Prepare Activity opened the unpublished record. Publish activity made the record public. An unauthenticated opportunity request returned HTTP 200. The Director activity list explicitly excludes unpublished drafts.

- The core path uses three navigation/submission actions plus four date-dialog actions and two checkbox selections in this sample, nine total under the counting method. A shared start/end editor with one confirmation would save two actions. Keep start and end explicit, with Philippine time and end-after-start validation.
- Review & publish inside the record jumps to the checks. It is optional. Review publication preview added preview=1 to the URL but showed the same summary and no Public posting preview. Show the volunteer view beside the checks or open a working preview. Use distinct labels for opening the form, saving the unpublished record and publishing. Keep publication explicit.

## Implementation references

- [Activity screens](../../ui/activities/main.tsx) contain the Coordinator board, preview routing, date dialogs, file forms and correction dialog.
- [Activity API](../../app/routes/api_v1_activities.py) derives readiness and picks a quarterly report. [Report editor](../../ui/reports/CoordinatorReports.tsx) handles inclusion.
- [Evidence routes](../../app/routes/workspace.py) handle correction and verification. [Upload handler](../../app/routes/coordinator.py) links replacement documents.
- [Coordinator Home](../../app/services/coordinator_home.py) and [Director Home](../../app/services/director_home.py) build role tasks.

These observations cover desktop Chromium, synthetic PDFs and the activity document correction path. Mobile interaction, field-entry time, external agency clearances and formal report or proposal returns were outside this pass.

## Local implementation check, 17 December 2026

The Director still approves the endorsed masterlist. The Coordinator reviews a private activity preview, publishes the activity and decides whether to endorse the quarterly report. A document correction sends a notice. A replacement sends an informational update to the requester. The Coordinator can verify the current replacement without a Director decision.

Chromium checks used disposable fixtures. The Coordinator saved and published a confirmed proposal after testing invalid and valid Philippine-time ranges. At 390 CSS pixels the evidence page fit the viewport. A two-file save accepted one PDF and rejected one invalid file. Retrying with a corrected PDF preserved the first upload. The Director opened Documents from the activity list and requested a correction inside the preview. The Coordinator followed a form-specific URL, replaced the file and verified the current version. Three uploads persisted in total.

Regression tests cover the Coordinator Home task, campus recipients, duplicate requests, stale verification, a replacement after closure, and draft versus frozen report membership. A late upload cannot change a frozen report. The original click counts above describe the earlier build. No new end-to-end timing study was conducted.
