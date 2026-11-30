# Consolidated Phase D — Release Package Summary

**Date:** 28 November 2026. **Branch:** `codex/ui-workflow-overhaul`.
**Purpose:** package local evidence for review. This document is not an
authorization to commit, push, migrate, deploy or publish.

## 1. Authorization and handoff gate

**No commit, push, deploy, production/preview migration, seeding of an
operational database, or publish occurred in this workstream.** Production
migration on a shared database, deployment, and publishing to either configured
remote require **separate explicit authorization**. All work remains in the
working tree. The two-campus journey used only `create_app('testing')` with
in-memory SQLite and pytest `tmp_path`; the D1 rehearsal used only the approved
throwaway SQLite file. No unrelated working change was overwritten.

## 2. D2 owned files

- `tests/test_consolidated_e2e.py` — new; four repeatable pytest tests.
- `docs/qa/CONSOLIDATED_PHASE_D_E2E.md` — new; step/route/model evidence.
- `docs/qa/CONSOLIDATED_PHASE_D_RELEASE.md` — this document.

No app code, template, CSS, model, migration, service, route, other test, other
QA note, script or the plan document was edited by this workstream. D1 owns
`docs/CONSOLIDATED_DESIGN_IMPLEMENTATION_PLAN.md` and
`docs/qa/CONSOLIDATED_PHASE_D_BASELINE.md`.

## 3. Scope of local changes at handoff

Snapshot from `git status --short` on 28 November 2026. Grouping is descriptive;
the exact working tree is authoritative. Untracked files are preserved, not
necessarily created by this workstream.

**Modified, tracked (21 files, +360/−85 in `git diff --stat`):**

`app/__init__.py`, `app/commands.py`, `app/models/workspace.py`,
`app/routes/events.py`, `app/routes/proposal.py`, `app/routes/workspace.py`,
`app/ui.py`, `skills-lock.json`, `static/styles/app.css`,
`templates/partials/mobile_nav.html`, `templates/partials/sidebar.html`,
`templates/workspace/activity_report.html`, `templates/workspace/external.html`,
`templates/workspace/external_form.html`, `templates/workspace/follow_up.html`,
`templates/workspace/overview.html`, `templates/workspace/report_ui.html`,
`templates/workspace/results.html`, `tests/test_registration_ui.py`,
`tests/test_ui_structure.py`, `ui/app.css`.

**New, untracked — consolidated workflow implementation and evidence:**

- Models/services/routes: `app/models/simple_hub.py`,
  `app/routes/hub_public.py`, `app/routes/hub_reports.py`,
  `app/routes/simple_hub.py`, `app/routes/workspaces.py`,
  `app/services/hub_activity.py`, `app/services/hub_analytics.py`,
  `app/services/hub_calendar.py`, `app/services/hub_categories.py`,
  `app/services/hub_documents.py`, `app/services/hub_reports.py`,
  `app/services/hub_tracking.py`, `app/simple_hub_demo.py`,
  `app/simple_hub_migration.py`.
- Templates: `templates/hub/`, `templates/public/`,
  `templates/workspaces/`, `templates/layouts/workspace_fragment.html`.
- Migrations: `migrations/20261127_consolidated_design.sql` (plus earlier
  `20261122_catalogue_and_proposal_storage.sql`,
  `20261125_external_group_agency.sql`, `20261126_simple_hub.sql`).
- Tests: `tests/test_consolidated_schema.py`, `_workflow.py`, `_analytics.py`,
  `_reports.py`, `_phase_c.py`, `_workspaces.py`, `tests/test_consolidated_e2e.py`,
  `tests/test_simple_hub.py`, `tests/test_simple_hub_activities.py`,
  `tests/test_simple_hub_reports.py`, `tests/test_hub_analytics.py`,
  `tests/test_external_agency.py`, `tests/test_sql_catalogue_proposal_update.py`.
- Docs: `docs/CONSOLIDATED_DESIGN_IMPLEMENTATION_PLAN.md`,
  `docs/IMPLEMENTED_SYSTEM_FLOWCHART.md`, `docs/system_flowchart.svg`,
  `docs/SIMPLE_HUB_IMPLEMENTATION_PLAN.md`, `docs/Participation Agreement.txt`,
  `docs/PSU_Volunteer_Hub_System_Documentation.docx`,
  `docs/operations/SQL_CATALOGUE_PROPOSAL_UPDATE.md`, and
  `docs/qa/CONSOLIDATED_PHASE_A_{SCHEMA,WORKFLOW,REPORTS,ANALYTICS,INTEGRATION}.md`,
  `CONSOLIDATED_PHASE_B.md`, `CONSOLIDATED_PHASE_C.md`,
  `CONSOLIDATED_PHASE_D_BASELINE.md`, `CONSOLIDATED_PHASE_D_E2E.md`, this
  release note, plus older/unrelated QA notes.
- QA helpers: `scripts/qa/` (includes D1's
  `consolidated_migration_rehearsal.py`), `scripts/qa_director_overview_rearrange.py`,
  `scripts/seed_goal_commitments.py`, `app/external_agency_migration.py`.

**Other pre-existing/unrelated untracked data left untouched:** `.qa-publish-aop-staged/`,
`codegraph.json`, `design.md`, `output/`, `tmp/`, `review-1.jpg` … `review-4.jpg`,
and other SQL/DOCX/QA artifacts listed above. Any future commit must select
files deliberately; do not sweep all untracked data.

## 4. Verification summary

| Evidence | Result |
|---|---|
| Phase A schema (`docs/qa/CONSOLIDATED_PHASE_A_SCHEMA.md`) | 6 passed; existing hub suites 23 passed / 1 legacy mismatch later reconciled. |
| Phase A workflow / reports / analytics notes | 9 passed; 20 passed; 6 passed, 10 combined; sampled legacy `test_simple_hub.py` mismatches were reconciled in integration. |
| Phase A integration note | **58 passed, 0 failed**; compile, 173-template Jinja parse, `npm run build`, function-contract checks passed. |
| Phase B note | **74 passed, 0 failed**; compile, 178-template parse, CSS build passed. |
| Phase C note | **81 passed, 0 failed**; compile, 178-template parse, CSS build, contrast, whitespace passed. |
| D1 migration rehearsal (`CONSOLIDATED_PHASE_D_BASELINE.md`) | Dry run 53 changes, apply 53, rerun 0; tables 11 → 26; legacy rows/backfills retained. |
| D1 test baseline | `test_registration_ui.py` 33 passed / 3 xfailed; `test_ui_structure.py` 13 passed; owned + consolidated suites 93 passed / 3 xfailed in 256 s. |
| D2 two-campus E2E | **4 passed** twice (17.79 s each); related consolidated/hub suites **71 passed** in 245.96 s. |
| Full suite | Root `pytest` collection blocked by stray `instance/*/tests/` duplicate module names (environment). `pytest tests/` collected 1451 tests but did not finish in 15 min; bounded `test_app.py` sample 40 failed / 42 passed at 24 %, sampled failures are pre-existing-obsolete markup/role assertions. **Full-suite green is not claimed.** |
| Known baseline | 34 pre-existing failures were the D1 baseline; D1 updated assertions in two owned test files (33 passed/3 xfailed, 13 passed). They are not attributed to the consolidated implementation. |

Design/QA gates for rendered screens (Phase D step 5) and final flowchart
refresh (step 6) remain outside this workstream and must not be marked complete
from this document.

## 5. Outstanding institutional values

No value below was invented; explicit unconfigured states are implemented.

1. **Extension Agenda document and identifier** — title defaults to
   `Extension Agenda`; document and identifier remain unverified until supplied.
2. **Verified implementing-unit directory** — Campus → College →
   Department/Degree Program catalogue; uncatalogued submissions stay
   unverified; no inference from program names or historical activity titles.
3. **Approved evidence-applicability checklist content** — five versioned form
   templates exist; Coordinator applicability reasons are recorded per activity.
4. **Actual reporting dates and references** — calendar quarters are fixed;
   endorsement/submission dates require a reference; otherwise the exact label
   `Reporting deadline not configured` is shown.
5. **University calendar file** — no holiday is counted until a calendar file
   is supplied; the E2E uses a synthetic `UniversityCalendar` row only.
6. **Retention and private-link expiry policy** — shown as not configured; no
   automatic deletion period was added.

## 6. Risks and known defects

Documented risks carried from the plan:

- **R1 — non-atomic `next_reference()`** (`app/services/hub_tracking.py:216-229`):
  read-then-increment without a lock; multi-worker collisions possible. The E2E
  observed an additional defect: after three collisions the function returns an
  unchecked candidate and the insert fails on the UNIQUE constraint. Proposed
  fix: check all candidates and retry the insert on `IntegrityError` under a
  transaction-level lock.
- **QR reference suffix** (`app/routes/hub_reports.py:132`): the quarter suffix
  is appended after uniqueness checking, so a repeated quarter can regenerate
  an existing full reference. Proposed fix: include the suffix in generation.
- **R2 — process-local rate limiting** (`app/routes/hub_public.py:19-33`):
  in-process deque; not a shared-store limit for multi-worker deployment.
- **R3 — publication concurrency** (`app/routes/simple_hub.py:945-968` and
  `app/services/hub_activity.py:61-70`): `with_for_update()` plus proposal
  recheck; no two-session race test was run.
- **R4 — snapshot document retention** (`app/services/hub_reports.py:212-275`):
  frozen reports store descriptors, not binaries. Documents referenced by
  endorsed/confirmed versions must never be overwritten or deleted; retention
  is unconfigured, so no automatic deletion was added.
- **Live category rows** (`app/routes/hub_reports.py:405-408`): indicator codes
  are saved on report items but no route calls
  `app/services/hub_categories.py:19 set_categories()`. Proposed fix: persist
  live categories in the save-item activity path.
- **Overlapping-report category undercount** (`app/services/hub_analytics.py:271-282`):
  `setdefault()` keeps the first empty category list when a later frozen row
  has codes. Proposed fix: merge/replace when new codes exist.
- **R5 — verification gap:** no real device, keyboard audit, screen reader or
  pixel screenshot; rendered design gates not run by D2.
- **R6 — institutional values:** see section 5; unconfigured labels are
  intentional and must not be replaced with guesses.
- **R7 — legacy baseline:** 34 pre-existing failures were handled only in the
  two D1-owned test files; full suite is not green.
- **Shared app-context login cache:** tests in one `with app.app_context()`
  share `g._login_user`; the new E2E re-runs `login()` when switching clients.
  This is a test-harness constraint, not a production defect.

## 7. Local delivery, rollback and limitations

Delivery is the working tree only: four new files from this workstream, all
uncommitted. Rollback for D2 is deleting
`tests/test_consolidated_e2e.py`, `docs/qa/CONSOLIDATED_PHASE_D_E2E.md` and this
release note; no data rollback is needed. A wider rollback of the consolidated
implementation must retain user data, uploads, publication snapshots and review
history; a production downgrade needs matching database recovery, not code alone.

No commit, push, deploy, operational migration, real database seed or publish
was performed. Railway/remote publication and deployment remain separate
user-authorized steps.
