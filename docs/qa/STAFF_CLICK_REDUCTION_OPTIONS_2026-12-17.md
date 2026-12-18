# Staff workflow click audit · 17 December 2026

## Results

Two runs started with the Director on 2026 Home preparing a 2027 call. The benchmark took **36 actions**, and a continuous session took **34**. The continuous route depends on having the activity open and the terminal file ready after attendance. These are measurements for one case, not general minimums.

| Stage | Role | Benchmark | Continuous | What changed |
| --- | --- | ---: | ---: | --- |
| University call | Director | 3 | 3 | Annual Proposals, Prepare 2027 annual call, Save & publish |
| Campus intake | Coordinator | 3 | 3 | Open Annual Proposals, confirm the memorandum, save and open |
| Proposal and masterlist | Coordinator | 7 | 7 | Open proposal, three findings, accept and include, endorse, confirm |
| Institutional approval | Director | 4 | 4 | Review masterlist, Map authorization, save evidence, confirm approval |
| Activity publishing | Coordinator | 5 | 5 | Prepare, select one SDG, confirm details, save for review, publish |
| Registration review | Coordinator | 2 | 1 | Open Participants on the published record instead of going through Activities |
| Attendance | Coordinator | 3 | 3 | Record attendance, mark one attendee, save |
| Terminal report | Coordinator | 4 | 3 | Attendance save opened Documents automatically. Upload, save and verify remained explicit |
| Quarterly report | Coordinator | 3 | 3 | Create Q1 draft, save all changes, endorse |
| Review and analytics | Director | 2 | 2 | Review campus report and open analytics |
| **Total** | **Both** | **36** | **34** | **Coordinator 27 → 25, Director 9 → 9** |

The attendance shortcut worked when saving at 12:15 PM after the noon end, with attendance still open and evidence outstanding. The benchmark saved at 10:15 AM during delivery and completed evidence the following day. Record attendance when accurate. Never delay it just to save a click. The [existing transition](../../ui/activities/main.tsx#L1265) checks what remains after saving.

From Coordinator Home an hour before the start, **View roster** also reached the confirmed registration in one click. This opens the attendance roster. For registration management, use Participants. These are alternatives for the same step.

A third run took **33 actions** (25 Coordinator, 8 Director). It used the continuous route with **2027 already selected** on Director Home. University annual target opened the correct call form directly, followed by Save & publish. Applying a year filter first would use up that saving.

## Implementation follow-up

Priorities 1–3 are implemented locally. Chromium checks at 390 and 1366 px verified the two Home shortcuts and the first missing authorization. Opening the annual form created no memorandum. Covered entries stayed collapsed and incomplete coverage kept confirmation disabled. Participants opened the roster for the earliest upcoming approved activity in the selected campus and period.

The same linked benchmark was rerun in desktop Chromium at 1440 × 900. Starting from Director Home with 2026 selected, it recorded **33 staff actions** through Q1 2027 analytics (26 Coordinator, 7 Director). The three removed actions were opening Annual Proposals from Director Home, expanding Map authorization, and opening Activities from Coordinator Home on the way to Participants. The separate 33-action continuous run above used different starting conditions.

The department submitted its PDF through the public portal. The Director saved authorization evidence and confirmed institutional approval once. The Coordinator published the activity, saw the confirmed volunteer registration on the roster, saved attendance, uploaded and verified the terminal PDF, and reused the same file in the quarterly report. The draft stayed off Director Home until Coordinator endorsement. The Director then reviewed the frozen report and opened Q1 analytics. Campus memorandum distribution was represented by the Coordinator's confirmation.

After implementing priority 4, the same browser benchmark recorded **32 staff actions** (25 Coordinator, 7 Director). From the terminal PDF preview, **Verify & create Q1 draft** replaced the separate verification and draft creation actions. The Coordinator still saved the report, selected the verified file for reuse and endorsed the report explicitly. The Director reviewed the endorsed version and opened analytics.

## Original proposals, ranked

| Priority | Change | Baseline → target | Constraints |
| --- | --- | ---: | --- |
| 1 | Expand the first missing authorization on Director masterlist review | 4 → 3 | Keep Save approval evidence and Confirm institutional approval separate. Leave covered entries collapsed. No saving when already covered. |
| 2 | Show Prepare 2027 annual call directly on Director Home for the eligible next cycle | 3 → 2 | Use the [same eligibility rules](../../app/routes/api_v1_proposals.py#L594). Open the form without creating or publishing. A new link avoids making people guess what the target card does. |
| 3 | Add Participants beside the next upcoming activity on Coordinator Home | 2 → 1 | Link to the exact campus roster. Do not create an approval task. Keep pending registration decisions distinct from attendance. |
| 4 | Offer Verify and create Q1 draft alongside Verify Document | 2 → 1 | Optional. Show quarter, year and included activity count. Recheck current file, campus, eligibility and existing reports at submission. Keep verification alone when a report exists or the Coordinator wants to defer. Never endorse automatically. |

The first three are navigation changes. Together they target **33 from the original 36** (26 Coordinator and 7 Director) even when work resumes from Home in this scenario. With the existing post-attendance transition, the target is **32**. The fourth would reduce those to 32 and 31 only when eligible. These are projections. Do not subtract the Home shortcuts again from the measured 33. They cover the same steps.

## Preserve the flowchart

Retain university release, campus receipt and issuance confirmation, account-free department submission, the Coordinator's three findings, masterlist endorsement and its freeze confirmation, institutional evidence and the Director's single approval. Retain separate preview and publication, the volunteer agreement, attendance save, document verification for reuse, private quarterly review, explicit endorsement and Director review. A single missing authorization can be opened for editing without granting approval. The Director should never need to sign off on the activity or quarterly report.

All three linked runs reached analytics. The department submitted without an account, the volunteer registered, the roster showed the student, and the Coordinator reused the verified terminal PDF. The draft was absent from Director Home before endorsement. The endorsed report retained the source upload and a frozen copy. No extra approval was used.

## Measurement boundaries

Desktop Chromium, 1440 × 900. Each run used a fresh local synthetic snapshot with email suppressed. Only the test process's activity clock was advanced for attendance and reporting. One campus, proposal, activity, SDG, volunteer and terminal report. Staff clicks on buttons, links, disclosure controls, radios and checkboxes were recorded in the browser. The [previous audit](STAFF_END_TO_END_CLICK_AUDIT_2026-12-17.md) convention excludes login, starting each leg at the relevant Home, typing, scrolling, field focus, native file selection, dropdown entry and department or volunteer actions. The public URL was opened directly, without a staff Copy link action. Report entry still included five applicability decisions and reasons, source selection and ten result fields. The figures exclude correction branches, bulk processing and CSV export. No application code or live records changed.

## Recount after all four shortcuts

| Stage | Role | Benchmark | After delivery |
| --- | --- | ---: | ---: |
| Prepare and publish university call | Director | 2 | 2 |
| Confirm campus memorandum and open intake | Coordinator | 3 | 3 |
| Review proposal and endorse masterlist | Coordinator | 7 | 7 |
| Review masterlist, save evidence and confirm institutional approval | Director | 3 | 3 |
| Prepare, review and publish activity | Coordinator | 5 | 5 |
| Open Participants and check registration | Coordinator | 1 | 1 |
| Record and save attendance | Coordinator | 3 | 3 |
| Upload terminal PDF, verify it and create draft | Coordinator | 4 | 3 |
| Save and endorse quarterly report | Coordinator | 2 | 2 |
| Review endorsed campus report and open analytics | Director | 2 | 2 |
| **Total** | **Coordinator + Director** | **32** | **31** |

Both Chromium runs reached Q1 2027 analytics. The 32-click run saved attendance during delivery and returned through Home for the terminal PDF. The 31-click run saved accurate attendance after the activity ended, while the roster was still editable. Saving opened Documents directly. This is an existing shortcut when evidence is still outstanding. The report remained private before endorsement in both runs. The Director confirmed institutional approval once in each.

### Endorsement shortcuts

1. **Show the masterlist confirmation beside the endorsement button.** Put the exact saved revision, included count and freeze notice in the readiness panel. Use one explicit **Freeze & endorse to Director** action. Retain the dirty-state and stale-version checks and keep the correction response visible for re-endorsement. This would save one click in the benchmark.
2. **Offer Save & endorse in quarterly report preparation.** Present the version and freeze notice with the action. Apply the edited sections, rerun readiness against the resulting report and endorse in one transaction. If a check fails, keep the edits available for correction and leave the report private. Keep **Save all changes** for work that should remain private. This would save one click when the Coordinator is ready to endorse.
3. **Link directly from the Director’s campus report review to analytics.** Preserve the year, quarter and Director-selected campus scope. This avoids a return through Home in practice. The benchmark excludes that return, so it assigns no click saving to this link.

The first two changes are implemented and verified in Chromium. The benchmark took **30 clicks** (23 Coordinator, 7 Director). The after-delivery route took **29 clicks** (22 Coordinator, 7 Director) when saving attendance opened Documents directly. Both routes retained separate Coordinator endorsements for the masterlist and quarterly report. The quarterly report remained private until endorsement. The Director confirmed institutional approval once, then later reviewed the endorsed quarterly report and opened analytics. Both new endorsement controls fit at 390 px and met the 44 px target height.

The combined terminal verification and draft action now preselects the verified file as a suggestion, with its filename and source activity visible. The Coordinator still records the form decision and can replace or remove the suggested file. Chromium verified that the suggestion survives reload and that the report reaches analytics using the same file. The run recorded **30 clicks** under the same rules, which exclude dropdown selections.

## Staff workflow and returned report audit

The current Chromium benchmark recorded **30 clicks** again (23 Coordinator, 7 Director). A linked results correction through Coordinator Home recorded **34** (25 Coordinator, 9 Director). The four added actions were **Return for correction**, **Fix and resubmit**, **Save & endorse**, and the Director’s review of v2. The benchmarks counted the final analytics action in both routes and excluded the return to Home.

| Stage | Browser observation | What to check with staff |
| --- | --- | --- |
| University call and campus intake | The Director launched the next call from Home. The Coordinator confirmed the campus memorandum and opened intake. The department used the public link to submit a PDF. | Can Coordinators find and share the public link and explain who issues each memorandum? This test opened the link directly and represented campus distribution by confirmation. |
| Proposal and approval | The Coordinator completed three proposal findings and froze the masterlist. The Director’s first missing authorization opened, and evidence save and institutional confirmation took separate actions. | Can staff distinguish a proposal finding, campus endorsement, and institutional approval? |
| Publication, registration and attendance | The Coordinator reviewed the private activity preview, published, opened Participants, and recorded attendance separately. | Can staff tell where to manage registrations and where to record presence? |
| Evidence and quarterly preparation | The verified terminal file appeared as an editable suggestion. The review summary matched the edits and selected file saved by endorsement. | Can staff distinguish reported volunteers, recorded presence, and beneficiaries? The click count omits form choices, field entry, reading and scrolling. |
| Return and correction | The Director entered a specific return reason. The Coordinator could read it on Home and in the revised draft. The existing attachment carried forward in the results-only case. | Does **Fix and resubmit** sound like it immediately sends the report? Can the Coordinator locate the exact field named in the return reason without searching? |
| Revised review and analytics | The prior snapshot stayed intact. The Director could not open the private v2 before endorsement. After endorsement, the revised report opened and the Director used Home to reach analytics. | Can the Director distinguish re-review from institutional approval and get to same-period analytics without backtracking? |

The results-correction route preserved the original frozen version. Version 2 superseded it only on Coordinator endorsement. The Director’s return and subsequent review used the same report workflow and the original single institutional approval remained the only one recorded.

A separate correction run started from the open notification inbox and replaced the report attachment as well as clarifying the results. **Review Campus Records** opened the returned, read-only v1. **Fix and resubmit** opened private v2. That route recorded **35 clicks** (26 Coordinator, 9 Director). Opening the inbox and native file selection were outside the count. The Director’s **Changes since v1** section showed both the edited services text and the old and new filenames. The comparison describes saved fields and file labels. It does not compare file contents.

### UX priorities

1. **Make the correction destination explicit.** Give the notification a specific **Review correction request** label and the Home action a private-draft label, such as **Start correction** or **Open correction draft**. Repeat the return reason beside the endorsement summary and give the Coordinator direct links to results and attachments. Keep the report reference and version in view.
2. **Put same-scope analytics in the Director’s report review.** Preserve the selected reporting year, quarter and campus. This removes the observed trip through Home. The existing benchmark omits that trip.
3. **Observe staff completing the form fields.** Time the review, record wrong turns and requests for help, and check whether staff can explain which version they are sending. Treat the likely hesitation points above as hypotheses until a Coordinator and a Director try the tasks.

### Correction handoff follow-up

The notification now says **Review correction request**. Coordinator Home uses **Start correction** for a returned frozen report and **Open correction draft** for an existing private revision. The quarterly endorsement summary repeats the Director’s reason and has direct links to results and attachments. Director review now links to analytics for the reviewed period and keeps the selected campus filter. Both correction runs opened analytics directly from the revised report.

Chromium verified **34 counted clicks** through Home and **35 from an open inbox**, with the same benchmark exclusions. The direct analytics link removes the trip through Home, which the benchmark already excluded. Both routes preserved the original frozen report, withheld the revised draft from the Director until endorsement, and recorded one institutional approval.

## Field entry and backtracking audit

The current Chromium run measured **30 clicks and 29 manual field entries** on the standard path. The results correction through Home measured **34 clicks and 31 field entries**. The additional entries were the Director’s return reason and the Coordinator’s edit to actual services. The revised draft carried forward the rest of the results and the existing terminal attachment. The Director went directly from reviewed v2 to Q1 2027 analytics.

| Stage | Role | Clicks | Field entries | Friction or opportunity |
| --- | --- | ---: | ---: | --- |
| Publish university call | Director | 2 | 2 | The title, year and reference title were prefilled. The Director entered the target and planning reference ID. Each belongs to the new cycle. |
| Open campus intake | Coordinator | 3 | 2 | The Coordinator entered the commitment and a number of days. Show the resulting Philippine closing date before opening so they can check it against the campus memorandum. The department used the public link without an account. |
| Review proposal and endorse masterlist | Coordinator | 6 | 0 | The findings and freeze action are explicit. Keep the current revision and the PDF visible when deciding. |
| Record evidence and confirm institutional approval | Director | 3 | 4 | The Director entered authority, authorization ID, decision date and confirmation reference. In this example the same ID was entered twice. |
| Prepare, review and publish activity | Coordinator | 5 | 6 | The synthetic proposal supplied no reusable posting fields. Title, description, site, start, end and slots were entered. Readable approved proposal files can already supply some defaults. Show where suggestions came from and what is still missing. |
| Check registration and save attendance | Coordinator | 4 | 0 | Participants and attendance were separate views. If staff routinely switch between them, check whether the difference is clear and whether the link carries the exact activity. |
| Upload and verify terminal evidence, then open draft | Coordinator | 4 | 0 | The verified file was already suggested in the draft. No filename search or second upload was needed in this case. |
| Complete and endorse quarterly report | Coordinator | 1 | 15 | Five form reasons and ten expected/actual results accounted for just over half of the field entries. The saved counts and file choice were visible before endorsement. |
| Review report and open analytics | Director | 2 | 0 | The same-period link opened analytics without a return through Home. |
| **Standard total** | **Both** | **30** | **29** | **Coordinator 23 entries, Director 6** |
| Return, amend and re-endorse | Both | +4 | +2 | Keep the reason and edit links together at the top of the revised draft as well as near endorsement, so staff can jump to the section named in the request. |
| **With correction** | **Both** | **34** | **31** | **Coordinator 24 entries, Director 7** |

### Recommended order

1. **Reduce repeated quarterly entry.** Show which expected values came from the approved proposals and identify missing sources. Existing defaults cover eligible counts, beneficiary groups and planned outcomes when captured. Start with editable, source-backed suggestions for the remaining fields or brief campus reason templates that staff choose per form. Keep actual outcomes, beneficiary counts and reported volunteers tied to their own records. Attendance indicates recorded presence.
2. **Offer the saved authorization ID as an editable confirmation reference** when the saved evidence has one unambiguous ID. The Director still reviews the evidence and confirms once. Leave the field available for a separate confirmation number.
3. **Reduce searching and date conversion.** Show the campus intake deadline as a Philippine date and time. Put **Edit results** and **Edit attachments** beside the return reason on arrival at a correction draft. Keep the summary by endorsement and use the existing Director analytics link.

The field count records a change to a staff text, number or date field in a scripted scenario. It excludes unchanged defaults, dropdown choices, file selection, typing speed, and department or volunteer inputs. The proposal was a synthetic PDF without structured posting data, so readable proposals may take less entry. The correction edited one result and reused its existing file. Both runs kept the original snapshot and the single institutional approval. The revised draft stayed private until Coordinator endorsement. Browser observations identify possible hesitation points. No staff timing or behavior was measured, and no application code changed.

### Source reuse follow-up

The quarterly editor now names the proposal sources for suggested expected values. An editable form reason is available when the included activities have the same recorded decision and reason. A Required reason also needs current verified evidence for every included activity. The Director’s confirmation reference suggests a single shared saved authorization ID. Campus intake shows the Philippine closing time if saved now. The revised draft’s return note has direct links to results and attachments.

Chromium recorded **30 clicks and 28 manual entries** on the same standard case. The Director reused the authorization ID and explicitly confirmed once. A separate correction case with populated proposal and activity records used four proposal values and four recorded reasons. It took **22 manual entries and 38 clicks**. The four explicit reason selections account for the extra clicks compared with the earlier 34-click correction run. The larger typing reduction depends on having those source records. The original report remained frozen and the private revision became visible to the Director on Coordinator endorsement.

## Recorded reason comparison

| Chromium scenario | Coordinator clicks | Director clicks | Manual field entries |
| --- | ---: | ---: | ---: |
| Standard path through analytics | 23 | 7 | 28 |
| Correction with source records, reasons typed manually | 25 | 9 | 26 |
| Same correction fixture, recorded reasons reused individually | 29 | 9 | 22 |
| Same correction with one batch action, projected | 26 | 9 | 22 |

The two correction runs used separate copies of the same fixture, with the same four proposal defaults, form decisions, reason text and correction. The only interaction difference was typing four reasons versus clicking **Use recorded reason** four times. The terminal report reason still needed entry. Field entry counts exclude dropdown choices, file selection, unchanged defaults and typing time. Both routes kept the original frozen report, kept the correction draft private until Coordinator endorsement and used one Director institutional approval.

### Priorities after the rerun

1. **Apply matching reasons once.** Add an optional **Use 4 matching reasons** action that appears once two or more blank reasons match decisions the Coordinator has already selected. Name the affected forms before applying it and keep the current individual controls. Copy only into blank fields. Leave unmatched or unverified reasons for staff entry, preserve explicit decisions and rerun eligibility when the activity scope changes. Include the copied reasons in the pre-endorsement review. This projects **35 clicks and 22 manual entries** for the measured correction, down three clicks from individual reuse.
2. **Make unavailable and remaining reasons clear.** Show which form still needs a reason and, where helpful, why a source suggestion is absent. Matching reasons require agreement across included activities. Required-form reasons also depend on current verified evidence. The current individual copy action can replace text already entered in a field. A batch action should keep that text.
3. **Improve the existing handoffs when source data is available.** Show which approved proposal fields carried into activity preparation and highlight gaps to complete. For multi-proposal masterlists, trial reusing authority, date and authorization ID from one shared document for explicitly selected revisions. Check coverage for each revision and keep the Director confirmation separate. The tested single-proposal case offers no measured saving for batch evidence mapping.

University target, planning reference, campus commitment and deadline still require staff input for the new cycle. The campus closing preview, separate publication preview, direct participant roster, verified terminal suggestion, correction links and same-period Director analytics all continued to work in the browser. The larger effort remains in assembling quarterly reasons and results. The audit measured actions and changed fields on synthetic records. It did not measure staff hesitation or task time. No application code changed.

### Batch reason follow-up

**Use matching reasons** now fills multiple blank reasons after the Coordinator selects the matching form decisions. It shows which forms would be filled, preserves existing reasons, and pauses while there are unsaved changes to the included activities. The review summary displays the resulting reasons before endorsement.

The source-rich correction run verified **35 clicks and 22 manual entries**. One batch action replaced the four individual reuse clicks. The browser also verified that existing reasons, mismatched decisions and forms without suggestions were left alone. The original version stayed frozen, the revised draft stayed private until Coordinator endorsement, and the workflow recorded one institutional approval.

## Post-batch full flow audit

| Chromium path | Coordinator clicks | Director clicks | Manual entries |
| --- | ---: | ---: | ---: |
| Standard path through analytics | 23 | 7 | 28 |
| Source-rich correction through Coordinator Home | 26 | 9 | 22 |
| Same correction with the existing after-delivery attendance handoff | 25 | 9 | 22 |

The source-rich correction reused four proposal values and four reasons. Its **22 entries** include the Director’s return reason and the Coordinator’s changed result. The lower entry count comes from the available source data. The correction itself adds two entries. The **34-click** run saved attendance after the activity ended while the roster was still editable and opened Documents directly. Staff should record attendance when accurate. The handoff only saves a click when its conditions apply.

| Stage | Standard clicks | Standard entries | Remaining opportunity |
| --- | ---: | ---: | --- |
| University call and campus intake | 5 | 4 | The deadline preview removes date conversion. Keep the target, commitment and deadline explicit for the new cycle. |
| Proposal review and masterlist endorsement | 6 | 0 | The findings and freeze action are explicit decisions. Keep the PDF and revision identifiable during review. |
| Institutional evidence and confirmation | 3 | 3 | For larger masterlists, test applying one shared document’s authority, identifier and date to revisions the Director explicitly selects. Check coverage row by row and keep the single confirmation. |
| Activity preparation and publication | 5 | 6 | Show which public posting fields came from the approved proposal and clearly mark blanks. The synthetic PDF supplied no structured posting fields. Keep preview and publication explicit. |
| Registration and attendance | 4 | 0 | The tested roster and attendance actions were separate. The optional post-delivery transition saves the later trip from Home to Documents. |
| Terminal evidence and quarterly draft | 4 | 0 | Uploading a required file cleared an existing reason on a seeded activity decision, preventing reuse downstream. |
| Quarterly preparation and endorsement | 1 | 15 | Expose any form still missing a reason after batch reuse, with a direct link to the field. Reuse only verified or explicitly recorded information for results. |
| Director review and analytics | 2 | 0 | The direct same-period link worked. Both correction runs preserved v1 and withheld v2 until Coordinator endorsement. |

**First fix to test:** Preserve an existing reason when an upload leaves an activity’s applicability decision Required. Keep the reason separate when applicability changes. The audit seeded a reason on the existing terminal decision and observed that the real upload cleared it. Once the new file is verified, a valid carried-forward reason can qualify for the current batch and avoid one manual entry in a case like this. The single Director institutional approval stays in the masterlist flow.

**Also surface missing reasons before endorsement.** In the same source-rich correction scenario, submitting with the terminal reason blank produced the message “Reopen the page and check your entries.” The app retained the other edits and kept the draft private. Filling only the missing reason then succeeded. That retry brought the run to **36 clicks and 22 entries**. Name the affected form beside **Save & endorse** and link directly to its reason field. Keep the existing server readiness check.

The comparison uses disposable synthetic records. Click totals exclude login, returning to Home, dropdown selection, native file selection and department or volunteer actions. No user timing was measured and no application code changed.

### Evidence reason and endorsement follow-up

Uploading or replacing a file now keeps its recorded reason when the form was already **Required**. When an upload changes applicability to Required, the previous decision’s reason is cleared. The new file still needs its own verification. With the preserved terminal reason in the synthetic source record, the existing batch copied five reasons and the correction run took **35 clicks and 21 manual entries**.

The review beside **Save & endorse** now lists each selected form that has a blank reason and links to its exact input. In the browser, the mobile link focused the terminal reason. Attempting to endorse with the reason blank focused the same input and sent no draft submission. The draft kept its edits and stayed private. After the Coordinator filled the reason, endorsement, correction and analytics completed with one Director institutional approval.

## Shared approval evidence audit

Fresh Chromium reruns recorded **30 clicks and 28 manual entries** for the full standard path and **35 clicks and 21 manual entries** for the correction with the preserved terminal reason. The original report stayed frozen, the revision stayed private until Coordinator endorsement, and the Director opened analytics directly. Each path recorded one institutional approval.

The larger fixture used six endorsed proposal revisions in one campus masterlist. One synthetic authorization covered five revisions. The sixth, a v2 proposal, used a separate document, authority, ID and date. The comparison starts at Director Home with evidence ready and ends at institutional confirmation.

| Director evidence workflow | Counted clicks | Manual entries | File uploads | Shared document selections |
| --- | ---: | ---: | ---: | ---: |
| Existing per-revision attachments | 8 | 19 | 6 | 0 |
| Existing shared document | 10 | 20 | 2 | 5 |
| Shared document with test-only metadata prefill | 10 | 8 | 2 | 5 |

The shared upload reduced duplicate file selection. Staff still entered authority, ID and date per row, and the shared document needed its own reference. The test-only prefill read the saved authority, ID and date from the first mapping of that same document on the same masterlist, then copied them into four blank rows after the document was explicitly selected. The Director saved each row and entered the separate authorization and confirmation reference explicitly. The real server saved six exact revision records and recorded one masterlist confirmation. Five of six covered revisions left confirmation disabled in the browser. The two approval IDs also left the confirmation reference blank.

Start with same-document suggestions for blank inputs after the Director explicitly selects that document. Keep the fields editable, and offer suggestions only when prior mappings for the document on that masterlist agree. This saves 12 field entries in the tested case and preserves the existing evidence saves and final confirmation. Grouped evidence saves could reduce repeated submission actions later, but the number of revision-selection clicks needs a separate benchmark. File and dropdown selections are listed separately under the existing counting rules. All work used disposable records, and the prefill was simulated in the browser without application code changes.

### Shared approval prefill follow-up

The implemented prefill reproduced **10 clicks, 8 manual entries, 2 uploads and 5 shared-document selections** for the six-revision Director stage. Selecting the document filled blank authority, identifier and date fields only when saved mappings for that document on the same masterlist agreed. A separate browser check verified that switching documents removed untouched suggestions, preserved manual edits and skipped prefill when saved mappings disagreed. The six-revision run saved all six evidence rows and recorded one institutional confirmation.

### Grouped evidence save audit

The full Chromium rerun reached analytics in **30 clicks and 28 manual entries** on the standard path and **35 clicks and 21 manual entries** on the correction path. Each run recorded one Director institutional approval. The Coordinator’s revision stayed private until it was endorsed.

The six-revision comparison used the same fixture and began at Director Home. One shared document covered five v1 revisions. The remaining v2 revision required separate evidence. In the prototype, the group controls were visible after the shared upload.

| Director workflow through institutional confirmation | Clicks | Manual entries | File uploads |
| --- | ---: | ---: | ---: |
| Existing per-revision saves with shared prefill | 10 | 8 | 2 |
| Grouped save with five individual selections | 11 | 8 | 2 |
| Grouped save with Select all uncovered and one exclusion | 8 | 8 | 2 |

The grouped control reduced five evidence saves to one staff action. Selection determined the net result. Five checkboxes and one save took six actions. Selecting all uncovered, excluding the separately authorized revision and saving took three. A separate click to open the group controls would reduce the two-click saving to one. Clicking a group action is appropriate only after the Director checks which exact revisions the document covers.

The prototype submitted the five existing per-revision requests from one test-only control. The server recorded the exact five selected mappings. Confirmation stayed disabled at five of six covered. The Director saved the sixth with its separate authorization, then confirmed once. A production grouped endpoint would need to validate the exact revisions and current endorsed masterlist before saving the whole selection in a single transaction. Existing evidence should remain outside the default selection. No application code changed.

### Grouped evidence save follow-up

The implemented group used one request and one transaction for the selected evidence rows. The form started with nothing selected. **Select all uncovered revisions** selected rows without existing evidence, and the Director excluded the v2 revision with separate authorization. Chromium measured **8 clicks, 8 manual entries and 2 uploads** for the six-revision Director stage. The group saved five exact revisions. The Director saved the sixth separately and confirmed institutional approval once. Regression tests verified that stale selections and selections containing an existing evidence record leave the whole group unsaved.

## Post-grouped-save workflow audit

| Browser path | Clicks | Manual entries |
| --- | ---: | ---: |
| Standard flow through analytics | 30 | 28 |
| Standard flow with a readable, labeled proposal PDF | 30 | 18 |
| Source-rich report correction through Home | 35 | 21 |
| Six-revision grouped Director stage only | 8 | 8 |

The readable PDF contained labeled title, public description, location, start, end and volunteer slots. Activity preparation carried all six fields into the existing preview. Four planned report fields also carried forward: beneficiaries, beneficiary groups, volunteers and outcomes. Expected services and actual results still needed entry. This case exercised existing behavior with a deliberately labeled synthetic PDF. It does not estimate savings for scanned or unlabeled proposals.

Make the existing proposal prefill easier to trust. Show which fields came from the approved revision and which still need input, and give departments a sample PDF layout with the recognized labels. Keep the Coordinator’s publication review and report decisions explicit. The correction rerun preserved the original report and kept the revision private until the Coordinator endorsed it. The Director’s same-period analytics link worked and each path recorded one institutional approval.

In the six-revision fixture, a test-only form put the new shared upload beside its revision selection. One **Save evidence for selected revisions** action triggered the existing upload and grouped-save requests. The Director stage took **6 counted clicks and 8 manual entries**. This removed **Add shared approval document** and **Save shared document** from the current 8-click route, using the same exclusions for native file selection. The separate v2 revision stayed uncovered until the Director saved its own evidence. The Director confirmed all six once.

A production inline upload would need one transaction for the new document record and the selected revision mappings, with cleanup of the uploaded file if validation or persistence fails. Retain the option to choose an existing shared document. The inline form above was a browser prototype on disposable records. No application code changed.

## Audit after inline PDF upload and proposal field labels

| Chromium run on the current app | Coordinator clicks | Director clicks | Total | Manual field entries |
| --- | ---: | ---: | ---: | ---: |
| Standard, unlabeled proposal | 23 | 7 | 30 | 28 |
| Standard, readable PDF with activity and planning fields | 23 | 7 | 30 | 18 |
| Standard, same readable PDF with `SDGs: 4` | 22 | 7 | 29 | 18 |
| Returned report through Coordinator Home | 26 | 9 | 35 | 21 |
| Six-revision grouped evidence and confirmation only | — | 6 | 6 | 8 |

The standard paths ran from the Director’s annual call through campus intake, proposal review, masterlist endorsement, institutional confirmation, activity publication, registration, attendance, terminal evidence, quarterly endorsement, and same-period analytics. The correction run changed actual services and reused the verified terminal file. The original report stayed frozen. The correction draft appeared in the Director’s queue after Coordinator endorsement. Every run recorded one institutional approval.

The inline PDF was saved for five selected revisions in one request. The excluded v2 row stayed uncovered until the Director saved separate evidence. The six-revision stage used two file selections and skipped the standalone shared-file save. In activity preparation, the readable PDF supplied six posting fields. The review panel showed their proposal source and called out category, partnership status, and SDG when missing. Adding the explicit SDG line preselected SDG 4 and left the existing proposal review and publication actions in place.

| Remaining improvement | Evidence | Safeguard |
| --- | --- | --- |
| Offer a sample proposal PDF with the supported labels, including SDGs | The current app went from 30 to 29 clicks with an explicit SDG. Readable proposal fields saved 10 manual entries compared with the unlabeled fixture. | Keep the existing review and editable values. |
| Suggest matching reasons as each explicit form decision is selected | A browser-only simulation reached 34 clicks and 21 manual entries on the 35-click correction fixture. The benchmark saved one click during the original report preparation. | Use only blank reasons with an exact match from the current activity set. Identify the source, preserve edits, and refresh eligibility if the activity set or evidence changes. |
| Suggest the authorization ID as the shared PDF reference | A browser-only simulation kept the six-click route and reduced manual entries from eight to seven when the two references were the same. | Keep the reference editable for documents with a distinct identifier. |

Runs used isolated synthetic data and follow the existing counts, which exclude dropdown choices, native file selection, Home resets, and department and volunteer actions. The proposed interface changes were simulated only in the browser.

## Audit after the sample PDF and both editable suggestions

| Current Chromium path | Coordinator clicks | Director clicks | Total | Manual entries |
| --- | ---: | ---: | ---: | ---: |
| Standard using the downloadable sample PDF | 22 | 7 | 29 | 20 |
| Same single-revision correction benchmark as before | 25 | 9 | 34 | 21 |
| Same correction when attendance is saved after the activity ends | 24 | 9 | 33 | 21 |
| Six-revision grouped evidence and confirmation only | — | 6 | 6 | 7 |
| Sample PDF, six-revision masterlist and returned report in one run | 26 | 12 | 38 | 19 |

The downloadable sample supplied seven activity fields, including SDG 4, and two planning estimates. The existing report fixture with a richer PDF also supplied beneficiary groups and outcomes, which accounts for its lower entry count. The full six-revision run used the sample, saved the inline shared PDF for five exact revisions with the suggested reference, and saved distinct evidence for the excluded v2. One activity reached publication and quarterly reporting. The integrated run includes the extra actions needed to assemble and review the larger masterlist.

In the correction path, selecting the five decisions filled the matching blank reasons and removed the separate batch action during the first endorsement. The Director returned the report with a reason, and the Coordinator edited actual services and re-endorsed with the existing terminal attachment. The original snapshot stayed frozen, and the revised draft stayed private until endorsement. The Director opened analytics for the report's year and quarter. Each run used one institutional approval.

The 33-click current path used the existing Documents handoff when attendance was saved after the activity ended. The 34-click path recorded attendance during the activity and returned to complete evidence later.

### Next savings tested

1. **Upload the first terminal PDF as soon as the Coordinator chooses it.** A browser-only simulation submitted the existing Save file action after file selection and reached the separate verification preview. This saved one click on the same correction path. Use an explicit **Choose and upload terminal PDF** label, show file-specific progress and errors, and keep the existing staged replacement and verification actions.
2. **Suggest recorded attendance in the blank reported-volunteers field where it represents the reportable total.** The simulation applied the existing recorded-present action to the blank field, which saved one manual entry. Show the attendance source and keep the value editable. Leave the field blank for manual review when attendance is incomplete or the recorded count covers a different population.

The combined simulation on the 34-click fixture took 33 clicks and 20 manual entries. With the existing after-activity Documents handoff, the simulation took 32 clicks and 20 entries. The audit used the same click-counting exclusions as the prior runs. The simulations used the actual save and verification routes with synthetic records. Staff task time and live usage were outside the audit.

## Audit after upload on selection and the volunteer-count suggestion

| Current Chromium path | Coordinator clicks | Director clicks | Total | Manual entries |
| --- | ---: | ---: | ---: | ---: |
| Standard through analytics with the downloadable sample and eligible attendance | 21 | 7 | 28 | 19 |
| Correction through Home with attendance saved during the activity | 24 | 9 | 33 | 20 |
| Same correction with attendance saved after the activity ends | 23 | 9 | 32 | 20 |
| Six-revision Director evidence stage with one exclusion | — | 6 | 6 | 7 |
| Six-revision Director evidence stage with one PDF covering every revision | — | 4 | 4 | 3 |

The first terminal PDF uploaded on selection and remained unverified until the Coordinator chose **Verify & create Q1 draft**. Closed volunteer attendance supplied one editable reported-volunteer count. The one-click difference between the correction runs was **Complete evidence**, which the existing after-activity attendance handoff bypassed. Returned v1 remained frozen. The Director could open v2 after Coordinator endorsement and reached same-period analytics. Each run recorded one institutional approval.

The standard and correction runs began at the Director's annual call and followed campus intake, proposal review, masterlist confirmation, activity publication, volunteer registration, attendance, terminal evidence, quarterly endorsement, and analytics. The correction added the Director's return, the Coordinator's revised draft and endorsement, and the Director's review of v2. The isolated grouped evidence comparisons measured from opening Director review through confirmation.

### Next savings

1. **Offer Save evidence for all 6 uncovered revisions.** In the all-covered fixture, an explicitly labeled browser prototype replaced **Select all uncovered revisions** plus the grouped save with one action. The Director stage went from four clicks to three and retained one final confirmation. In a mixed-coverage masterlist, the Director still needs revision selection and separate evidence for exclusions. Show the exact eligible revisions and validate them at save time.
2. **Suggest actual results from explicit labels in a verified terminal PDF.** A browser prototype copied actual beneficiaries, beneficiary groups, services and outcomes from a synthetic PDF verified for the included activity. On the 33-click correction fixture, manual entries fell from 20 to 16. The Coordinator still corrected the services entry and endorsed v2. Offer the suggestions only when the current verified source contains clear values, cite the filename, keep results editable, and leave ambiguous, conflicting, and multi-activity totals for review.

The proposed shortcuts were tested in the browser with the app's existing save routes and isolated synthetic records. The counts exclude dropdown choices, native file selection, Home resets, and actions by departments and volunteers.
