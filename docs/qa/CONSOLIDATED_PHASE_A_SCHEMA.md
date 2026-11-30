# Consolidated Phase A — Schema Foundation, 27 November 2026

Scope: additive schema foundation only, on `codex/ui-workflow-overhaul`.
No route, service, template, other QA document, other test, or unrelated
working file was changed by this workstream. No real, preview, production or
on-disk throwaway database was opened, migrated or seeded. All verification
used fresh in-memory SQLite databases created by the test process.

## Contract fields added

Legacy names remain usable as SQLAlchemy synonyms, so existing routes,
services, tests and the guarded demo seed keep working while the other Phase
A workstreams use the contract names.

- `CallMemorandum`: `year` (already present), `planning_reference` (JSON title
  or descriptor), `planning_reference_id`, `priority_summary`,
  `university_target` (nullable integer). Legacy `planning_reference_title`,
  `planning_reference_identifier` and `university_activity_target` point to
  the same columns. `planning_reference_document` and `planning_verified`
  stay explicit unconfigured state; no identifier or document was invented.
- `ProposalCall`: `campus_commitment` (nullable integer); legacy `commitment`
  is a synonym. `opens_at`, `deadline_at`, `is_open`, `public_token` and
  `campus_id` are unchanged.
- `DepartmentProposal`: `college`, `department`, `unit_verified`,
  `uncatalogued`, `return_deadline`; `title`, `proponent`, `contact`, `email`,
  `planning_alignment`, `review_findings`, `rejection_reason`,
  `requires_new_pdf`, `version`, `replaces_id` and `status` are retained.
  Legacy `correction_deadline` is a synonym. `department_name` stays NOT NULL
  for existing rows; no row is reclassified automatically.
- `ApprovalRecord`: `approving_authority`, `approval_identifier`,
  `decision_date`, `covered_revision`, `batch_document_id` (nullable FK to
  `hub_approval_documents`, so one document covers several proposals).
  Legacy `approval_reference`, `approval_date`, `proposal_version` and
  `approval_document_id` are synonyms. `document`, `recorded_by_id` and
  `created_at` are unchanged. Coverage fields are nullable; the separate
  coverage service gates confirmation.
- `HubActivityLink`: `campus`, `unit`, `annual_cycle`, `planning_alignment`,
  `participant_clearance`, `calendar_reference`, `report_due_date`; existing
  `proposal_version`, `campus_id`, `unit_id` and deadline fields stay.
  Legacy `cycle_year` is a synonym. `report_due_date` stays null until a
  university calendar is supplied.
- `HubReport`: `scope` accepts `annual` alongside the existing values;
  `reporting_deadline_reference`, `ovprei_receipt_reference`,
  `ovprei_receipt_at`, `exclusions` (JSON list of `{activity_id, reason}`),
  `consolidated`, `supersedes_id`. Existing `frozen`, `version`, `status`,
  `replaces_id`, `ovprei_reference` and `ovprei_submitted_at` stay.
  `REPORT_STATUSES` includes `superseded`; earlier frozen rows remain
  reachable. No enum or check constraint exists to alter.
- `HubReportItem`: `category_codes` (JSON list of
  `{'group': '69'|'82', 'code': ..., 'label': ...}`),
  `beneficiary_encounters`, `distinct_person_supported`; existing
  `conducted` and `participated` remain separate. Legacy `indicator_codes`
  is a synonym of `category_codes`.

New additive tables already modelled and now included in the migration path:
`hub_implementing_units`, `hub_proposal_unit_reviews`,
`hub_approval_documents`, `hub_activity_clearances`,
`hub_activity_categories`, `hub_activity_evidence_decisions`,
`hub_report_exclusions`, `hub_consolidated_reports`, `hub_ovprei_receipts`,
`hub_reporting_deadlines`, `hub_university_calendars`.

No institutional value was invented: the planning identifier/document,
verified unit directory, evidence checklist, reporting dates, university
calendar and retention policy remain unconfigured.

## Migration path

- SQL: `migrations/20261127_consolidated_design.sql`. MySQL 8+/MariaDB 10.4+
  additive DDL with preflight database/base-table checks, helper procedures
  for idempotent column addition and legacy-value backfill, `CREATE TABLE IF
  NOT EXISTS` for the new tables, and no destructive statement. Rerunnable.
- CLI: `flask --app wsgi:app migrate-consolidated-design --database <exact
  name> [--dry-run]`, registered in `app/commands.py`. Requires the exact
  configured database name, refuses unsupported dialects and missing Simple
  Hub base tables, and prints every planned statement.
- Python API: `app.simple_hub_migration.migrate_consolidated_design(engine,
  database, dry_run=False)`; `migrate_simple_hub` now also creates the
  consolidated-design tables on a fresh schema.
- Dry-run result on a disposable in-memory database with the pre-consolidated
  schema: 48 planned statements (11 new tables, 27 column additions, 10
  guarded backfills). No column, table or row changed during dry run.
  Applying the same plan added the fields, copied legacy values, retained
  all legacy columns and rows, created the new tables, and a second apply
  returned an empty plan.

No migration was run against a configured, preview, production or on-disk
throwaway database; no server was started.

## Verification

- `python -m pytest tests/test_consolidated_schema.py -q`: 6 passed.
  Covers ORM defaults, synonym compatibility, `superseded` persistence,
  dry-run purity, additive apply/backfill/no-data-loss, rerun safety and
  wrong-target refusal.
- Existing hub suites: 23 passed, 1 failed. The failure is
  `tests/test_simple_hub_reports.py::test_five_working_day_requirement`,
  which expects a due date without a university calendar. The current
  `app/services/hub_reports.py::record_report_deadline` intentionally leaves
  `report_due_date` null when `hub_calendar.is_configured()` is false, per
  the shared decision. That service/test belongs to another workstream and
  was not edited here.
- Python compile passed for `app/models/simple_hub.py`,
  `app/simple_hub_migration.py`, `app/commands.py`, `app/simple_hub_demo.py`
  and `tests/test_consolidated_schema.py`. CLI registration check passed.
- The guarded demo seed was not rewritten; its uses of legacy field names
  resolve through the synonyms. It still refuses every target except the
  approved throwaway SQLite path.

## Limitations

- MySQL/MariaDB SQL was reviewed against local migration conventions but not
  executed on a live server; no database server was started for this pass.
- Route, service, template and analytics work for the remaining Phase A items
  is owned by parallel workstreams and is not verified here.
- No commit, push, deploy or operational migration was performed.
