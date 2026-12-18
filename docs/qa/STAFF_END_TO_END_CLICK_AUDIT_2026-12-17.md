# Coordinator and Director audit after the endorsement fix

17 December 2026 · Local desktop Chromium · 1440 × 900

## Measured savings

The six comparable tasks from the two December 16 audits took **34 actions, down from 46**. That saves **12 actions (26.1%)**. They are independent test cases. They include a correction, a late upload and a CSV export. The end-to-end run below uses a different workload.

| Matched task | Original | Before latest fixes | Current | Saved since original |
| --- | ---: | ---: | ---: | ---: |
| One proposal through campus endorsement | 8 | 7 | 7 | 1 |
| Prepare, review and publish | 9 | 5 | 5 | 4 |
| Upload an initial document from Home | 5 | 5 | 4 | 1 |
| Director requests correction, Coordinator replaces, Director verifies | 17 | 12 | 11 | 6 |
| Late terminal upload from Home | 3 | 3 | 3 | 0 |
| Consolidate and download activity CSV | 4 | 4 | 4 | 0 |
| **Total** | **46** | **36** | **34** | **12** |

The original and current correction scenarios keep the same verifier to make the comparison fair. Current breakdown is 5 for the request, 3 for the replacement and 3 for optional Director verification. When the Coordinator verifies in the automatic preview, the loop takes 9 instead of 11. Do not add the two verification routes.

Outside this benchmark, the current-year roster shortcut saves one action, a new eligible quarterly draft from Home saves two, and direct analytics saves one compared with the prior pass. The campus memorandum confirmation adds one deliberate action. The eight-report queue took 8 actions. Its old 15-action manual route was an estimate. Neither it nor the three-file batch estimate is part of the 12 measured savings.

## Linked run from university call to analytics

A single new Lingayen proposal went through both roles. The department submitted a PDF without an account. One volunteer joined after accepting the participation agreement. The Coordinator saw the confirmed registration before marking attendance. The app clock in the disposable process was advanced to the scheduled session and then the following day. No system clock change.

| Role | Controls in the tested path | Actions |
| --- | --- | ---: |
| Director | Annual Proposals → Prepare 2027 annual call → Save & publish | 3 |
| Coordinator | Open Annual Proposals → confirm receipt and campus issuance → Save and open campus call | 3 |
| Coordinator | Review proposal → three findings → Accept and include in draft → Endorse to Director → confirm | 7 |
| Director | Review campus masterlist → Map authorization → Save approval evidence → Confirm institutional approval | 4 |
| Coordinator | Prepare Activity → select one SDG → confirm details → Save for review → Publish activity | 5 |
| Coordinator | Activities → Apply the 2027 filter → Participants | 3 |
| Coordinator | Record attendance → Attended → Save attendance | 3 |
| Coordinator | Complete evidence → Upload evidence → Save file | 3 |
| Coordinator | Create Q1 draft → Save all changes → Endorse report | 3 |
| Director | Review campus report → Open analytics from Home | 2 |
| **Total** | **Coordinator 27, Director 9** | **36** |

The count starts each leg on the relevant signed-in Home, using the applicable year and quarter. It excludes returning to Home, sign-in, typing, field focus, scrolling, reading, native file selection, dropdown value entry and department or volunteer actions. It includes buttons, links, confirmations, checkboxes and radio choices. The department opened the generated public URL directly. Copy link would add one staff action. The annual call had one proposal and needed fresh institutional evidence. Already covered masterlists took 2 actions. The report used five form decisions and reasons, ten results fields, and a separate report attachment. Those inputs take time even when they do not add navigation actions.

The earlier build failed at quarterly endorsement. There is no defensible original count for this entire linked path.

## Flowchart checks

- **Intake and decision.** The Director published the university call. The Coordinator confirmed receipt and campus issuance and supplied a deadline, commitment and optional campus PDF. The app records a declaration. Campus distribution remains external. The public portal accepts PDF and also allows DOCX. The test used PDF. The Coordinator endorsed DP-2027-0001 in a masterlist. Institutional confirmation created an approval notification and unlocked preparation. The Director did not approve the activity separately.
- **Delivery.** Activity 98 became public after explicit publication. The account-based volunteer registration was confirmed. Registration alone did not mark the volunteer present. The end of the scheduled window determined completion. In a separate ten-person test, bulk marking took 4 actions including confirmation and save.
- **Privacy and reporting.** QR-Q1-2027-0001 contained activity 98. Before endorsement, no Q1 campus review appeared on Director Home. After endorsement, the Director could review the frozen version. Q1 analytics showed 1 verified attendance and 1 of 1 ended activities ready. No second Director approval was required. The Director's report action is review, with a return option.
- **Branches.** Verified proposal return, rejection and masterlist return on disposable records. Tested both roles on the evidence correction route. In a separate Q4 run the Director returned the report for correction, the Coordinator saved revised results and resubmitted version 2. The Director exported a consolidated CSV. Late evidence for activity 96 left Q3 report 23 unchanged. The test did not repeat the full department resubmission cycle or external distribution.

## Remaining friction

1. **Original terminal files submitted after delivery cannot be reused in the quarterly report.** The linked run uploaded terminal.pdf to the activity. No reuse selector appeared, so the test supplied report.pdf separately. [Draft inputs](../../app/services/hub_reports.py#L285) require verification, while [document verification](../../app/routes/workspace.py#L1750) permits only corrected replacements after closure. Let the Coordinator review and reuse the exact current campus file from the report editor, preserving version checks, locked files and frozen reports. Keep this independent of Director approval.
2. **Activities loses the selected year.** From 2027 Home the sidebar opened /workspaces/activities without a year, defaulting to 2026. Changing the year and applying it added one action. Preserve the year on the sidebar link.
3. **Review workload is larger than the navigation count.** Five decisions, reasons and results remain important. Prepopulate only supported values with source references. Keep the explicit review, private save and endorsement decisions.

## Sources and limits

[Original staff audit](COORDINATOR_DIRECTOR_CLICK_AUDIT_2026-12-16.md), [publishing and evidence audit](ACTIVITY_PUBLISHING_EVIDENCE_AUDIT_2026-12-16.md), [prior follow-up](COORDINATOR_DIRECTOR_REAUDIT_2026-12-17.md). This pass used fresh local synthetic database copies with outgoing email suppressed. No application edits or live workflow changes. These measurements describe the tested scenarios, not averages or all physical mouse clicks.

## Follow-up verification after the two fixes

The observations above describe the pre-fix run. Repeating the linked scenario after the fixes confirmed that desktop and mobile Activities navigation retained 2027. No extra year filter was needed. A single terminal PDF upload after delivery opened in preview. The campus Coordinator reviewed and verified the upload, selected it under Use activity document, and endorsed Q1 without a second upload. The report retained its source upload ID and the copied PDF. The Director saw the endorsed record and could open analytics. The draft remained private until endorsement.

Under the same counting method the linked example stays at 36 actions. The year filter saves one action and explicit verification uses one. The duplicate file selection and upload are eliminated. Verification remains optional for recording an upload and required for reusing that file. No new Director decision was added.
