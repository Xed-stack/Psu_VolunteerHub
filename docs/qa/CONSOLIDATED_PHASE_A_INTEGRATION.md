# QA: Consolidated Design Phase A integration, 27 November 2026

## Scope

Integration only. Phase A was implemented by four workstreams. This pass reconciled cross-workstream issues, ran focused verification, and recorded limits. No new feature was added.

## Files changed in this pass

- `tests/test_simple_hub.py`: two legacy tests updated to the confirmed decisions.
- `app/routes/simple_hub.py`: strict approval gate call and analytics view wiring.
- `app/simple_hub_demo.py`: authority and covered revision on seeded approval evidence.
- `docs/CONSOLIDATED_DESIGN_IMPLEMENTATION_PLAN.md`: Phase A status and integration notes.
- This QA note.

All other workstream files were read and verified, not edited.

## Reconciliations

1. Legacy return test. `test_return_and_revision_keep_history` posted only a note. The confirmed rule requires the return note to state whether a new PDF is required, a same-cycle deadline, and the `needs_new_pdf` choice. The test now posts `needs_new_pdf=yes` and a future `return_deadline`, and asserts `requires_new_pdf` plus the stored note. Code was not weakened.
2. Legacy approval test. `test_approval_coverage_gates_confirmation` posted only reference, date, and a document. The confirmed gate requires authority, identifier, decision date, supporting document, and exact covered revision. The test now posts `approving_authority`, `approval_identifier`, `decision_date`, `covered_revision`, and a document for both proposals. Code was not weakened.
3. Strict gate. `confirm_approval` in `app/routes/simple_hub.py:811` originally used the local `_approval_coverage()`. It now calls `tracking.coverage(masterlist, strict=True)`, which enforces all five fields through `hub_tracking._approval_complete` at `app/services/hub_tracking.py:111-135`. The local helper remains for the template's reason display.
4. Analytics wiring. `/hub/analytics` previously passed only `live_metrics()` and `endorsed_metrics()`. It now computes `analytics_views()` once and exposes it as `live.views` (the key read by `templates/hub/analytics.html:10`) and as a top-level `views` context value. No duplicate recomputation.
5. Demo seed. `app/simple_hub_demo.py:169-171` now sets `approving_authority` and `covered_revision` so the fully covered demo batch satisfies the strict gate. Synonyms `approval_reference` and `approval_date` still write `approval_identifier` and `decision_date`.
6. Public function contract. Import and attribute check passed for `validate_form_statuses`, `coverage`, `analytics_views`, `is_configured`, `set_categories`, `feed`, and the approval synonyms. No workstream removed a name used elsewhere.

## Five-working-day consistency

`tests/test_simple_hub_reports.py:145` still asserts the pure weekday calculation, Friday 20 November 2026 plus five weekdays equals Friday 27 November 2026. Lines 172-173 assert that no due date is stored when no university calendar is supplied. `hub_reports.record_report_deadline` returns `None` unless `hub_calendar.is_configured()` is true. Both expectations are consistent with the confirmed rule. No holiday list is invented.

## Verification

Combined focused suites:

`pytest tests/test_consolidated_schema.py tests/test_consolidated_workflow.py tests/test_consolidated_reports.py tests/test_consolidated_analytics.py tests/test_simple_hub.py tests/test_simple_hub_activities.py tests/test_simple_hub_reports.py tests/test_hub_analytics.py -q -p no:cacheprovider`

Final result: **58 passed, 0 failed**. The first run had 2 failures, both legacy test mismatches listed above; both were fixed in the tests. No Phase A code regression remains in this subset.

Other checks:

- Python compile on the three changed `.py` files: passed.
- Jinja parse across `templates`: passed, 173 templates.
- `npm run build`: passed.
- Model and function contract assertions: passed.
- Guarded seed, wrong target: refused with `Refusing to seed any database except the approved throwaway local hub.` Exit 1. No write.
- Guarded seed, approved throwaway path: refused by schema drift, see below. No write.

## Seed and schema limitation

The approved throwaway file `C:\Users\arlro\AppData\Local\Temp\opencode\psu_local_hub.db` was created before Phase A. It lacks new columns such as `hub_call_memoranda.year`. `seed_simple_hub_demo()` therefore fails at its first query with `sqlite3.OperationalError: no such column: hub_call_memoranda.year`. The seed code itself is current with the additive schema; a model contract check confirms the new fields and synonyms exist. No migration was applied in this pass, and no real, preview, or production database was touched.

Proposed fix, owned by Phase D: apply the additive migration `migrations/20261127_consolidated_design.sql` to the throwaway SQLite file during isolated rehearsal, or recreate that file, then rerun the guarded seed. Both actions need the Phase D authorization gate.

## Failure classification

- Initial 2 failures: legacy test expectations, fixed in `tests/test_simple_hub.py`. Not code regressions.
- Final failures: none in the combined focused subset.
- Known pre-existing baseline failures, not run in this subset: 29 in `tests/test_registration_ui.py` and 5 in `tests/test_ui_structure.py`, 34 total. They remain untouched.
- Full suite, browser, server, mobile, keyboard, and screenshot verification were not run. No server was started.

## Outstanding defects owned by others

None found in the four workstream-owned implementation files. The throwaway schema drift is an environment/Phase D rehearsal item, not a code defect. If the strict gate must also be used by any other confirmation caller, that caller is outside this integration scope.

## Outstanding institutional values

Still unconfigured by design: Extension Agenda document and identifier; verified implementing-unit directory; approved evidence-applicability checklist content; actual campus endorsement and university submission dates; university calendar file; retention and private-link expiry policy.

## Rollback

Revert the five files listed above. No database rows were changed, no migration was applied, and no server state was modified. The approved throwaway SQLite file remains byte-identical to its pre-pass state.
