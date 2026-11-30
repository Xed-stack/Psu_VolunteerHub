# QA: Simple Hub step 1 (26 November 2026)

## Scope

Proposal intake, masterlists, approval confirmation and tracking only. No real database was
migrated or seeded. No deployment or publish.

## Verification

- `tests/test_simple_hub.py`: 7 passed. Covers call upload and release, campus period and public
  link, deadline and file validation, submission receipt, proposal return and versioned
  resubmission, masterlist creation and endorsement, masterlist return and revision, approval
  coverage gating, tracking derivation, and role/campus document authorization.
- Regression subset: 78 passed, 5 skipped, 5 failed. All five failures are the pre-existing
  `tests/test_ui_structure.py` failures recorded in earlier QA notes: component templates
  without `{% extends %}` (now including `hub/components.html`) and unmodified sidebar/auth
  assertions. No new failure source.
- Jinja parse: 164 templates parse. Python compile clean. Whitespace and em dash scans clean.
  `npm run build` clean; the new `hub-` and `public-` selectors are in `static/styles/app.css`.
- Migration: the guarded helper planned seven additive tables on a disposable SQLite file with
  only parent tables and applied them on that file only. The disposable file was removed.

## Design and accessibility audit

Fetched the current Web Interface Guidelines before the gate.

- No in-scope findings after removing placeholder tracking strips from list screens. Tracking is
  shown only on real records, so no invented stage or waiting time is displayed.
- Native `<a>` navigation and `<button>` actions, visible `<label>` on every field, labelled
  iframe, image with `alt` and dimensions, scoped table headers, alerts on errors and clear
  empty states on list screens.
- Reused PSU role and public shells, panels, buttons and tables. No new palette, motion or
  third-party viewer. Focus styling comes from the shared shell.
- Mobile: primary viewing action becomes full width below 767px, targets are at least 44px,
  forms use one column and tables use `overflow-wrap:anywhere` to contain overflow.

## Limitations

- No browser screenshot or device emulation; verification used tests, Jinja parse and rendered
  markup inspection.
- Rate limiting is process-local and must move to a shared store before multi-worker deployment.
- `next_reference()` allocates from a read and a later insert. It is not concurrency-safe.
- Public receipt links do not expire in step 1.
- Decimal/date rendering follows the existing PSU server-rendered convention, not `Intl.*`.
