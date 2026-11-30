# Consolidated Phase D — Two-Campus End-to-End Evidence

**Date:** 28 November 2026. **Branch:** `codex/ui-workflow-overhaul`.
**Workstream:** D2 (full two-campus E2E). Companion: D1 owns the migration
rehearsal and baseline in `docs/qa/CONSOLIDATED_PHASE_D_BASELINE.md`.

## 1. Environment and command

All checks run with the project virtual environment
`C:\Users\arlro\Desktop\PSU VOLUNTEER\Psu_VolunteerHub\.venv\Scripts\python.exe`.
The only new implementation file is `tests/test_consolidated_e2e.py`.
Each test calls `create_app('testing')` (`config.TestingConfig`:
`sqlite:///:memory:`, `WTF_CSRF_ENABLED=False`, suppressed mail), sets
`PRIVATE_UPLOAD_FOLDER` and `SERVER_NAME` to pytest `tmp_path`/localhost, seeds
campuses, users and one unit in a disposable app context, and writes uploads only
under that `tmp_path`. No running server, configured SQLite/MySQL database,
migration, seed command, commit, push, deploy or write outside approved temp
paths was used. Unrelated working changes were preserved.

Commands and results:

| Command | Result |
|---|---|
| `python -m pytest tests/test_consolidated_e2e.py -q --tb=short` (run 1) | **4 passed in 17.79 s** |
| Same command (repeat run) | **4 passed in 17.79 s** |
| Related suites: `test_consolidated_schema.py`, `_workflow.py`, `_reports.py`, `_analytics.py`, `_phase_c.py`, `_workspaces.py`, `test_simple_hub.py`, `test_simple_hub_activities.py`, `test_simple_hub_reports.py`, `test_hub_analytics.py` | **71 passed in 245.96 s** |

Tests: `test_full_two_campus_journey`, `test_access_control_and_document_boundaries`,
`test_evidence_categories_and_report_deadline_states`,
`test_volunteer_registration_and_attendance_rules`.

## 2. Step coverage

| Design step | Coverage and evidence in the single sequential journey |
|---|---|
| 1. Director annual call | `POST /hub/calls/new` for both campuses with Extension Agenda title; asserts `planning_reference_id is None`, `planning_verified is False`, `university_target is None`, then `POST /hub/calls/<id>/target` sets 12, detail page contains `Planning reference not configured`, `POST /hub/calls/<id>/release` sets `released` and notifies both campuses. |
| 2. Coordinator campus call and public submission | `POST /hub/calls/<id>/open` per campus with opens/deadline; public GET asserts fixed campus/year and no `campus`/`year` inputs; anonymous `POST /public/proposals/<token>` for Lingayen and Urdaneta with title, alignment and free-text unit; asserts `campus_id` comes from the link, `uncatalogued=True`, `unit_verified=False`, catalogue row count unchanged, receipt shows Version 1. |
| 3. Review decisions | `POST /proposals/<id>/accept` with findings; `return` rejects a missing new-PDF choice (400), then records note, same-cycle deadline and `requires_new_pdf=False`; public `revise` creates version 2 with `replaces_id`, keeps version 1 PDF on disk and appends `WorkflowAction`; `reject` records reason visible on public status. |
| 4. Masterlist and approval coverage | `POST /hub/masterlists` with a superseded revision included: only current revisions become items; `endorse` freezes membership and a second endorse is 409. Director `confirm` without coverage is 409; one per-proposal approval plus one reusable `ApprovalDocument` covering a second proposal satisfies `tracking.coverage(strict=True)`; confirmation sets `confirmed`, notifies the Coordinator, and returns a masterlist creates a new version with notification. |
| 5. Activities | `POST /hub/activities/new` prefill carries campus, unit, cycle and alignment into `FormDraft`; two draft links from one confirmed proposal; publish route changes only the selected event, volunteer detail 404 → 200, cross-campus publish 403, stale proposal publish 409. External-agency POST stores Presidential reference, five-day setting and clearances; unconfigured calendar leaves `report_due_date=None` and the page shows both unconfigured labels; after a synthetic calendar row the computed due date matches `working_days_after`; advance external registrations create confirmed registrations with no `Attendance` row. |
| 6. Participation and incomplete queue | Volunteer signup through `/opportunities/register/<id>` with consent, duplicate guard, Coordinator `/attendance` during the ongoing window creates `present`, ended-window POST cannot overwrite; separate focused test. Ended-but-incomplete activity with missing attendance is listed by `reports.incomplete_activities` and `/hub/reports/incomplete`. |
| 7. Evidence and categories | Five `EvidenceTemplate` rows through `/hub/reports/templates`; required/not-applicable form decisions with reasons (blank reason 400); codes `69-1` and `82-2` stored on the report item and in live `HubActivityCategory` through the service; frozen beneficiary encounters 12 and distinct-person flag true; project report covers two linked activities. |
| 8. Reports, consolidation, exports, OVPREI | Quarterly draft, exclusions with reason, form/results/item saves, endorsement freezes snapshot (later DB edit does not change it and edits return 409); Director return → coordinator revise → version 2 supersedes version 1; Urdaneta endorsed project report; Director consolidation rejects a superseded selection (400) and accepts both current versions with `overall_count=2`; PDF/XLSX exports for report and consolidation return `%PDF`/`PK` bytes and record `ReportExport`; OVPREI submission and separate `OvpreiReceipt`; annual report reuses activity ids without re-encoding. |
| 9. Analytics | `analytics_views()` returns Overview/Comparisons/Needs Attention; overall endorsed count 2 across overlapping quarterly/project reports; superseded version listed for history only; three rendered views return 200 with their named headings and source links. |
| 10. Access control | Volunteer 403 on all internal hub/workspace routes; cross-campus proposal/activity 403 and missing masterlist 404; Director cannot open unendorsed proposal or draft report and neither appears in the tracking feed; signed preview/download parity for coordinator and public tokens, cross-campus/director/volunteer/tampered links rejected; invalid public token 404. Staff workspace routes return 200 with links. |

## 3. Routes and models exercised

Routes: `/hub/calls/new|/<id>/target|/<id>/release|/<id>/open|/<id>`,
`/hub/proposals/<id>/accept|/<id>/return|/<id>/reject`,
`/public/proposals/<token>`, `/public/proposals/status/<token>` and `/revise`,
`/hub/masterlists` and `/<id>/endorse|/approval-document|/approval|/confirm|/return`,
`/hub/activities/new|/<id>|/<id>/external|/<id>/publish`,
`/workspace/activities/<id>/external`, `/opportunities/<id>` and
`/opportunities/register/<id>`, `/attendance`,
`/hub/reports/templates|/quarterly/new|/project/new|/annual/new|/deadline/new|
/consolidate|/incomplete|/<id>/forms|/<id>/results|/<id>/items/<id>|
/<id>/exclusions|/<id>/endorse|/<id>/return|/<id>/revise|/<id>/ovprei|
/<id>/receipt|/<id>/export/<format>|/consolidation/<id>/export/<format>`,
`/hub/analytics`, `/hub/documents/view|/file|/download`, `/workspaces/*`.

Models/tables: `CallMemorandum`, `ProposalCall`, `DepartmentProposal`,
`ProposalMasterlist`, `ProposalMasterlistItem`, `ApprovalRecord`,
`ApprovalDocument`, `HubActivityLink`, `HubActivityClearance` (JSON),
`EvidenceTemplate`, `HubReport`, `HubReportItem`, `HubActivityCategory`,
`ActivityEvidenceDecision`, `ReportingExclusion`, `ConsolidatedReport`,
`OvpreiReceipt`, `ReportingDeadline`, `UniversityCalendar`, `WorkflowAction`,
`Notification`, `ReportExport`, `Event`, `Registration`, `Attendance`,
`Milestone`, `FormDraft`, `ImplementingUnit`, `ProposalUnitReview`.

## 4. Failures and source defects found (not fixed)

Test-harness issues fixed inside the new test file only: the shared app context
caches `g._login_user`, so each client switch re-runs `login()`; a rate-limited
anonymous helper clears `hub_public._ATTEMPTS`; ended reports are seeded directly
because the publish route only accepts future starts.

Source defects observed, reported with proposed fixes (no app code changed):

1. `app/services/hub_tracking.py:216-229` — `next_reference()` returns an
   unchecked candidate after three collisions. With four existing
   `DP-2026-0001…0004` rows it returned `DP-2026-0004` and the insert raised
   `UNIQUE constraint failed: hub_department_proposals.reference, version`.
   Proposed fix: check every candidate against `used` (remove the `attempts`
   cap or recompute until an unused candidate is found), then retry the insert
   on `IntegrityError` inside a transaction-level lock (risk R1).
2. `app/routes/hub_reports.py:132` — `next_reference(HubReport, 'QR') + '-Q4'`
   checks the unsuffixed reference only. With `QR-2026-0001-Q4` present it
   generated the same full reference and the insert raised a UNIQUE error.
   Proposed fix: generate/check the full reference including the quarter suffix,
   for example a `suffix` argument on `next_reference()` or a prefix that embeds
   the quarter.
3. `app/routes/hub_reports.py:405-408` — `save_item()` stores indicator codes
   only in `HubReportItem.category_codes`; no route calls
   `app/services/hub_categories.py:19 set_categories()`, so live
   `HubActivityCategory` rows are never populated by UI actions. Proposed fix:
   call `set_categories(item.activity_id, codes)` in `save_item()` (or add an
   activity-workspace selection route) and keep frozen totals reading from
   either source.
4. `app/services/hub_analytics.py:271-282` — `seen_activities.setdefault()` keeps
   the first frozen row's empty `categories` list when a later overlapping
   report supplies codes, so code totals can disappear. Proposed fix: merge or
   replace an existing entry when the new frozen activity has non-empty codes.
   The E2E asserts category totals in quarter scope to avoid depending on this
   defect.

No production defect was edited. The E2E seeds extra proposals through direct
ORM where the reference generator would otherwise fail, and uses project scope
for the second campus report to avoid the QR suffix collision.

## 5. Limitations

- In-memory SQLite and synthetic dates only; no MySQL, no multi-worker
  concurrency, no real browser, device, screen-reader, pixel or visual-gate
  claim. This workstream did not run the rendered design/QA gates (Phase D
  step 5 remains separate).
- The two-campus data is seeded in each test; it does not use the on-disk
  throwaway database or any real institutional values.
- `next_reference` R1 is documented, not load-tested; R3 publication
  concurrency is covered only by the stale-proposal recheck, not a two-session
  race.
- No commit, push, deploy, migration on a shared database or operational data
  change was performed.
