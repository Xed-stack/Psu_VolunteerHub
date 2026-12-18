# Coordinator and Director workflow audit

## Recheck after expanding the sample proposal

18 December 2026 · Fresh React build · Desktop Chromium, 1440 × 900

The full correction run took **33 clicks, six typed fields and three dropdown selections**. The Coordinator used 24 clicks and the Director used nine. The expanded sample supplied all five expected values, saving three entries compared with the earlier nine-entry run. The Coordinator left the classification and encounter warnings unresolved in that comparison. Completing both fields took 34 clicks and seven typed entries.

| Current app | Coordinator clicks | Director clicks | Clicks | Typed fields | Dropdowns |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard with matching decisions | 22 | 7 | 29 | 4 | 3 |
| Correction with matching decisions | 24 | 9 | 33 | 6 | 3 |
| Correction with attendance saved after delivery | 23 | 9 | 32 | 6 | 3 |
| Correction with Conducted and 22 encounters recorded | 25 | 9 | 34 | 7 | 3 |
| Same completed details, attendance saved after delivery | 24 | 9 | 33 | 7 | 3 |
| Correction without matching decisions, activity details left blank | 23 | 9 | 32 | 11 | 8 |

### Where the six entries went

| Stage | Role | Clicks | Typed fields |
| --- | --- | ---: | --- |
| Prepare and publish university call | Director | 2 | Planning reference ID and university target |
| Confirm receipt and issuance, open campus intake | Coordinator | 3 | Submission period in days and campus commitment |
| Review public proposal, record three findings, accept, freeze and endorse | Coordinator | 6 | None |
| Review masterlist, save approval evidence and confirm once | Director | 3 | None |
| Prepare, review, preview and publish | Coordinator | 4 | None |
| Check registration and save attendance | Coordinator | 4 | None |
| Reopen evidence, upload terminal PDF, verify and create quarterly draft | Coordinator | 3 | None |
| Apply matching decisions, review and endorse | Coordinator | 2 | None |
| Review v1 and return | Director | 2 | Correction reason |
| Start private correction and re-endorse | Coordinator | 2 | Revised actual services |
| Review v2 and open Q2 2027 analytics | Director | 2 | None |

The runs used the same counting rules as the earlier audit below. Category, partnership status and participant type were separate dropdown selections. The account-free department submission and volunteer agreement and registration ran in separate browser sessions. Login, Home resets with the relevant period selected, typing, native file selection and non-staff actions are outside the click count. Matching runs start with five activity decisions and reasons supplied as synthetic fixture data. Creating those records is outside the count. All runs used readable, labeled PDFs and one eligible volunteer with closed attendance. The first report stayed frozen, v2 was private until re-endorsement, the terminal attachment carried forward and each masterlist had one institutional confirmation.

### Next improvements

1. **Suggest activity details from the verified terminal PDF.** Use explicit Campus role and Beneficiary encounters fields for the matching activity only. Keep both editable. The test used Conducted and 22 encounters. Actual beneficiaries and encounters measure different things. Never infer one from the other.
2. **Suggest the period and commitment from the current campus memorandum.** Use explicit Submission period (days) and Campus commitment values. Keep the closing date preview and explicit issuance confirmation. Only staff already uploading a readable memorandum get the full benefit. The previous year's sample commitment was 10 and the current commitment was 12, so carrying the old figure forward would have been wrong.
3. **Consider an opt-in draft shortcut for matching decisions.** Offer to include matching decisions and reasons when verifying and opening the private draft. Show the scope, preserve edits, and keep explicit endorsement. Potential saving of one click when all decisions match. This idea was not simulated.

In a separate browser simulation the test harness used the existing PDF label reader to supply the four proposed values in the existing forms. The app saved a 30-day intake and commitment of 12. Both report versions retained one conducted activity and 22 encounters. The simulated completed correction took **33 clicks and four typed entries**, compared with 34 and seven for manual completion. The second simulation with attendance saved after delivery took **32 clicks and four typed entries**. Both counts exclude selecting the optional campus PDF. The suggestions are not implemented. No application logic changed.

## Earlier audit before the expanded sample

18 December 2026 · Desktop Chromium at 1440 × 900 · Nine completed runs

## Measured work

| Path | Coordinator clicks | Director clicks | Total clicks | Typed fields, Coordinator + Director | Dropdown choices |
| --- | ---: | ---: | ---: | ---: | ---: |
| Standard, no prior decisions | 21 | 7 | 28 | 10 + 2 = 12 | 8 |
| Standard, five matching decisions | 22 | 7 | 29 | 5 + 2 = 7 | 3 |
| Correction, no prior decisions, unlabeled approval and terminal PDFs | 23 | 9 | 32 | 15 + 6 = 21 | 8 |
| Correction, no prior decisions, labeled PDFs | 23 | 9 | 32 | 11 + 3 = 14 | 8 |
| Correction, five matching decisions chosen individually | 23 | 9 | 32 | 6 + 3 = 9 | 8 |
| Correction, five matching decisions applied together | 24 | 9 | 33 | 6 + 3 = 9 | 3 |
| Same batch correction, attendance saved after the activity | 23 | 9 | 32 | 6 + 3 = 9 | 3 |
| Same batch correction, expanded proposal PDF | 24 | 9 | 33 | 4 + 3 = 7 | 3 |
| Same batch correction, activity classification and encounters supplied | 25 | 9 | 34 | 7 + 3 = 10 | 3 |

Every run reached Q2 2027 analytics with one institutional approval recorded for the new masterlist. All correction runs preserved the original frozen snapshot, created a private revision, retained the terminal file and endorsed the edited services in v2. Director review and return did not add approval records.

## How to read the numbers

The [previous audit](STAFF_CLICK_REDUCTION_OPTIONS_2026-12-17.md) excluded dropdowns from clicks. One batch action increases that measure by one but replaces five dropdown choices. The matched correction runs took 40 versus 36 clicks plus dropdown choices, with nine typed fields in both. The after-activity handoff removes one more click by opening Documents without a return through Complete evidence.

The same correction with no prior decisions took 21 typed fields with unlabeled PDFs and 14 with labeled PDFs. The seven saved entries were authority, authorization ID, decision date, actual beneficiaries, beneficiary groups, services and outcomes. Reusing five recorded reasons saved five more entries. The earlier 20-entry correction used a different proposal fixture. The new measurements use the downloadable sample unless specified.

Each run used a disposable copy of the December 16 synthetic demo database and private uploads with email suppressed. Only the app process clock advanced. Staff clicks count action buttons, links, checkboxes, radio choices and file-opening disclosures. Each field filled counts once per edit, including numbers and the correction. Dropdown choices count separately. Sign-in, Home resets with the relevant period selected, field focus, scrolling, native file selection, opening the public URL, department and volunteer actions are excluded. These are scripted interactions, not timing or observed staff behavior.

The matching scenarios seed five existing activity decisions and reasons before the first terminal upload. Their original creation is outside the count. The no-prior scenarios begin without those records. Labeled approval and terminal PDFs have selectable text. Attendance covers one volunteer on a closed, complete roster. The correction changes one result and retains the attachment. Earlier attendance means during the activity, later attendance means after delivery while the roster remains editable.

## Stage breakdown for the 33-click correction

| Stage | Role | Clicks | Typed fields | Choices |
| --- | --- | ---: | ---: | ---: |
| Prepare and publish university call | Director | 2 | 2 | 0 |
| Confirm campus memorandum and open public intake | Coordinator | 3 | 2 | 0 |
| Review account-free submission, record three findings, accept and endorse | Coordinator | 6 | 0 | 0 |
| Review masterlist, save evidence and confirm once | Director | 3 | 0 | 0 |
| Prepare posting, check details, review and publish | Coordinator | 4 | 0 | 3 |
| Review registration and save attendance | Coordinator | 4 | 0 | 0 |
| Open evidence, upload PDF, verify and create draft | Coordinator | 3 | 0 | 0 |
| Apply decisions, complete expectations and endorse | Coordinator | 2 | 3 | 0 |
| Review and return with reason | Director | 2 | 1 | 0 |
| Start correction, edit services and re-endorse | Coordinator | 2 | 1 | 0 |
| Review v2 and open same-period analytics | Director | 2 | 0 | 0 |

## Recommended changes

1. **Show activity totals beside Save & endorse while editing.** One included activity with 22 actual beneficiaries froze as zero conducted, zero participated and no recorded encounters. Checking Conducted and entering 22 encounters produced one conducted activity and 22 encounters for this scenario. Flag unclassified activities and missing counts with links to the fields. People and encounters can differ. Keep those choices editable and independent. The [current preview](../../ui/reports/CoordinatorReports.tsx) hides totals during edits and the [snapshot](../../app/services/hub_reports.py) calculates these measures separately.
2. **Show proposed expected figures immediately.** The draft fields showed 30 expected beneficiaries and 10 expected volunteers while the initial summary said Not recorded. Align the [summary](../../ui/reports/EndorsementSummary.tsx) with the values that will be saved. Distinguish suggestions from saved figures.
3. **Expand the sample proposal.** Explicit selected choices in sections VII and XII populated beneficiary groups and outcomes in the browser. That saved two typed fields. Expected services was the only remaining blank planning field in that run. Add a dedicated label and parser support before offering that suggestion. Keep actual services independent.
4. **Guide corrections to the affected field.** Offer an optional field link beside the Director’s reason. Open the revised draft at that field and keep the reason in view. This targets scrolling and search effort. No click savings were measured for this idea.

Keep memorandum confirmation, proposal findings, masterlist endorsement, institutional approval, publication, separate evidence verification and quarterly endorsement explicit. No new review gate is needed.
