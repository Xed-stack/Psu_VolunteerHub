# QA: Simple Hub step 4 (26 November 2026)

## Scope

Analytics and verification of the complete four-step journey. No separate analytics store, no
real database migration or seeding, no deployment.

## Analytics

`hub.analytics` serves one page with Live Results and Endorsed Accomplishments in separate panels.
Live totals come from `DepartmentProposal`, `build_events_report`, registrations, attendance and
draft reports. Endorsed totals come only from frozen `HubReport.frozen` snapshots. Every total is
an anchor to its source records. Filters are shared campus, year, quarter and category. Attendance
is labelled verified presence only; no impact, satisfaction or service-hour value is derived from it.

## Verification matrix

| Check | Result |
|---|---|
| Approval coverage gating | PASS. `test_approval_coverage_gates_confirmation`. |
| Returned submissions and masterlists keep versions/history | PASS. `test_return_and_revision_keep_history`, `test_masterlist_return_retains_version`. |
| Private document preview/download parity, roles and fallback | PASS. `test_role_campus_authorization_and_document_access`, `test_document_preview_download_parity_and_fallback`. |
| Approval alone does not publish | PASS. `test_publication_gating_on_stale_or_unapproved_proposal`, `test_publication_visibility_on_volunteer_surfaces`. |
| Volunteers see only published activities in listing, direct URL and registration | PASS via existing `approved` filters plus direct-URL filter; focused tests confirm listing and detail. |
| Attendance/registration regressions | PASS. `test_activity_journeys.py` and `test_attendance_rosters_ui.py` passed in the combined run. |
| Frozen report screen, PDF and XLSX totals after live changes | PASS. `test_endorsement_freeze_return_revision_and_privacy`, `test_director_exports_frozen_version_and_ovprei`, `test_frozen_totals_survive_live_changes`. |
| Analytics filters, totals, source links and authorization | PASS. `test_filter_validation_and_live_totals`, `test_analytics_page_authorization_and_two_campus_scope`. |
| Jinja parse, Python compile, whitespace, npm build | PASS. 171 templates parse; compile clean; build clean. |
| Rendered browser check | PARTIAL. In-memory testing app on localhost:5007, signed in as coordinator, `/hub/analytics?year=2026&quarter=4` returned HTTP 200, both panels present, source links with `aria-label`, no console errors, no horizontal overflow at desktop width. |
| Mobile emulation, keyboard tab walkthrough, pixel screenshot | NOT CHECKED. No visible desktop window for screenshot; no device emulation used. Source review found native labelled controls and shared focus styles. |

## Test totals

Combined run: 79 passed, 34 failed. Of the failures, 29 are `test_registration_ui.py` and 5 are
the known pre-existing `test_ui_structure.py` failures. The registration failures were confirmed
pre-existing by running the same file against a detached HEAD worktree with no working changes:
29 failed, 8 passed in both. Those failures were not modified or "fixed" in this step.

## Skill gates

Loaded antislop core/UI/Human/layoutmobile, ponytail full, frontend-design, web-design-guidelines
(guidelines fetched fresh). Rendered check plus source audit found no in-scope findings. Two
numeric source links were given explicit `aria-label` text after the audit.

## Limits, rules and rollback

Still needing stakeholder confirmation: coverage evidence for external approvals, Director return
of endorsed reports, three-category definitions, returned resubmission file requirement, receipt
link retention, institutional holiday calendar. Documented risks: non-atomic `next_reference()`,
process-local rate limiter, holiday-blind five-day calculation, private-upload retention for
frozen snapshots.

Rollback removes `hub_analytics.py`, the analytics route, its template and tests, and the Step 4
documentation edits. Existing activities, attendance, reports and exports remain untouched.
