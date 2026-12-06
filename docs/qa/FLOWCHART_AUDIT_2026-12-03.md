# Flowchart-to-system audit — 3 December 2026

Reference: [Flowchart New.pdf](<C:/Users/arlro/Desktop/Flowchart New.pdf>), all four pages. The PDF is the requested comparison reference, not an instruction to change business rules. The original 3 December audit changed no application code or rehearsal records. Its findings and test counts below are dated evidence; use the current ledger for remediation status.

## Current remediation ledger — 4 December 2026

**12 fixed, 4 resolved by policy** across the original F1–F16.
“Fixed” means the identified defect has an implementation and relevant recorded
verification; it does not certify every screen or external institutional action.
No application changes or new tests were performed for this ledger update.

Published release: `13786c6`, verified on **origin/New-Flow** and
**thesis/New-Flow**. The revised masterlist membership follow-up is local and
uncommitted. Rehearsal and release evidence:
[Demo rehearsal — 4 December](DEMO_REHEARSAL_2026-12-04.md).

| Finding | Current status | Implementation, decision and verification |
|---|---|---|
| F1 — Publication approval bypass | **Fixed — published** | `hub_activity.validate_draft` rejects missing confirmed proposal context; `workspace.publish_draft` rechecks it. `test_unlinked_legacy_posting_cannot_publish` covers the bypass; valid form fixtures now link confirmed proposals. |
| F2 — Stale proposal revisions | **Fixed — published; membership follow-up local** | `_current_revisions` compares selected revisions against the global latest revision for each receipt. Membership and endorsement validate again. Stale selection/endorsement regression passes. Local follow-up shows carried endorsed revisions in the revised editor, allows current accepted replacements, rejects invalid mixed selections, and preserves original membership. Three focused tests passed; the new retain/replace case passed again after final scoping. |
| F3 — Endorsement bypasses report readiness | **Fixed — published** | `hub_reports.endorse` validates recorded form requirements, applicable quarterly results, and the non-excluded activity set before freezing. Required-document/results rejection tests and the two-campus replay cover this. |
| F4 — Terminal report requirement | **Fixed — published** | `hub_reports.evidence_gaps` requires an uploaded required terminal report or an explicit reasoned N/A decision. Applies to readiness, quarterly eligibility and endorsement revalidation. Photo-only/no-decision regression passes. User chose “require it or a reasoned N/A.” |
| F5 — Frozen version says Draft | **Fixed for new endorsements — published** | Endorsed status/time/actor are assigned before snapshot construction. Regression checks database/frozen identity and timestamp. Previously frozen historical records have not been silently rewritten; historical metadata remediation remains a separately scoped decision if those records are used. |
| F6 — Unknown beneficiaries become zero | **Fixed — published** | Frozen encounters remain unknown when an included item lacks its count; explicit zero remains zero. Mixed known/missing/zero regression passes. Consolidation keeps nonnumeric or N/A reported-volunteer values unknown. |
| F7 — Negative findings allow acceptance | **Resolved by user policy** | User chose “Keep findings advisory.” Negative findings are therefore not a mandatory acceptance veto. Existing acceptance behavior is retained. Explicit advisory wording in the review screen remains a disclosure follow-up, not an unapproved blocking rule. |
| F8 — Participation history state mismatch | **Fixed — published** | History label and Completed/Confirmed filtering use ended published activity plus recorded presence consistently with verified participation. `test_history_completed_filter_uses_verified_participation` covers it. Registration itself remains distinct from attendance. |
| F9 — Campus memorandum step | **Resolved by user policy** | User chose “Treat memorandum distribution as outside the app.” Recording a campus memorandum is not a prerequisite to opening submission. Institutional distribution remains external; clarify this boundary in help/copy if needed. |
| F10 — Director final rejection mismatch | **Resolved by user policy; return path fixed** | User chose return for correction and re-endorsement. [Updated Director PNG](director-workflow-updated.png) documents that branch; the original supplied PDF was not overwritten. Return redirect, scoped notification, version creation and required audited correction response are in `13786c6`. Local membership follow-up completes editing the carried revisions. |
| F11 — Attendance correction after end | **Resolved by user policy** | User chose “Keep attendance locked after end.” No reopening/correction route will be added under this decision. A missed mark can still prevent report readiness; this is an accepted consequence, not a fixed ability to repair it. Ongoing-only writes and ended lock were tested and rehearsed. |
| F12 — Draft labeled Report Ready | **Fixed — published** | `api_v1_activities.workspace_activities` gives non-approved lifecycle precedence over ended/readiness calculations. Drafts remain drafts and are excluded from quarterly eligibility. |
| F13 — Approval/return notification links | **Fixed — published** | Structured workflow notifications identify the relevant masterlist. Coordinator decoding permits their campus draft/returned records; Director access remains endorsed/confirmed-only. Consolidated E2E checks authorized notification destinations. |
| F14 — External attendance wrong operation | **Fixed — published before final release** | Current and fallback React forms include `action=attendance` and `workspace_view=1`. Route tests and the local replay saved external attendance, including seven participants across pages. |
| F15 — Misleading Not marked clearing | **Fixed — published** | Blank option is shown only for an unrecorded entry. Blank POST preserves existing attendance. Template regression and browser roster checks cover the behavior. |
| F16 — Roster filters missing after migration | **Fixed — redirect follow-up local** | Current workspace filters remain published. Local `roster_workspace_url` now maps legacy `q`/`volunteer_search` to `roster_q`, preserves valid attendance/registration filters and external roster choice, and maps legacy page ordinal to `detail_page`. Roster API clamps excessive pages to available results. Registration filter has a visible control and clear action. Redirect/API tests cover five-row page 2, empty results, invalid values and cross-campus refusal: 2 passed. TypeScript/build/whitespace checks pass; no new browser verification is claimed. |

### Remaining work in order

1. **P1 fixed locally:** proposal timeline reads exact proposal ID/version,
   campus and call membership. Endorsed/confirmed steps show recorded dates;
   returned and revised drafts show correction/re-endorsement pending. New
   revisions cannot inherit old completion, and Director DTOs hide draft work.
   Five regression cases, TypeScript, React build and whitespace checks pass.
   Source review used current Web Interface Guidelines and Modern Web Guidance;
   fresh browser verification remains unavailable in this chat.
2. **Publish local follow-ups when requested:** fresh headless Chromium checks
   now pass for correction/replacement/re-endorsement, five-row roster pagination,
   combined filters and confirmed proposal progress. Browser checks found and
   fixed missing filter parameters in React API requests and stale confirmed
   Coordinator masterlist labels/actions. Ten focused route cases pass, as do
   TypeScript/build/whitespace checks. See the follow-up browser verification in
   the rehearsal document. These changes remain local/uncommitted.
3. **Finish policy disclosure:** explicitly describe advisory proposal findings,
   external memorandum distribution, and the post-end attendance lock in the
   relevant review/help screens. This changes explanations, not the accepted rules.

Optional/out-of-scope: the separate prototype volunteer API can still show “Open
for joining” after signup. The prototype is not the delivery UI. Resolve it only
if that surface enters demo scope. PDF-versus-DOCX acceptance, optional call
receipt acknowledgment, and record-versus-issue institutional authorization
remain documented diagram/system differences; no new policy was inferred here.

### Verification boundaries

- The release's affected regression run initially had 98 passed, 11 failed and
  3 expected failures. Corrected fixture/legacy-route assertions were checked in
  focused reruns (41 passed, then the last 2 cases passed); the additional
  correction-response test passed separately. This does not replace the original
  audit's wider 178-case run or imply every originally failing suite was rerun.
- The three expected failures in `test_registration_ui.py` cover retired
  cancellation-request form, notification/review and conflict-insert paths. They
  are not three newly discovered active demo blockers.
- TypeScript and React build pass. Current local membership changes also pass
  TypeScript/build/whitespace checks. No new browser check is claimed for that
  follow-up or the calendar loading cleanup.
- Rehearsal used synthetic records in a copied SQLite database, route clients
  and selected browser checks. Activity schedules were moved to simulate time
  passing; the complete creation wizard was not manually filled end to end.
  External submission references were explicitly REHEARSAL, stored locally.

## Original audit result — 3 December 2026

The main chain exists: released call → public departmental submission → campus review → endorsed masterlist → recorded institutional authorization → activity → registration/attendance/evidence → endorsed campus report → Director analytics/consolidation. It is **not yet consistently enforced across every entry point and branch**. The principal gaps are alternative publication paths, stale proposal membership, report readiness gates and frozen report accuracy.

Legend: **Connected** = traced implementation; **Gap** = missing/inconsistent behavior; **Decision** = diagram and implemented policy differ; **External** = physical or institutional action the application records but does not perform. Connected does not mean every UI permutation was manually exercised.

## Structure and patterns

- Flask routes own mutations; React workspaces call authorized read APIs. Public submission uses campus-call and receipt tokens without Department accounts.
- Campus and role checks constrain staff operations. Proposal revisions, masterlists, report versions and workflow records preserve history.
- Institutional authorization is mapped to exact proposal revisions. Activity publication has a separate guard in the new proposal-driven flow.
- Published activity lifecycle, scheduled delivery, attendance, evidence and reported outcomes are separate data. Elapsed time derives delivery completion; it does not prove physical delivery.
- Analytics separates live operational records from frozen endorsed report figures. Consolidation saves selected source versions. A review/verification action records a human review; it is not external document authentication or proof of impact.

## Every flowchart node and branch

### Director and annual-call handoff — pages 1–3

| ID | Diagram node or branch | Result | Implementation/evidence |
|---|---|---|---|
| D1 | Login → Director dashboard | Connected | `app/routes/auth.py:129`; `app/__init__.py:467`; role dashboard routing. |
| D2 | Create and release memorandum | Decision | `app/routes/simple_hub.py:335`; release stores annual-call record, title/target. Physical memorandum upload was intentionally removed at `:275–277`; do not present a missing file as supplied. |
| D3 | Distribute to campus coordinators | Connected | `_publish_call`, `simple_hub.py:315–329`, creates campus calls and sends notifications. |
| C1 | Coordinator receives Director memorandum | Connected/partial | Released call visible; `call_initialize :463–469`. Explicit receipt acknowledgment is optional rather than a mandatory transition. |
| C2 | Create campus/departmental memorandum | Gap | `call_commitment :416–436` supports an optional file, but current `CoordinatorCallBoard`, `ui/proposals/main.tsx:560`, does not expose this step. Legacy `CallActions :418–419` does. |
| C3 | Set submission deadline → open portal | Connected, ordering gap | `call_open`, `simple_hub.py:475–535`; validates opening/deadline, but does not require campus memorandum or acknowledgment first. |
| C4 | Receive submitted proposals | Connected | `hub_public.py:142–149` persists submission and notifies scoped campus coordinators; submissions board exposes the queue. |

### Department without an account — pages 1 and 4

| ID | Diagram node or branch | Result | Implementation/evidence |
|---|---|---|---|
| P1 | Receive call/access public submission link | Connected/external distribution | `app/routes/hub_public.py:122–129`; coordinator copies/distributes the public URL; no Department login required. |
| P2 | Submission still open? No → unavailable/end | Connected | `hub_public.py:126–129` returns unavailable (410) for closed/not-yet-open calls. |
| P3 | Open? Yes → enter department information | Connected | `_validate`, `hub_public.py:78–106`; call fixes campus context, verifies selected campus unit and required contact/email. |
| P4 | Upload proposal PDF | Decision | `hub_public.py:135–140`, `activity_workflow.py:56`; accepts PDF **or DOCX**. Diagram says PDF only. |
| P5 | Required fields incomplete → return to form | Connected | `hub_public.py:133–158`; validation rejects missing/invalid required values. Title/planning alignment are optional in current short form. |
| P6 | Required fields complete → submit | Connected | Stored proposal and private descriptor, scoped to the public call. |
| P7 | Submission confirmation → forwarded to Coordinator | Connected | Receipt/status URL plus coordinator notification, `hub_public.py:142–149`. |
| P8 | Returned proposal → correct/resubmit | Connected, policy limit | `hub_public.py:181–231` retains revisions and uses receipt token; correction requires both the correction window and main call to remain open. |

### Coordinator review and Director authorization — pages 1–3

| ID | Diagram node or branch | Result | Implementation/evidence |
|---|---|---|---|
| M1 | Valid proposal? Yes → accept | Policy/gate gap | `simple_hub.py:617–628` records validity findings but accepts even when campus ownership, completeness and alignment findings are false. Decide whether findings are advisory or mandatory. |
| M2 | Invalid → return/reject → review loop | Connected | Return at `:697–726` requires notes, deadline and PDF replacement decision. Coordinator rejection at `:733–749` requires a reason. |
| M3 | Accepted proposal → consolidate masterlist | Connected with stale-version gap | `proposal_include :635–670`, `masterlists :755–783`, `masterlist_items :790–826`. Some membership routes fail to check globally newest revision. |
| M4 | Endorse masterlist → Director receives | Connected with missing revalidation | `masterlist_endorse :843–864` changes status and notifies Director; it does not revalidate newest membership before endorsement. |
| M5 | Director reviews proposal PDFs | Connected | `api_v1_proposals.py:399–444`; protected document links and authorization matrix, restricted to endorsed/confirmed records. |
| M6 | Director approves? Yes | Decision | `confirm_approval`, `simple_hub.py:988–1017`, confirms a batch only when exact revisions have recorded institutional authority/reference/date/document coverage. It records external authorization rather than issuing it. |
| M7 | Director approves? No → reject proposal | Diagram mismatch | Director returns a masterlist at `:870–887`; a draft batch revision is created. There is no final per-proposal Director rejection action. |
| M8 | Coordinator marks Director-rejected proposal rejected | Gap as drawn | Returned batch retains proposal states; Coordinator final reject route only accepts submitted/returned proposal states. This cannot be followed literally after a Director batch return. |
| M9 | Notify Coordinator → receive approval | Connected, weak next link | `simple_hub.py:1012–1016` and `:883`; notification is received, but plain-text `masterlist` notifications lack contextual record links (`notifications.py:39–91`). |

### Activity preparation, volunteer and attendance — pages 1–3

| ID | Diagram node or branch | Result | Implementation/evidence |
|---|---|---|---|
| A1 | Approved proposal → create activity details | Connected on new path | `simple_hub.py:1042–1070`, `hub_activity.py:20–58`; campus-owned confirmed exact proposal revision is prefilled. |
| A2 | Create/publish activity | Gap across entry points | New publish at `simple_hub.py:1128–1148` rechecks confirmation. Legacy `/workspace/create/1` can publish without a linked confirmed proposal. See F1. |
| V1 | Has account? No → create account | Connected | `auth.py:354–518`; profile, campus, password and policy consent; signup forces Volunteer role. |
| V2 | Existing account/created account → login/dashboard | Connected | `auth.py:129`; `events.py:395`; role dispatch in `app/__init__.py`. |
| V3 | Browse published activities → details | Connected | `events.py:213–286`; unpublished activity IDs unavailable. Listing has schedule/capacity policy; zero slots intentionally means unspecified/unlimited on direct detail, not closed. |
| V4 | Interested? No → return to browsing | Connected | Detail/list return links; GET does not create a registration (`templates/events/opportunity_detail.html:6`). |
| V5 | Interested? Yes → register | Connected | `events.py:289–372`; consent, role, date, publication, capacity and duplicate checks, then confirmed registration and confirmation. |
| V6 | Coordinator manages registrations | Connected | `coordinator.py:508–575`; campus roster/search and attendance. Signup auto-confirms after consent, rather than a separate Coordinator acceptance queue. |
| A3 | Conduct/Volunteer participates | External | Physical activity happens outside the system. Schedule/attendance are records, not automatic proof. |
| A4 | Record attendance | Connected, strict window | `coordinator.py:582–636`, `activity_workflow.py:17–21`; ongoing-only writes with final timing/ownership recheck. |
| A5 | Complete activity | Decision | End time moves the calculated stage to reporting; no separate completion approval button (`api_v1_activities.py:92,123–128`). |
| A6 | Upload narrative/terminal report | Connected action, eligibility gap | `coordinator.py:667–729`, activity Documents UI; uploads/N/A decisions and review are connected, but quarterly eligibility does not require a terminal report specifically. |
| V7 | View participation history | Connected with inconsistent completed state | `workspace.py:1834–1877`, `event.py:234–243`, `templates/workspace/registrations.html:9–13`; recorded present/ended can be verified while raw history remains Confirmed. |

### Campus reports, privacy and analytics — pages 1–3

| ID | Diagram node or branch | Result | Implementation/evidence |
|---|---|---|---|
| R1 | Generate quarterly report | Connected with readiness gap | `hub_reports.py:105`, `hub_reports.eligible_activities :112–121`; ended/published/campus/quarter plus gap helpers. Photo-only evidence can qualify. |
| R2 | Review data/results/attachments | Connected | Report opens beneath list; Summary, Activities & evidence, MOV index and draft editor. Draft-only additional-ready-activity inclusion revalidates scope/readiness. |
| R3 | Endorse? No → save private → review again | Connected | Draft records and draft editing stay campus-private. Director read APIs exclude them (`api_v1_reports.py:55–76`, `hub_reports.py:34–43`). |
| R4 | Endorse? Yes → submit to Director | Gap in mandatory checks | `hub_reports.py:585` freezes and endorses without validating missing required report documents/results or rechecking activity eligibility. Explicit missing-required-document reproduction succeeded. |
| R5 | Director receives endorsed quarterly reports | Connected | Endorsement notification and role-scoped report workspace; saved source records available to Director. |
| R6 | Review campus accomplishments | Connected with snapshot accuracy defects | Summary, source links and exports exist. XLSX snapshot status can still say Draft and frozen endorsement date can be absent; missing beneficiary values become zero. |
| R7 | Consolidated analytics | Connected, input quality limited | `hub_analytics.py:289–427`; frozen current versions, overlap handling, live/endorsed distinction. Director saved consolidation validates source period/status/version, deduplicates activities and preserves source versions (`hub_reports.py:282–405`). |
| R8 | Evaluation and decision-making → end | Human decision supported | Overview, Comparisons, Needs Attention and saved executive package expose measures/sources/limits. They do not infer impact, unique beneficiaries or predictive conclusions. |

Submission to OVPREI and receipt tracking are implemented additions beyond this PDF: endorsement → submission reference/date → separate receipt/evidence review. Printing/exporting does not submit a package.

## Prioritized findings and concrete fixes

### F1 — P1: Alternative publication bypasses confirmed institutional approval

`/workspace/create/1` can initialize an unlinked full proposal (`app/routes/workspace.py:451–466`). `validate_draft` returns no linked proposal when its identifier is absent (`app/services/hub_activity.py:20–24`). The posting route passes `draft=bool(linked_proposal)` (`app/routes/proposal.py:215–259`), so an unlinked posting can become lifecycle `approved` (`workspace.py:607–611`) and publish directly.

**Effect:** the diagram's Director/institutional-approval prerequisite is not universal. Require a confirmed exact proposal on every publication route, or formally define a separately authorized, audited legacy-exception workflow. Code trace finding; the new proposal-driven path is correctly guarded.

### F2 — P1: An older proposal revision can enter and pass masterlist endorsement

`_current_revisions` compares only selected rows (`app/routes/simple_hub.py:136–143`). Bulk masterlist creation/items use it (`:764–767`, `:796–800`), and endorsement (`:843–864`) has no global newest-revision check.

**Isolated reproduction (proposal review agent):** accepted v1 + submitted v2 for the same receipt; select v1 alone → create returns 302, stores v1, endorse also returns 302. Individual proposal inclusion correctly blocks this case. Revalidate global newest revision for every membership mutation and again before endorsement.

### F3 — P1: Report endorsement bypasses an explicitly missing required document

`app/routes/hub_reports.py:585` calls `build_frozen`, updates status and commits; it never runs the readiness checks shown by the UI. An isolated draft with `terminal_report: required` but no document and blank results still returned 302 and became endorsed.

Enforce report form applicability, required uploads and the agreed result requirements server-side; revalidate the non-excluded activity set immediately before freezing. Block atomically with actionable errors. Keep "not applicable" as an explicit reasoned decision.

### F4 — P1/P2: Quarterly eligibility does not enforce the diagram's terminal/narrative step

`evidence_gaps` (`app/services/hub_reports.py:90–99`) checks only forms already marked required, otherwise accepts any milestone. Isolated photo-only ended/published activity returned no evidence gaps and entered eligible quarterly activities without a terminal report.

Define whether terminal/narrative evidence is mandatory or can receive an authorized N/A decision, and check unrecorded applicability explicitly. Apply the same rule to activity readiness, draft generation/addition and report endorsement.

### F5 — P2: Frozen endorsed-report exports can still identify the version as draft

The endorsement route builds the snapshot **before** assigning `status='endorsed'` and `endorsed_at` (`app/routes/hub_reports.py:590–594`). `build_frozen` copies the earlier values (`app/services/hub_reports.py:257–258`); XLSX reads the frozen status and PDF/XLSX read the frozen endorsement timestamp. Isolated result: database status endorsed, frozen status draft, frozen endorsed timestamp null.

Set endorsement identity before snapshot construction within the transaction, then assert consistent report/API/PDF/XLSX identity. Do not silently rewrite previously endorsed snapshots; choose an explicit historical metadata correction policy.

### F6 — P2: Missing beneficiary input is frozen as zero

`app/services/hub_reports.py:265` sums `beneficiary_encounters or 0`. Isolated result: item input None → endorsed total 0. That zero feeds official summaries/analytics and contradicts the system's missing-data explanation.

Preserve unknown totals when included activities have missing counts, or require explicit complete values before endorsement. Distinguish recorded zero from missing. Test mixed known/missing data as well as overlapping reports.

### F7 — P2/policy: Negative validity findings do not block proposal acceptance

`simple_hub.py:617–628` records findings then accepts. An isolated POST with campus_owned=no, complete=no, aligned=no returned 302 and accepted status. Existing E2E tests intentionally accept incomplete findings, so this is a business-rule decision as well as a diagram discrepancy. Decide which findings are mandatory; enforce them or label them advisory and record any override.

### F8 — P2: Participation history disagrees with verified completion

Attendance leaves registration status confirmed (`coordinator.py:618`). After end, recorded presence supports participation verification (`event.py:234–243`), but history Completed filter uses raw registration status (`workspace.py:1856–1860`) and labels it raw (`templates/workspace/registrations.html:9–13`). Use a consistent derived participation state for history display/filtering without conflating signup with attendance.

### F9 — P2: Main Coordinator screen lacks the campus memorandum step

The current board omits controls supported only by the legacy call component; opening the portal does not require a memorandum. Expose the step if required, or clearly identify its preparation/distribution as outside the software. Do not claim an actual supplied memorandum when only the annual-call record exists.

### F10 — P2: Director rejection in the PDF is implemented as batch return/revision

The implemented negative branch creates a corrected masterlist draft; it does not finalize rejection of an endorsed proposal. Agree whether to update the PDF to "return for correction → revise/re-endorse" or add a distinct final rejection decision. Do not make a routine return destroy/overwrite history.

### F11 — P2: No normal repair route for attendance missed before the end

Post-end attendance editing is deliberately blocked and tested. Unmarked registrations still count as report gaps, so an event can remain excluded indefinitely. Decide an audited correction/reopening policy, or explicitly teach this constraint and record attendance during delivery in the demo.

### F12 — P2: Activity-list readiness can label an unpublished old draft Report Ready

`app/routes/api_v1_activities.py:387–397` calculates ended/readiness without first requiring published lifecycle. Quarterly selection correctly excludes the draft. Give draft lifecycle precedence so list and reporting status agree.

### F13 — P3: Approval/return notifications lack a direct permitted next link

Masterlist approval/return notifications are plain text (`simple_hub.py:883`, `:1012`) while contextual links are decoded for structured workflow notices (`notifications.py:39–91`). Add campus-authorized links; do not reuse a Director-only decoder for a Coordinator notification.

Optional prototype API finding: `api_v1_volunteer.py:81–97` omits existing-registration context from opportunity card state, so it may say Open for joining after signup. Main volunteer pages and duplicate-write guards are correct. Include this fix only if the separate prototype surface is in demo scope.

### F14 — P1: Current external-attendance form submits the wrong operation

`ui/activities/main.tsx:959–975` omits `action=attendance` and `workspace_view=1` when posting to the external roster endpoint supplied by `api_v1_activities.py:223–224`. `workspace.py:946` defaults to adding people, then rejects the missing roster around `:1011`.

**Isolated reproduction:** send the current form's registration ID/status payload → HTTP 200 with validation page, no Attendance saved. Send the same ID/status with the explicit operation fields → HTTP 302, Attendance present saved. Restore the fields in the active React form and test both external and internal attendance saves end-to-end. The older fallback component already supplies them (`ui/activities/main.tsx:1320–1322`).

### F15 — P2: Not marked offers a misleading clear action

The active roster always includes a blank Not marked option (`ui/activities/main.tsx:970`), including on a saved Present/Absent entry. Backend intentionally ignores blank status (`coordinator.py:612–613`), so saving does not clear the record. Hide/disable that option for already-recorded attendance, or provide a distinct authorized correction operation.

### F16 — P2: Roster search/status filters were not ported to the current workspace

`api_v1_activities.py:190–207` pages registrations without name/email or attendance-status filters, and the current roster lacks equivalent controls. Legacy redirect parameters such as volunteer_search/q are discarded. Port the scoped filtering and its UI before claiming equivalent registration-management behavior. This is not evidence of a SQL escaping vulnerability.

## Decisions/context before fixes

- Choose the authority meaning: record institutional authorization, or give the Director an additional independent approval/rejection decision.
- Choose mandatory versus advisory proposal findings and campus-memorandum requirements.
- Define completion and attendance-correction policy; elapsed schedule is not a completion certification.
- Define terminal evidence/N/A and complete-versus-missing result requirements.
- The PDF does not include several supported additions: authorized activity evidence review, annual/project reports, saved university package endorsement, OVPREI submission/receipt, and version history. Keep those additions consistent without claiming the PDF already describes them.

## Verification and limits

- Visually inspected all four PDF pages and extracted their text. CodeGraph traced the role journeys and decision branches.
- Parallel read-only code reviews covered proposal/public intake, volunteer/auth/history, and activity/attendance/evidence; the primary review covered report/privacy/analytics/consolidation.
- Isolated audit probes reproduced missing-required-document endorsement, stale frozen endorsement metadata, missing beneficiary → zero, and photo-only quarterly eligibility. These probes assert observed behavior, **not desired behavior**; their passing results confirm defects rather than certify correctness.
- Source-only findings are labelled as such; a separate manual click-through of every mutation was not performed. Existing behavior was tested with synthetic in-memory fixtures, not real campus data. Physical performance, email delivery to external inboxes and external institutional authenticity cannot be verified by this code audit.
- Volunteer regression: **57 passed, 7 failed, 3 expected failures**. All seven stop at legacy redirect/DOM assumptions; triage also uncovered real migration gaps F14–F16, so these cannot be dismissed as only test maintenance.
- Core flow regression across ten suites: **87 passed, 24 failed** (391.28 seconds). The consolidated E2E suite completed without a failed test. The failed assertions comprise nine old redirect expectations, fourteen UI text/destination expectations, and one uncatalogued-unit finding mismatch. The latter requires business-rule/fixture review; no claim is made that all 24 are harmless or newly introduced.
- Combined regression result: **144 passed, 31 failed, 3 expected failures** across 178 cases. Three separate primary audit probes passed by asserting observed defective behavior (required-document endorsement/snapshot/zero handling, photo-only eligibility, and external-attendance payload). Proposal probes separately reproduced F2 and F7.
- Failing suites: `test_consolidated_workflow.py` (8), `test_consolidated_reports.py` (2), `test_opportunity_journey.py` (12), `test_auth_remake.py` (1), `test_hub_analytics.py` (1), `test_attendance_rosters_ui.py` (7). Passing tests do not establish that every UI control is wired correctly.
- Raw outputs: `.qa-overhaul-temp/flowchart-audit/pytest-results.txt`, `volunteer-tests.txt`, `probe-results.txt`, `external-probe-results.txt`. No application code or rehearsal data was modified by the audit.

**Recommended order:** F14 external attendance → F1/F2 approval integrity → F3/F4 reporting readiness → F5/F6 frozen figure correctness → F8/F12/F15/F16 visible state consistency → agreed diagram/policy/UI gaps. Re-run one complete fresh two-campus journey including each negative branch after those fixes.
