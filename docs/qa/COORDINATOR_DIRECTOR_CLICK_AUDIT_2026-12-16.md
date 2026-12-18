# Coordinator and Director click audit, 16 December 2026

## Local fix verification, 16 December 2026

The original audit below describes the state before these repairs. Retests used disposable copies of the same synthetic snapshot.

- Coordinator Documents opened for record 96. Only the missing required terminal report offered an upload. A synthetic PDF saved, persisted after reload and cleared the report preparation blocker. Director Documents opened for record 84. Tests covered both roles, an empty roster, PSU and external registrations, and an older activity without an end time.
- The Director opened eight different Q4 reports in queue order with eight navigation clicks including Home. Next report stopped at the last record. Start report review opened the first record from the directory. Opening a report does not record a decision.
- The Coordinator completed the single-proposal path in seven clicks including all three findings, Accept and include in draft, endorsement and confirmation. The combined action requires an unambiguous destination. Tests covered a changed destination, rollback, duplicate submission and multiple drafts.
- Review report opened record 24 with Q4 selected. The proposal decision and Director review screens fit a 390px viewport without page overflow. Browser checks used Chromium. TypeScript and the React build passed. The full test suite and physical devices were not checked.

## Original audit

Tested the local working tree with the independent draft changes in headless Chromium at 1440 × 900. Each run used a fresh copy of the synthetic presentation snapshot, email suppressed, signed-in Coordinator and Director sessions, and the 2026 cycle. Home links were inspected by opening their destinations and by clicking through the main journeys. Counts start at signed-in Home unless specified. Each selected control counts once, including confirmations. Reading, scrolling, login, typing and file selection are outside the counts. These are specific scenarios, not averages.

## Coordinator

| Journey | Observed | Recommendation |
| --- | --- | --- |
| One submitted proposal through campus endorsement | 8 clicks. Review proposal, three findings, Accept for consolidation, Include in masterlist, Endorse to Director, confirm. The resulting masterlist showed Campus endorsed and frozen membership. | Offer an explicit Accept and include in draft action when one eligible draft destination is clear. Target 7. Keep standalone acceptance, all findings and separate endorsement. Show the target call and draft before acting. |
| Accepted proposal to new masterlist draft | Include in masterlist created and opened a ready draft in 1 click. The other route required Prepare masterlist twice to reach a dialog, then selection and Create draft (4 controls, last two inspected). | Promote the existing shortcut on the accepted record. Use the longer route for choosing multiple proposals. Do not require Save draft membership when unchanged. |
| Home to attendance | 1 click opened the correct 10-person roster. Unmarked only, Mark all as attended (10), individual decisions and Save attendance were visible. | Keep this shortcut. Bulk marking already exists. No attendance was submitted. |
| Home to Prepare Activity | 1 link opened the selected proposal, PDF controls and form with Save draft and Prepare Activity. | Keep direct entry. Measure actual field corrections before changing publication. No publication was attempted. |
| Home to Review report | 1 click opened the Q4 draft with 2 activities, ready for endorsement. The surrounding creation controls showed Full year (quarter=0). | Match the period to the opened draft. Keep report review and endorsement explicit. No report was endorsed. |
| Complete evidence | 1 link reached an HTTP 500 for record 96. Attendance to Documents failed on record 91 too. | Repair the document view before assessing upload clicks. |

## Director

| Journey | Observed | Recommendation |
| --- | --- | --- |
| Home to campus masterlist | 1 link opened the selected masterlist, approval evidence, return and confirmation controls. | Keep direct entry and institutional approval checks. No approval was recorded. |
| Home to report review | 1 click opened Alaminos, position 1 of 8. Back to review queue and Review next campus report opened Urdaneta, position 8 of 8. Repeating those two clicks opened Urdaneta again. | Share one queue order across Home, list and detail. Show Next report on ordinary review, preserve filters and stop at the end. Navigation alone must never change status. |
| Report to Open current activity record | 1 click led to HTTP 500 on record 84, Documents. | Verify both roles after the fix, including records with registrations. |
| Home to activity CSV | 4 clicks. Open consolidation, Select all eligible reports (8), Save package, Download activity CSV. Verified CR-2026-0004-v1.csv download. | Keep bulk selection and explicit save. Continue to consolidation from review opened a new package with zero sources selected. Make that destination clear. External endorsement remains separate. |

## Priority and retest

1. Restore Documents. In app/routes/api_v1_activities.py the documents roster uses full_roster and unified, assigned only in a different branch. The Coordinator traceback identified full_roster. Check zero registrations, PSU volunteers and external participants for both roles. Preserve role restrictions on identifiers. Verify the evidence upload path afterward.
2. Fix Director report traversal. Starting at Home, open all eight distinct reports once in the same order. Today a deliberate return to the list and manual selection costs 1 + 7 × 2 = 15 navigation clicks. Direct next navigation would cost 1 + 7 = 8. This estimate excludes evidence review and decisions. The full eight-report traversal was not timed.
3. Promote the Coordinator shortcut and retain separate choices when there are multiple eligible destinations. Retest the selected annual cycle and verify that a failed inclusion cannot leave an unexpected partial decision.
4. Align the report period on Home links. Confirm quarterly and annual drafts each show the appropriate creation context.

This desktop sample did not measure mobile use, first-time annual call setup, returned revisions, activity publication, evidence submission or external endorsement. No production records were used.
