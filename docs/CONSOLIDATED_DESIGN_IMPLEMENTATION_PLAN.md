# Consolidated Design Implementation Plan — PSU Volunteer Hub

**Status:** Phase A implemented and reconciled; Phase B workspace shells implemented; Phase C public states, responsive verification and accessibility fixes completed on 28 November 2026. Phase D steps 1 and 3 are complete; steps 2 and 4–7 remain open. Evidence is in `docs/qa/CONSOLIDATED_PHASE_A_INTEGRATION.md`, `docs/qa/CONSOLIDATED_PHASE_B.md`, `docs/qa/CONSOLIDATED_PHASE_C.md`, and `docs/qa/CONSOLIDATED_PHASE_D_BASELINE.md`. Prepared on `codex/ui-workflow-overhaul`. No commit, push, deploy, or real migration has been performed.

**Supersedes:** `docs/SIMPLE_HUB_IMPLEMENTATION_PLAN.md`. That plan records the delivered four-step spine and remains historical evidence; new work follows this document and `C:\Users\arlro\Desktop\Consolidated design.md`.

**Phase A integration notes (27 November 2026):** all ten Phase A sub-items are implemented. Reconciliation fixed two legacy tests to match the confirmed return-note and strict-approval rules, switched the confirmation path to `hub_tracking.coverage(masterlist, strict=True)`, wired `hub_analytics.analytics_views()` into `/hub/analytics`, and added authority plus covered-revision fields to the guarded demo seed. Evidence, limits, and outstanding values are in `docs/qa/CONSOLIDATED_PHASE_A_INTEGRATION.md`. The approved throwaway SQLite file still has the pre-Phase-A schema, so the guarded seed cannot read it until the Phase D additive migration is rehearsed there. No migration was applied in the integration pass.

**Phase B notes (27 November 2026):** four thin workspace shells now wrap the existing Phase A routes at `/workspaces/home`, `/workspaces/annual`, `/workspaces/activities`, and `/workspaces/reports`. Existing `/hub/...` URLs remain as deep links and action endpoints. Staff primary navigation points to the four workspaces; volunteer navigation and the 403 boundary are unchanged. The shells read existing services and do not change backend rules. Verification and design-gate evidence is in `docs/qa/CONSOLIDATED_PHASE_B.md`.

**Phase C notes (28 November 2026):** public submission, receipt, status and unavailable states now include saving, validation-failure and next-action feedback with campus and planning year fixed from the link. Workspace shells gained saving feedback, preserved filters and scroll, and explicit deep links. Responsive verification covered 1440, 1024, 768 and 390 px with Playwright screenshots and in-app browser checks. Evidence and limits are in `docs/qa/CONSOLIDATED_PHASE_C.md`.

## 1. Executive summary and scope boundaries

The current Simple Hub implements a working additive spine: released call, campus submissions through a public token, review with accept/return, masterlist endorsement, approval-coverage gate, confirmation, activity drafts and separate publication, quarterly/project reports with frozen versions and OVPREI submission, tracking, protected documents, and analytics. The audit at `docs/qa/DEMO_NAVIGATION_SEED.md` and the gap report of 27 November 2026 confirm it does **not** yet implement the four compact workspaces, annual planning fields and target/commitment arithmetic, verified unit hierarchy, rejection and correction deadlines, several approval fields, indicator categories 69/82, Director consolidation, and the three analytics views.

This plan closes those gaps in four ordered phases:

- **Phase A** — correctness and data fixes behind the existing routes, so every rule in the design has a backend enforcement point.
- **Phase B** — four workspace shells that compose the existing `/hub` routes; no backend rewrite.
- **Phase C** — public layout states, responsive widths, and accessibility gates.
- **Phase D** — additive migration, isolated database rehearsal, clean test baseline, two-campus end-to-end verification, design/QA gates, and a request for authorization before any commit, push, migration, or deploy.

Scope boundaries:

- Volunteer and Administrator interfaces, functions, and permissions stay unchanged. Admin keeps current abilities; no new Admin duty is added.
- Community Extension processing remains in HRIS/REI-IS. This plan retains references; it does not replace those systems.
- All schema work is additive. Existing activities, proposals, reports, drafts, and unrelated working changes are preserved. No startup hook writes to a real database.
- No production, preview, or live migration, seeding, publish, commit, push, or deploy is authorized here. Each such action needs a separate explicit approval.
- The configured live database was unverified during the audit. All rehearsal happens against the approved throwaway SQLite file `C:\Users\arlro\AppData\Local\Temp\opencode\psu_local_hub.db` or an equally isolated disposable file.

## 2. Decisions register

Stakeholder answers of 27 November 2026 are authoritative and override earlier proposals or deferred defaults.

| # | Decision | Implementation effect | Values still needed |
|---|---|---|---|
| 1 | Director office identity is **Extension Services Director**. The Volunteerism Focal Person role is not interchangeable. | Use the exact title in workspace headings, notifications, and selection labels; keep role `director` unchanged in code. | None |
| 2 | 2026 planning reference is the **Extension Agenda**. Its document and identifier are not supplied. | Model planning-reference document and identifier on the annual call; show explicit unconfigured/unverified state until supplied. Do not label “Director issues an approved AOP” as a manual requirement. | **Extension Agenda document and identifier** |
| 3 | Coordinator verifies each submission. Uncatalogued units stay unverified until review. Use Campus → College → Academic Department/Degree Program; college-level proposals need no department. Existing college affiliations are not a complete department catalogue. | Add unit hierarchy and verification records; no auto-create on submission; no inference from programs or historical titles. | **Verified implementing-unit directory** |
| 4 | Coordinator decides evidence-form applicability per activity and records a reason for Required vs Not applicable. Five forms stay versioned uploads/templates. Outreach Evaluation is post-activity evaluation, not approval scoring. | Keep `validate_form_statuses`; add per-activity applicability and reason storage; never rebuild the forms as questionnaires. | **Approved evidence-applicability checklist content** |
| 5 | Reporting periods are calendar quarters. Actual campus endorsement and university submission dates come later. | Keep quarter boundaries; add deadline records with reference; display “Reporting deadline not configured” until set. | **Actual reporting dates and their references** |
| 6 | External-agency five-working-day deadline uses a university calendar file. No calendar supplied yet. | Add calendar import/reference service and configured flag; do not invent holidays; show explicit unconfigured state. | **University calendar file** |
| 7 | Accomplishment categories confirmed: 69 — Outreach (health, nutrition and well-being; lifelong learning; gender equality) and 82 — Volunteerism (environmental protection and conservation; community development; public health). Coordinator may select several per activity, retaining each code. Record each activity once; category totals separate; one overall activity count. Conducted/Participated stays a separate Coordinator-entered classification. Implement category calculations now; the earlier deferral is superseded. | New indicator-category model and service; multi-select in activity workspace; dedupe report/analytics totals. | None for codes and groups; apply the supplied labels verbatim |
| 8 | Approval coverage is all of: approving authority, approval identifier, decision date, supporting document, exact revisions covered. One document may cover several proposals. Director may return a batch and a new revision is created before re-endorsement. Gate “Confirm Institutional Approval” on complete coverage and notify Coordinator on confirmation or return. Records external authorization, not committee/council/President/BOR decisions. | Extend approval records; reusable approval document; stricter `coverage()`; notifications on both transitions. | None |
| 9 | Coordinator decides whether a returned proposal needs a new PDF; the return note must state this. Preserve prior revisions; never overwrite a document referenced by approved or endorsed versions. | Add `requires_new_pdf` and deadline to return; validate on public revision; keep descriptor-per-version storage. | None |
| 10 | Nex starts by writing this plan file. | This document is the first deliverable; no implementation in this pass. | None |

Additional outstanding values from the design, not yet supplied:

- **Retention and private-link expiry policy** — no automatic deletion period may be invented. Show an explicit unconfigured state.

## 3. Phase A — correctness and data fixes

All Phase A work stays inside existing routes/services where possible. Every item names the file to change, the backend rule to enforce, tests, and definition of done.

**Phase A schema foundation status, 27 November 2026:** the additive contract
fields for A1–A9 and the new additive tables are in place in
`app/models/simple_hub.py`; legacy names remain synonyms so current routes,
services, tests and the guarded demo seed keep working. Migration support is
in `app/simple_hub_migration.py`, `migrations/20261127_consolidated_design.sql`
and the registered `migrate-consolidated-design` CLI. Focused verification is
recorded in `docs/qa/CONSOLIDATED_PHASE_A_SCHEMA.md`. Route, service and
template enforcement for A1–A10 remains owned by parallel workstreams; this
status note does not mark those items complete.

### A1. Report supersede and double-count fix

**Files**

- Modify `app/models/simple_hub.py`: add `status='superseded'` to allowed report states in the model comments and migration check; add `supersedes_id` if a corrected version needs an explicit pointer in addition to `replaces_id`.
- Modify `app/routes/hub_reports.py`: in `revise()`, set the previous endorsed version to `superseded` when a corrected version is created; keep the earlier row and its frozen snapshot.
- Modify `app/services/hub_analytics.py`: `endorsed_metrics()` must exclude `superseded` and dedupe by `(reference, activity_id, version lineage)` so overlapping project, quarterly, and annual reports do not inflate the overall activity total.
- Modify `templates/hub/analytics.html`: remove the unverified “superseded versions stay listed but are not added again” claim until the code enforces it; show a Superseded badge in report history.
- New `tests/test_simple_hub_report_versions.py`.

**Backend rule:** only the current non-superseded version of a report contributes to endorsed totals; one activity contributes at most once to the overall activity count across overlapping reports.

**Tests:** revise an endorsed report, assert old version is `superseded` and absent from endorsed totals; two project reports sharing an activity count that activity once; annual reuse does not add a second count.

**Definition of done:** no double count in analytics or exports; version history still reachable; all report-version tests pass.

### A2. Annual call fields, university target, campus commitments

**Files**

- Modify `app/models/simple_hub.py`: add to `CallMemorandum` — `year`, `planning_reference_title` (default `Extension Agenda`), `planning_reference_document`, `planning_reference_identifier`, `priority_summary`, `university_activity_target` (positive integer, nullable), and `planning_verified` boolean; add to `ProposalCall` — `campus_memorandum` descriptor, `received_memorandum` flag, `commitment` positive integer nullable, `commitment_submitted_at`; optionally add `CampusCommitment` table if commitment history is required.
- New `app/services/hub_planning.py`: `planning_state(call)` returns target, summed commitments, difference, and overachievement flag; never mutates either number; returns an explicit unconfigured state when the planning reference identifier or target is absent.
- Modify `app/routes/simple_hub.py`: `call_new`, `call_detail`, `call_open` accept and display the new fields; add a Director target entry action and a Coordinator commitment action; no “Director issues an approved AOP” label.
- Modify `templates/hub/call_form.html`, `templates/hub/call_detail.html`, `templates/hub/call_open.html`: add fields, unconfigured notice, and target-versus-sum panel.
- New `tests/test_simple_hub_planning.py`.

**Backend rule:** target and commitments are positive whole numbers; zero is never written for a missing value; a commitment sum above target is labelled overachievement, not clamped; the planning reference stays unverified until its document and identifier are supplied.

**Tests:** missing target/commitment renders unconfigured, not 0; sum 12 against target 10 shows overachievement 2; Director cannot write Coordinator commitment and vice versa; planning reference identifier absent keeps `planning_verified=False`.

**Definition of done:** all five annual-call fields exist; target entry and commitment submission work; comparison is display-only and role-scoped.

### A3. Unit hierarchy and verification

**Files**

- Modify `app/models/simple_hub.py`: add `ImplementingUnit` (`campus_id`, `parent_id` for college, `kind` in `college`/`department`/`degree_program`/`other`, `name`, `is_verified`, `source`, `created_by_id`); add `unit_id` nullable and `raw_unit_name` to `DepartmentProposal`; add `ProposalUnitReview` (`proposal_id`, `reviewer_id`, `campus_owned`, `complete`, `aligned`, `notes`, `verified_unit_id`, `uncatalogued_unverified`).
- Modify `app/routes/hub_public.py`: submission accepts existing `unit_id` or free-text `raw_unit_name`; never inserts an `ImplementingUnit`.
- Modify `app/routes/simple_hub.py`: `proposal_review` gains a verification route that records `ProposalUnitReview` and explicitly marks uncatalogued units unverified.
- Modify `templates/public/form.html`, `templates/hub/proposal_review.html`, `templates/hub/proposals.html`: unit selector plus “Other — for verification”; review findings and verified/uncatalogued state.
- New `app/services/hub_units.py`: `verify_submission_unit()`, `coverage_by_unit()`; no inference from program names or historical activity titles.
- New `tests/test_simple_hub_units.py`.

**Backend rule:** submission never creates an authoritative catalogue row; only Coordinator review can mark a unit verified; a college-level proposal has no required department; no-submission units appear in coverage but never block endorsement.

**Tests:** free-text unit creates zero catalogue rows; Coordinator verification sets state without auto-creating a college/department; college-level proposal accepted with `unit_id.kind='college'`; no-submission unit visible in coverage with endorsement still possible.

**Definition of done:** Campus → College → Department/Degree Program represented; verified versus uncatalogued-unverified explicit; no inferred department names.

### A4. Rejection, correction deadline, current revision, review findings

**Files**

- Modify `app/models/simple_hub.py`: `DepartmentProposal` gains `correction_deadline`, `requires_new_pdf`, `review_findings` JSON; status set includes `rejected` with `rejection_reason`.
- Modify `app/routes/simple_hub.py`: add `proposal_reject`; extend `proposal_return` to require a note that states whether a new PDF is required and a deadline inside the same annual cycle; `masterlists()` POST only selects the current revision of an accepted proposal.
- Modify `app/routes/hub_public.py`: `revise()` enforces the per-return deadline and requires a new PDF when the note says so; keep old document descriptor intact.
- Modify `templates/hub/proposal_review.html`, `templates/public/status.html`, `templates/hub/proposals.html`: reject action, deadline, verification findings, current-revision label.
- New `tests/test_simple_hub_review_decisions.py`.

**Backend rule:** accept / return / reject are distinct transitions with reasons; a returned proposal carries a cycle-bound deadline; a superseded revision cannot be selected for a masterlist; a document referenced by an endorsed or approved version is never overwritten.

**Tests:** reject records reason and is visible on public status; return note without PDF decision is rejected; revision after deadline refused; non-current revision cannot enter masterlist; earlier PDF still readable after revision.

**Definition of done:** all three decisions available; deadline and PDF decision enforced; revision history intact.

### A5. Approval authority, coverage, reusable documents, notifications

**Files**

- Modify `app/models/simple_hub.py`: `ApprovalRecord` gains `approving_authority`, `approval_identifier`, `proposal_version` (exact revision covered), and `approval_document_id` FK; new `ApprovalDocument` (`reference`, `document`, `uploaded_by_id`) reusable across records.
- Modify `app/services/hub_tracking.py`: `coverage()` requires all four fields plus matching revision on every masterlist item; `next_reference()` gets a unique-constraint retry (risk R1).
- Modify `app/routes/simple_hub.py`: `approval_record()` accepts authority/identifier/date/document or selection of an existing approval document; `confirm_approval()` uses strict coverage; `masterlist_return()` and `confirm_approval()` call `notify_campus_coordinators`.
- Modify `templates/hub/masterlist_detail.html`: batch document selector, authority/identifier fields, covered-version column, confirmation and return confirmations.
- New `tests/test_simple_hub_approval_coverage.py`.

**Backend rule:** “Confirm Institutional Approval” is blocked unless every included proposal revision has authority, identifier, date, and supporting document; one document may cover several proposals; confirmation and return notify the Coordinator; this records external authorization only.

**Tests:** missing authority blocks confirmation; one document covers two proposals; wrong revision does not count as coverage; notification rows created on both transitions; return creates a new revision before re-endorsement.

**Definition of done:** coverage gate uses all required fields; reusable document works; notifications verified.

### A6. Activity prefill, clearances, calendar deadline

**Files**

- Modify `app/models/simple_hub.py`: `HubActivityLink` gains `planning_alignment`, `unit_id`, `cycle_year`; new `HubActivityClearance` (`link_id`, `participant_name`, `clearance_reference`, `issued_at`); `report_due_date` stays nullable.
- New `app/services/hub_calendar.py`: import/reference a university calendar file, `is_configured()`, and working-day calculation that uses supplied dates only.
- Modify `app/routes/simple_hub.py`: `activity_start()` copies campus, unit, cycle, and planning alignment into the draft; `external_agency_record()` records clearances and computes `report_due_date` only when the calendar is configured.
- Modify `app/commands.py`: guarded CLI to load/reference a calendar file into an isolated database; no default invented holidays.
- Modify `templates/hub/activity_start.html`, `templates/hub/activity_review.html`: show carried-forward fields, clearance list, and “University calendar not configured” state.
- New `tests/test_simple_hub_calendar.py`.

**Backend rule:** no holiday is counted without an imported calendar; unconfigured calendar leaves `report_due_date` null and shows the explicit state; publication still rechecks approval, campus, and schedule under lock (risk R3).

**Tests:** prefill carries all four values; clearance rows persist; due date stays null before calendar import; due date matches supplied calendar after import; publication of stale proposal still refused.

**Definition of done:** prefilled draft complete; clearance recorded; calendar deadline correct or explicitly unconfigured.

### A7. Accomplishment eligibility and indicator categories 69/82

**Files**

- Modify `app/models/simple_hub.py`: new `HubActivityCategory` (`activity_id`, `code`, `group`, `label`, unique `activity_id`/`code`).
- New `app/services/hub_categories.py`: constants for group 69 Outreach codes (health, nutrition and well-being; lifelong learning; gender equality) and group 82 Volunteerism codes (environmental protection and conservation; community development; public health); `set_categories()` multi-select; `category_totals()` per code; `overall_count()` counts each activity once.
- Modify `app/services/hub_reports.py`: `eligible_activities()` additionally requires complete attendance recording and complete required reporting evidence; keep ended, published, non-cancelled checks; pass category codes into frozen snapshots.
- Modify `app/routes/hub_reports.py`: category selection on report items; exclusions carry reasons.
- Modify `templates/hub/activity_review.html`, `templates/hub/reports/detail.html`: multi-select categories with codes; Conducted/Participated shown in a separate section.
- New `tests/test_simple_hub_categories.py`.

**Backend rule:** an activity counts once toward accomplishment only when ended, non-cancelled, published, attendance complete, and required evidence complete; multiple categories add category totals but never increase the overall activity count; Conducted/Participated remains a separate Coordinator-entered classification.

**Tests:** one activity with three categories gives three category totals and overall count one; incomplete attendance excluded; required form missing excluded; cancelled excluded; Conducted/Participated unchanged by category edits.

**Definition of done:** categories 69/82 selectable with codes retained; single overall count proven; eligibility gate enforced.

### A8. Ended-but-incomplete queue

**Files**

- Modify `app/services/hub_reports.py`: `incomplete_activities(campus_id, year, quarter)` returns ended, published, non-cancelled activities failing attendance or evidence completeness, with reasons.
- Modify `app/routes/hub_reports.py`: add `/hub/reports/incomplete` action rendered inside the Reports index panel.
- Modify `templates/hub/reports/index.html`: separate Ended but Incomplete section with reason chips and links to the activity.
- New `tests/test_simple_hub_incomplete_queue.py`.

**Backend rule:** the queue is derived; no manual status; missing attendance and missing required evidence are separate reasons.

**Tests:** activity missing attendance listed with that reason; activity missing required evidence listed with that reason; fully complete activity absent.

**Definition of done:** queue visible for Coordinator campus, Director sees authorized read-only variant, no double listing.

### A9. Exclusions, consolidation, separate OVPREI receipt, annual reuse, deadline state

**Files**

- Modify `app/models/simple_hub.py`: new `ReportingExclusion` (`report_id`, `activity_id` or unit, `reason`), `ConsolidatedReport` (`selected_report_ids`, `frozen`, `reference`, `version`), `OvpreiReceipt` (`submission_id`, `reference`, `received_at`, `document`), `ReportingDeadline` (`campus_id`, `year`, `quarter`, `endorsement_due`, `submission_due`, `reference`).
- Modify `app/services/hub_reports.py`: `build_exclusions()`, `build_consolidation()`, `deadline_state()` returning “Reporting deadline not configured” when absent; annual draft selects existing `activity_ids` without re-encoding.
- Modify `app/routes/hub_reports.py`: Director consolidation selection and export from frozen consolidation; separate receipt route; annual generation; exclusions entry; deadline reference storage.
- Modify `templates/hub/reports/index.html`, `templates/hub/reports/detail.html`: exclusions with reasons, consolidation selection, receipt section, deadline notice, annual reuse action.
- New `tests/test_simple_hub_reporting_rules.py`.

**Backend rule:** unendorsed reports stay campus-private; exports use frozen selected versions only; submission and receipt are separate records; annual reports reuse underlying records; missing deadlines show the exact unconfigured label; supplied deadlines retain their reference.

**Tests:** excluded activity shows reason; consolidation only accepts current endorsed versions; receipt recorded separately from submission; annual report reuses activity ids; deadline label before and after configuration.

**Definition of done:** all reporting rules have a route and a visible state; no fabricated dates.

### A10. Analytics views, source links, and interaction states

**Files**

- Modify `app/services/hub_analytics.py`: expose `overview_metrics`, `comparison_metrics`, `needs_attention_metrics`; apply A1 dedupe; keep source links on every total; add target/commitment and accomplishment comparisons from A2; add indicator-category breakdown from A7.
- Modify `templates/hub/analytics.html`: `Overview · Comparisons · Needs Attention` tabs; source tables expandable in place; read-only source previews.
- Modify `app/services/hub_tracking.py` and `ui/app.css` / generated `static/styles/app.css`: draft Saving/Saved/Failed feedback, explicit confirmation buttons, preserved filters/selection, one contextual panel at a time, no nested dialogs.
- Modify `app/ui.py` PAGES entries for tab sections; keep existing active states.
- New `tests/test_consolidated_analytics.py`, `tests/test_consolidated_interaction_states.py`.

**Backend rule:** live and endorsed values never share a total; every rendered number carries a scoped source URL; no double counting across views; draft feedback reflects the actual save transaction.

**Tests:** three views render with source links; category totals do not inflate overall; validation failure shows Failed without partial write; panel state survives Back.

**Definition of done:** three named analytics views, no double counting, explicit confirmations and draft feedback, preserved state.

## 4. Phase B — four workspace shells

Do not rewrite the backend. Add thin shells that compose existing `/hub` routes and services; keep existing URLs working as deep links and redirects.

| Workspace | Files to add or modify | Backend rule | Tests / definition of done |
|---|---|---|---|
| Home | Add `templates/hub/workspaces/home.html`, `templates/hub/workspaces/_queue.html`; modify `templates/workspace/overview.html` card to link here; modify `app/routes/simple_hub.py` with `/hub/home` | Director: target, summed commitments, documented completed activities, achievement; Coordinator: own commitment, documented completed, remaining, achievement. Pending queues separate from performance and visible outside selected period. Supervisor title “Extension Services Director”. | Tests for scoped numbers and queue separation; done when both variants render with correct role scope. |
| Annual Proposals | Add `templates/hub/workspaces/annual_proposals.html`, `_tabs.html`, `_panel.html`; include existing call/submission/masterlist content; modify `app/ui.py` tab sections | Tabs `Annual Call · Submissions · Campus Masterlist`; in-place call edit; PDF and review details together; Previous/Next; checkbox readiness; coverage and confirmation in one detail area. | Tests for tab deep links (`?tab=`), record selection (`?record=`), Back preserving state; done when no separate page transition is required for a review decision. |
| Activities | Add `templates/hub/workspaces/activities.html`; compose draft list, review, participants, documents, results; reuse existing workspace routes | Tabs `Details · Participants · Documents · Results`; collapsible posting sections; preview temporarily replaces Details with Back to Edit; inline attendance; one contextual panel for partner/MOA/external participants; Director read-only variant. | Tests for tab state, preview Back preserving values, inline attendance, read-only Director; done when all four tabs stay in one workspace. |
| Reports & Analytics | Add `templates/hub/workspaces/reports_analytics.html`; compose existing reports and analytics templates | Top tabs `Reports · Analytics`; templates in panel; reports filters Project/Activity, Quarterly, Annual; selected-report tabs `Summary · Activities and Evidence · History`; analytics uses A10 views. | Tests for generate/preview/correct/endorse/export/consolidate/receipt without new workflow pages; done when all actions stay in workspace. |
| Navigation | Modify `templates/partials/sidebar.html`, `templates/partials/mobile_nav.html`, `app/ui.py`, `templates/workspace/overview.html` | Role-specific entries point to workspace URLs; legacy `/hub/...` URLs remain valid deep links; Volunteer unchanged; active states use existing `ui_section` pattern. | Tests for Coordinator six entries, Director four entries, Volunteer none, active states; done when prior HTTP verification still passes. |

State rules: preserve selection, filters, and scroll position through query parameters and hidden `return_to`; only one contextual panel open; explicit confirmations for endorsement, approval confirmation, publication, cancellation, and onward submission; no nested dialogs; “Compactness means fewer transitions, not smaller controls.”

## 5. Phase C — public layout, responsive widths, accessibility

**Files**

- Modify `templates/layouts/public_base.html` and `templates/public/{form,receipt,status,closed}.html`: one public layout with states for submission, receipt/status, revision, and unavailable link; fixed campus/year from token context; unconfigured reporting and calendar labels where relevant.
- Modify `ui/app.css` and regenerate `static/styles/app.css` via existing `npm run build`: workspace tabs, panel, queue, 44px targets, 1440/1024/390 reflow, no horizontal overflow, focus visible, contrast on PSU blue/navy/gold/background tokens.
- Modify `templates/hub/workspaces/*.html` and `templates/hub/*.html` for labels, focus order, keyboard operation, empty/loading/validation/upload/save-failure/returned/locked/historical/read-only states.
- New `tests/test_consolidated_accessibility.py`; QA note `docs/qa/CONSOLIDATED_DESIGN_QA.md`.

**Backend rule:** public links never accept campus or year overrides; all previews and downloads stay behind the signed authorization in `app/services/hub_documents.py`.

**Tests:** keyboard traversal of tabs and panel; visible focus; 44px targets at 390px; no overflow at 390/1024/1440; public unavailable-link state; upload validation failure; read-only Director variant.

**Definition of done:** Web Design Guidelines and antislop gates pass on rendered screens; no generic decoration; PSU identity retained; real device/screenshot limits stated if emulation is unavailable.

## 6. Phase D — verification and release

**Phase D status, 28 November 2026:** step 1 (additive migration) is in place
and step 3 (clean test baseline) is complete. The migration was rehearsed on an
isolated disposable SQLite file: dry run and apply each planned 53 changes, a
second apply planned 0, tables grew 11 → 26, and all legacy rows and backfilled
values were retained. The 34 known pre-existing failures are cleared in the two
owned test files: 33 passed and 3 narrowly xfailed in `test_registration_ui.py`,
13 passed in `test_ui_structure.py`, and 93 passed plus 3 xfailed across the
owned and consolidated suites. Root-level `pytest` collection is blocked by
untracked duplicate `instance/*/tests/` modules; `pytest tests/` collected 1451
tests but did not complete within the run window. The bounded `test_app.py`
sample shows pre-existing-obsolete markup/role assertions outside this
workstream. Full-suite green is not claimed. Details, per-assertion reasons,
limits and rollback are in `docs/qa/CONSOLIDATED_PHASE_D_BASELINE.md`.

1. **Additive migration:** add `migrations/20261127_consolidated_design.sql` and a guarded CLI (extend `app/simple_hub_migration.py` or add `app/consolidated_design_migration.py`, register in `app/commands.py`) with `--database` required, `--dry-run`, wrong-target refusal, and rerun safety. MySQL 8+/MariaDB 10.4+ DDL only; no destructive change.
2. **Isolated rehearsal:** apply migration and updated guarded seed in `app/simple_hub_demo.py` only to an approved throwaway SQLite file; verify idempotence and that rerun does not overwrite referenced documents. No real database is touched.
3. **Test baseline:** record the clean baseline first. Known pre-existing failures are **34**: 29 in `tests/test_registration_ui.py` and 5 in `tests/test_ui_structure.py`. They are not caused by this work. Run all new hub tests plus the existing focused suites `tests/test_simple_hub*.py`, `tests/test_hub_analytics.py`, and navigation tests; report pass counts against that baseline.
4. **Two-campus E2E:** using the throwaway database, click through Director call release → Coordinator campus open → public submission and revision → masterlist endorsement → full and deliberately incomplete approval coverage → confirmation → activity prefill and publication → attendance and evidence → category selection → report endorsement → consolidation → OVPREI submission and receipt → analytics views. Verify sidebar/mobile links, active states, and legacy deep links for Coordinator, Director, and Volunteer.
5. **Design and QA gates:** fetch current Web Interface Guidelines; run rendered Design Critique, antislop core/UI/Human/layoutmobile, Frontend Design read, Ponytail full review, Jinja parse, Python compile, whitespace, and `npm run build`. Record evidence and limits in `docs/qa/CONSOLIDATED_DESIGN_QA.md`.
6. **Docs update:** after verification only, update `docs/IMPLEMENTED_SYSTEM_FLOWCHART.md` and `docs/system_flowchart.svg` to show the final flow, including rejection, correction deadline, categories 69/82, consolidation, and receipt.
7. **Authorization gate:** present results and request explicit approval before any commit, push, migration on a shared database, deployment, or publishing. Until then all work stays uncommitted in the working tree.

**Definition of done for Phase D:** additive migration rehearsed on a disposable database; no new failures beyond the 34 known pre-existing; two-campus journey passes; gates documented; no commit/push/deploy performed without approval.

## 7. Deliberately not built now

- Approving-office accounts or in-app committee, council, Presidential, or BOR decision workflows. Only their external evidence is recorded.
- E-signatures or automated approval inference.
- Full online recreations of the five supplied forms; they stay versioned uploads/templates with applicability decisions.
- Outreach Evaluation as proposal-approval scoring; it remains post-activity evaluation.
- Automated impact scoring, satisfaction inference, or service-hour inference from attendance.
- HRIS/REI-IS replacement or integration that claims to process community extension records.
- Production/preview/live migration, seeding, publish, or deployment.
- Automatic retention or private-link expiry periods; no period is invented.
- A generated Stitch asset set in this planning pass; workspace shells are authored templates that reuse the PSU shell.

## 8. Risks carried forward

- **R1 — Non-atomic `next_reference()`:** `app/services/hub_tracking.py:194-200` reads then increments a sequence without a lock. Add unique-constraint retry and a transaction-level retry in A5; concurrency tests required.
- **R2 — Process-local rate limiting:** `app/routes/hub_public.py:19-33` uses an in-process deque. Acceptable for the isolated demo; document as a multi-worker limitation and do not claim production readiness.
- **R3 — Publication concurrency:** `activity_publish` uses `with_for_update()` but depends on proposal status staying confirmed. Keep the recheck in `app/services/hub_activity.py:48-57`; add a two-session race test in A6/A10.
- **R4 — Snapshot document retention:** frozen reports store descriptors, not binaries. Documents referenced by endorsed/confirmed versions must never be overwritten or deleted; retention policy remains unconfigured, so no automatic deletion may be added.
- **R5 — Verification gap:** no real mobile-device emulation, keyboard audit, or pixel screenshot has been completed. Phase C must either produce that evidence or state the limitation explicitly.
- **R6 — Institutional values:** planning identifier, unit directory, evidence checklist, reporting dates, calendar file, and retention policy can block final UI labelling even when the fields exist. Use explicit unconfigured states; never invent values.
- **R7 — Legacy baseline:** the 34 pre-existing test failures must not be silently “fixed” as part of this work; preserve unrelated working changes and report them separately.

## 9. Acceptance checklist

- All stakeholder decisions 1–10 are reflected in code and UI labels, with unconfigured states for missing values.
- Four compact workspaces exist without removing legacy `/hub` deep links.
- Indicator categories 69/82 are multi-selected with codes retained; one activity counts once overall.
- “Confirm Institutional Approval” is gated on complete authority/identifier/date/document/revision coverage and notifies the Coordinator.
- Reporting deadline and university calendar show explicit unconfigured states until supplied.
- No Volunteer/Admin permission or existing record changed; no HRIS/REI-IS replacement claimed.
- Verification evidence recorded; no commit, push, deploy, or real migration performed without a new authorization.
