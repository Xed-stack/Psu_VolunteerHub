# Consolidated Phase D — Isolated Migration Rehearsal and Clean Test Baseline

**Date:** 28 November 2026. **Branch:** `codex/ui-workflow-overhaul`.
**Scope:** isolated-database migration rehearsal plus the two owned test files
`tests/test_registration_ui.py` and `tests/test_ui_structure.py`.

No commit, push, deploy, real/preview/production migration, or write outside the
approved temp path occurred. All unrelated uncommitted work was left untouched.
No application code, template, CSS, other test, migration, model, service, or
route was edited.

## 1. Isolated migration rehearsal

**Disposable database:** `C:\Users\arlro\AppData\Local\Temp\opencode\phase_d_rehearsal.db`.
Helper: `scripts/qa/consolidated_migration_rehearsal.py`. The real file
`psu_local_hub.db` was never opened. The helper builds a legacy schema with all
11 `BASE_TABLES` required by `app/simple_hub_migration.py` and inserts one
sample row into each table. Legacy-bearing values include
`planning_reference_title='Legacy Planning Title'`,
`planning_reference_identifier='LEG-2026-01'`, `university_activity_target=12`,
`commitment=5`, `correction_deadline='2026-11-30 17:00:00'`,
`approval_reference='APR-LEG-1'`, `proposal_version=2`, `cycle_year=2026`, and
`indicator_codes='EDU,ENV'`.

The helper invokes the actual registered command
`migrate-consolidated-design --database <exact path>` through a minimal Flask
app whose only extension is SQLAlchemy. This avoids `create_app()` startup
seeding, which would otherwise pre-create the schema under test. The exact
`--database` value was
`C:/Users/arlro/AppData/Local/Temp/opencode/phase_d_rehearsal.db`, matching
`engine.url.database`. The migration exercised is the Python CLI path in
`app/simple_hub_migration.py:82-123`; `migrations/20261127_consolidated_design.sql`
is the equivalent MySQL DDL and was not run as SQL.

| Step | Command flag | Observed result |
|---|---|---|
| Dry run | `--dry-run` | `Dry run: 53 schema changes.` No schema or data change. |
| Apply | none | `Applied: 53 schema changes.` |
| Rerun | none | `Applied: 0 schema changes.` No-op, idempotent. |

Dry-run plan composition: 15 `CREATE TABLE` statements (the consolidated-design
tables plus `hub_masterlist_items`, `hub_evidence_templates`,
`hub_report_exports`, `hub_workflow_actions`), 28 `ALTER TABLE ... ADD COLUMN`
statements from `COLUMNS`, and 11 `UPDATE ... SET <new> = <legacy>` backfills.
The 53 planned statements and the 53 applied statements are identical.

Verification after apply:

- Tables 11 → 26; all 15 new tables present.
- All contract columns present on the seven legacy-bearing tables: 3 on
  `hub_call_memoranda`, 1 on `hub_proposal_calls`, 5 on
  `hub_department_proposals`, 4 on `hub_approval_records`, 5 on
  `hub_activity_links`, 6 on `hub_reports`, 3 on `hub_report_items`.
- One row retained in each of the 11 legacy tables; every original legacy
  value intact.
- All 11 backfilled values correct, including `planning_reference`,
  `campus_commitment`, `return_deadline`, `approval_identifier`,
  `decision_date`, `covered_revision`, `batch_document_id`, `annual_cycle`, and
  `category_codes`.
- Second apply left schema and rows byte-for-byte unchanged.

No defect was found in the additive migration or its CLI during rehearsal.

## 2. Clean test baseline

Before edits: 34 failures (29 in `tests/test_registration_ui.py`, 5 in
`tests/test_ui_structure.py`). The former file tests a retired
`CancellationRequest` request/approval workflow; the current contract is direct
withdrawal through `/registrations/<id>/cancel`, which writes a
`volunteer_withdrawn` audit entry and returns 409 when ineligible. The latter
file asserts retired template/CSS structure. Assertions were updated to the
current contracts; three obsolete checks were narrowly `xfail(strict=True)`;
one obsolete role parameter case was removed.

Every changed assertion, with reason:

| Test | Change | Reason |
|---|---|---|
| `test_dashboard_and_route_share_status_attendance_rules` (16 cases) | Dashboard link check replaced by registration-detail `Withdraw` link; GET 200/409 and POST 302/409; status, `volunteer_withdrawn` audit and zero request rows asserted. | Withdrawal action moved off the dashboard; cancel route now withdraws directly and returns 409 instead of redirecting. |
| `test_existing_request_is_retained_and_cannot_be_repeated` (6 cases) | Legacy row retained and unmodified; GET 200, POST 302, one audit entry; repeat withdrawal 409 with no duplicate audit. Removed rendered review-note assertions. | Request/review UI and notifications retired; legacy rows are history only and no longer gate withdrawal. |
| `test_validation_retains_values_and_conditional_details` | `xfail(strict=True)`. | `workspace/withdraw.html` has no reason/details inputs; the validation contract no longer exists. |
| `test_context_prg_duplicate_audit_and_notification_once` | `xfail(strict=True)`. | Request-review audit action and coordinator notification retired; direct withdrawal has neither. |
| `test_stale_deadline_and_expired_session_do_not_create_request` | Stale POST expects 409, not 302. | Ineligible withdrawal now conflicts instead of redirecting; expired-session redirect check unchanged. |
| `test_owner_only_and_csrf` | Valid CSRF POST asserts one `volunteer_withdrawn` audit and `status='cancelled'`; other volunteer's detail/cancel returns 404. | No request row is created; owner scoping returns 404 rather than the staff role-based 403. |
| `test_other_roles_cannot_access_cancellation` | Parameters reduced to `coordinator`, `director`. | `admin` is not a `user_roles` enum value; administration is merged into Director. |
| `test_empty_and_linked_registration_records` | Reads `/workspace/registrations/<id>` and `/workspace/registrations`; expects `Withdrawal Deadline`, `No registrations match these filters`, `No Registrations Yet`. | Registration history moved to its own page and uses withdrawal wording. |
| `test_unique_conflict_returns_existing_request_without_duplicate_notifications` | `xfail(strict=True)`. | The unique-constraint path on `CancellationRequest` insert no longer exists. |
| `test_templates_inherit_a_shared_layout` | Only templates declaring Jinja blocks are treated as pages; the 17 included fragments are excluded. | Feature-directory fragments are included, not extended; page inheritance is still enforced. |
| `test_director_menu_has_no_admin_only_items` | Verifies no separate admin role branch and that staff navigation exposes Management, not User Management/Settings. | Admin role merged into Director; the old `{% else %}` split no longer exists. |
| `test_admin_menu_hides_analytics_but_preserves_director_access` (renamed `test_staff_navigation_preserves_director_analytics_access`) | Asserts Reports & Analytics destinations remain in the shared staff navigation. | There is no separate admin menu to hide analytics from; Director access must be preserved. |
| `test_mobile_sidebar_has_a_labeled_logout_action` | `Log Out</span>` → `Log Out</button>`. | Logout label now closes on the button element. |
| `test_auth_navigation_has_brand_and_link_group` | Reads `partials/auth_nav.html` instead of `layouts/auth_base.html`. | Auth navigation moved into its own included partial; same brand/link assertions retained. |

Results after edits:

- `tests/test_registration_ui.py`: **33 passed, 3 xfailed**.
- `tests/test_ui_structure.py`: **13 passed**.
- Owned files plus all Phase A/C consolidated suites
  (`test_consolidated_schema.py`, `_workflow.py`, `_analytics.py`, `_reports.py`,
  `_phase_c.py`, `_workspaces.py`): **93 passed, 3 xfailed** in 256 s.

## 3. Full-suite result and classification

`pytest` from the repository root aborts during collection with 121 errors:
stray `instance/*/tests/` directories contain duplicate `tests.test_*` module
names. This is an **environment** issue from untracked local working data, not
a product regression. Scoped collection finds **1451 tests** under `tests/`.

`pytest tests/` did not finish within 15 minutes (19 % progress); a bounded
`tests/test_app.py` run stopped after **40 failed, 42 passed** at 24 %. Sampled
failures assert retired markup and roles, for example
`TestAuth::test_interest_cards_use_native_labels_without_scripts` expects
`class="choice choice--interest"` and several cases use `admin-/admin_dash`.
These are classified **pre-existing-obsolete**, outside the owned files and out
of scope for this workstream. No failure in the owned scope remains unexplained;
no new regression was introduced by these edits. A complete green full suite is
not claimed.

## 4. Limitations and handoff

- Two-campus end-to-end journey (Phase D step 4) and rendered design/QA gates
  (step 5) remain owned by other workstreams.
- The `CancellationRequest` model remains in the schema with no creation path;
  this is retained historical data, not a source defect fixed here.
- Rollback for this workstream: restore the two test files and delete the helper
  and this note; the rehearsal DB is disposable and may be deleted.
- No commit, push, deploy, or operational database action was performed.
