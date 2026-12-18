# Coordinator and Director workflow audit, 17 December 2026

## Result

Six matched scenarios took **36 actions instead of 46**, saving **10 (22%)**. This is a comparison of repeatable tasks, not a count for a single annual cycle. The two roles have different starting points. One scenario deliberately includes a returned document. There is no successful end-to-end count because quarterly endorsement failed.

| Matched task | Earlier | Now | Saved |
| --- | ---: | ---: | ---: |
| Coordinator reviews one proposal and endorses its masterlist | 8 | 7 | 1 |
| Coordinator prepares and publishes one activity | 9 | 5 | 4 |
| Coordinator uploads first file from Home | 5 | 5 | 0 |
| Director requests correction, Coordinator replaces, Director verifies | 17 | 12 | 5 |
| Coordinator adds one late required report from Home | 3 | 3 | 0 |
| Director builds package and downloads activity CSV | 4 | 4 | 0 |
| Total | 46 | 36 | 10 |

Two additional comparisons have modeled baselines. Keep these separate from measured savings.

- Director opened eight different Q4 reports in **8 clicks**. A manual list round trip between each would take 15. Estimated saving **7**. The original Next route could repeat a record.
- Coordinator selected three evidence files from Documents and saved once in **4 actions**. Three separate saves would take 6. Estimated saving **2**.

## Blocker before any further optimization

Coordinator Home → Review report → Endorse report on ready Q4 draft 24. The browser displayed a retry error. The database still showed draft. Reproduced on fresh copies. No Director review task should be created for this failed attempt.

The form points to /hub/reports/24/endorse. The actual POST went to /hub/reports/24/draft and returned HTTP 400. [CoordinatorReports.tsx](../../ui/reports/CoordinatorReports.tsx#L264) treats every form inside the preparation fieldset as a draft section, including the [endorsement form](../../ui/reports/CoordinatorReports.tsx#L412). The [server](../../app/routes/hub_reports.py#L242) accepts only editable sections there.

Route explicit endorsement to the existing endorsement endpoint. Retain the unsaved-change guard and server validation. Test a ready draft, an incomplete draft, a revised draft and a failed request. Verify the frozen version becomes visible to the Director only after success. No additional Director approval.

## Flowchart replay

Unless specified, each task starts at that role's signed-in Home. Counts include confirmations, checkbox selections, opening a picker from a page control and closing a dialog. Excluded login, scrolling, reading, typing, field focus, native file selection and menu value entry. No optional PDF reading, searching or paging is included in the core count.

| Stage | Observed path | Actions |
| --- | --- | ---: |
| Director issues next annual call | Annual Proposals → Prepare 2027 annual call → Save & publish annual call. Verified Released. | 3 |
| Coordinator opens campus intake | From 2027 Home, Open Annual Proposals → Save and open campus call after entering closing days and commitment. Public URL available. Copy link would add one. | 2 |
| Campus memorandum | Opening records the commitment and deadline. The tested screen allowed opening without separately recording receipt or issuing a campus memo. Confirm whether campus issuance happens outside the app. | Gap |
| Coordinator accepts and endorses | Review proposal → three findings → Accept and include in draft → Endorse to Director → confirm. One unambiguous draft destination. | 7 |
| Coordinator returns instead | Review proposal → Return for correction → Return with notes. Entered reason and deadline. Verified returned status. | 3 |
| Director confirms covered masterlist | Review campus masterlist → Confirm institutional approval after entering the reference. Evidence already covered both revisions. | 2 |
| Director returns instead | Review campus masterlist → Return for correction → Return masterlist. Verified returned status. | 3 |
| Coordinator publishes | Prepare Activity → one SDG → proposal review checkbox → Save for review → Publish activity. Inline Philippine-time fields. Private preview visible. | 5 |
| Coordinator reviews registrations | Activities → View details → Participants. Add external participant → Save external participants adds two. Verified new roster entry. | 3 or 5 |
| Coordinator saves attendance | Record attendance → Mark all as attended → confirm → Save attendance. Ten previously unmarked people. | 4 |
| Coordinator uploads first evidence | Activities → View details → Documents → Upload evidence → Save file. | 5 |
| Director requests a correction | Activities → Documents → View Document → Request Correction inside preview → submit reason. | 5 |
| Coordinator replaces file | Replace file on Home → Replace file in the row → Save file. | 3 |
| Optional Director verification | Notifications → Review Campus Records → View Document → Verify Document. The same Director verified in the original comparison. | 4 |
| Coordinator verification alternative | Review replacement from Home → View Document → Verify Document. If continuing from the saved replacement, only the last two are needed. Do not count both roles verifying the same version. | 3 or 2 |
| Coordinator uploads late terminal report | Complete evidence → Upload evidence → Save file. View frozen report adds one. Q3 report 23 correctly identified activity 96 as outside its frozen membership. | 3 |
| Coordinator generates quarterly report | From full-year Home, Open Reports & Analytics → Quarterly accomplishment → Create Q4 report. Draft included one eligible activity. The list retained Annual and quarter=0. | 3 |
| Coordinator reviews or keeps report private | Review report opens Q4 draft 24 with results and attachments. Leaving a saved draft unendorsed keeps it private. | 1 |
| Coordinator endorses | Review report → Endorse report. Failed. | 2 attempted |
| Director reviews earlier endorsements | Review campus report → Next report seven times. IDs 4, 8, 12, 16, 20, 28, 32, 36. No Next at the end. Open current activity record from a report reached Documents in one click. | 8 |
| Director returns an endorsed report | Review campus report → enter reason and submit Return for correction. Original version preserved. | 2 |
| Director views analytics | Reports & Analytics → Analytics. | 2 |
| Director exports activity data | Open consolidation → Select all eligible reports → Save package → Download activity CSV. Verified CR-2026-0004-v1.csv. | 4 |

## Next reductions in priority order

1. **Direct Documents and Participants links on Coordinator activity rows.** First evidence from Home could drop from 5 to 4. Roster access could drop from 3 to 2. Keep the primary action and existing campus permissions.
2. **Use the current replacement preview immediately after a successful correction upload.** Open only the newly replaced document, with explicit verification after reading. This saves one click for a continuing Coordinator. Do not auto-verify or require the Director.
3. **Offer Create Q4 draft from Home when eligible activities exist and no draft exists.** A clearly labeled action that creates a private draft via POST could reduce 3 to 1. Show the year, quarter and eligible count first. Keep results, attachment review and endorsement separate. Align the period filter when creating from Annual.
4. **Offer a direct Analytics link on Director Home** for the selected year and quarter. Target 2 to 1. Keep the existing report review queue.
5. **Label replacement notifications with the form and activity.** A direct informational Home link would save one click for Directors who choose to inspect the replacement. Avoid a second task or clearance requirement.

Keep all three proposal findings, masterlist endorsement confirmation, institutional approval evidence, explicit publication, attendance confirmation, report privacy and snapshot boundaries. Do not combine savings for mutually exclusive paths.

## Evidence and limits

Desktop Chromium, 1440 × 900, local working tree. Disposable synthetic presentation snapshot copies, email suppressed. Attendance used a shifted schedule for activity 91 in the copy because the original attendance window had closed. New quarterly creation used a separate disposable test fixture with one eligible activity and no existing Q4 draft. Director report review used previously endorsed reports. Successful issuance, decisions, publication, evidence and reporting were sampled in separate runs. Department and volunteer actions, rejection, multi-draft selection, fresh institutional evidence uploads and complete revision resubmission were outside the measured sample. No production actions or application changes.

Earlier comparisons use the [Coordinator and Director audit](COORDINATOR_DIRECTOR_CLICK_AUDIT_2026-12-16.md) and [publishing and evidence audit](ACTIVITY_PUBLISHING_EVIDENCE_AUDIT_2026-12-16.md).

## Follow-up implementation and verification, 17 December 2026

The blocker above was reproduced and fixed. Endorsement now submits separately from preparation edits. A local Chromium run confirmed a private Q4 draft became frozen and appeared on Director Home. Returning the report preserved the original snapshot. Editing the revision disabled resubmission until save. The corrected version then froze successfully. Run the React build followed by scripts/qa_quarterly_endorsement.py to repeat this check on a temporary copy of the synthetic snapshot.

| Route | Before this follow-up | After |
| --- | ---: | ---: |
| Coordinator Home to first evidence save | 5 | 4 |
| Coordinator Home to participant roster | 3 | 2 |
| Coordinator verification after saving a replacement | 2 | 1 |
| Coordinator Home to new eligible quarterly draft | 3 | 1 |
| Director Home to analytics | 2 | 1 |
| Director Home to inspect and optionally verify a requested replacement | 4 | 3 |

Do not sum both verification alternatives. Only one verification is needed. The optional Director link disappears when the Coordinator verifies the replacement. The shortcuts were exercised in desktop Chromium. Campus call setup and the activity list also fit a 390 CSS pixel viewport.

Opening or reopening campus intake now requires a single Coordinator confirmation of university memorandum receipt and campus memorandum issuance. This adds one checkbox to the opening path. The optional campus file is stored with the call. The system records the Coordinator’s confirmation and does not distribute the campus memorandum. Existing public links stay intact. No new Director approval was introduced.
