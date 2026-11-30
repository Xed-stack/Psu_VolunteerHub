# Consolidated Phase A QA — Public Submission and Reports/Evidence

Date: 27 November 2026. Branch: `codex/ui-workflow-overhaul`. Work in the working tree only;
no commit, push, migration, seeding or deploy was performed.

## Scope

Workstream 3/4 of `docs/CONSOLIDATED_DESIGN_IMPLEMENTATION_PLAN.md` Phase A.
Owned files only; model, migration, command, demo-seed, workflow route, analytics,
tracking, activity, document and other template work stayed with other workstreams.

## Files changed

- `app/routes/hub_public.py`
- `app/routes/hub_reports.py`
- `app/services/hub_reports.py`
- `templates/public/form.html`, `receipt.html`, `status.html`, `closed.html`
- `templates/hub/reports/index.html`, `detail.html`, `templates.html`
- `templates/hub/reports/consolidation.html`, `templates/hub/reports/incomplete.html` (new)
- `tests/test_consolidated_reports.py` (new)
- `tests/test_simple_hub_reports.py` (one five-working-day expectation only)

## Rules implemented

### Public submission

- Proposal title and planning alignment are captured on submission and revision.
- Campus and planning year come from the signed call link. No `campus_id` or `year`
  form field exists and posted overrides are ignored; `campus_id` always comes from `call.campus_id`.
- Unit selector offers catalogued campus units plus "Other, for verification".
  Free text sets `uncatalogued=True`; every submission stays `unit_verified=False`
  until Coordinator review. No `ImplementingUnit` row is created by a submission.
- A posted `unit_id` must exist and belong to the linked campus.
- Receipt, status, revision and unavailable-link states are retained. Status shows
  the current version, unit verification state, correction deadline and PDF requirement.
  Revision is hidden when the return or call window has closed; a required new PDF is enforced.

### Reports and evidence

- Form applicability stays categorical (`Required` / `Not applicable`), never a decimal
  score. The route requires a reason for every recorded decision; `Not applicable`
  also requires a reason and `Required` requires its document. Outreach Evaluation is
  described as post-activity evaluation, not approval scoring.
- Indicator groups 69 Outreach and 82 Volunteerism are multi-selected with codes retained
  in `HubReportItem.category_codes` as `{group, code, label}`. Category totals are listed
  per code; overall activity count deduplicates by activity. Conducted/Participated stays
  a separate Coordinator-entered classification.
- Beneficiary encounters (whole number) and distinct-person-supported flag are stored per
  item, summed/OR-ed into the frozen snapshot and kept separate from attendance evidence.
- Exclusions carry a reason, are validated against included activities, and excluded rows
  are absent from frozen activities and overall/category totals.
- A correction creates a new version with `replaces_id` and `supersedes_id`. The prior
  version becomes `superseded` when the corrected version is endorsed, stays readable,
  and `current_reports()` filters it from current totals. The legacy expectation that the
  prior version is `returned` immediately after `/revise` is preserved.
- Director consolidation accepts only current endorsed/submitted versions with a frozen
  snapshot. The consolidated snapshot deduplicates activities across sources, lists
  source references, and exports only from that frozen snapshot.
- OVPREI submission and receipt are separate records. Receipt can be recorded only after
  a submission; the submission itself is unchanged by the receipt.
- Annual drafts reuse `activity_ids`, category codes and evidence descriptors from selected
  current endorsed reports; no activity or evidence is re-encoded.
- Reporting deadline and external-agency five-working-day deadline show explicit
  unconfigured states. `record_report_deadline()` computes a date only from an imported
  university calendar; no holiday is invented. Supplying a dated, referenced deadline
  replaces the unconfigured label.
- Unendorsed reports remain campus-private. Endorsement freezes totals and evidence
  descriptors; snapshots and exports contain names and versions only, never private
  paths, binaries or named rosters. Frozen flags `documents_excluded` and
  `rosters_excluded` are explicit.
- Ended-but-incomplete queue is derived, with separate attendance and evidence reasons,
  visible to the Coordinator for their campus and as a read-only variant for Director.
- Destructive or consequential actions use the existing `data-confirm` pattern on report
  pages (the shared `role_base.html` loads `confirm-submit.js`). Status feedback uses
  existing flash messages and `role="status"` notices. No new decoration or CSS was added.

## Verification

Commands run with the project virtual environment `.venv\\Scripts\\python.exe`.

- `python -m compileall` on the three edited Python modules: OK.
- Jinja `Environment.parse` over all nine edited templates: OK.
- `pytest tests/test_consolidated_reports.py tests/test_simple_hub_reports.py -q`:
  **20 passed**.
- Adjacent suites `test_simple_hub.py`, `test_simple_hub_activities.py`,
  `test_hub_analytics.py`, `test_consolidated_workflow.py`, `test_consolidated_schema.py`:
  **30 passed, 2 failed**. Both failures are in `tests/test_simple_hub.py` and are
  caused by parallel workstream 2 tightening `proposal_return` (now needs `needs_new_pdf`
  and an in-cycle deadline) and approval coverage (now needs authority/identifier/document).
  Those tests and routes are outside this workstream and were not edited.

No server was started. No real, preview or throwaway database was opened by these tests;
all used freshly created in-memory SQLite through the existing `create_app('testing')`
fixture pattern.

## Design gates

- `antislop` core and `antislop-ui`: no new colour, gradient, icon, badge, glow, shadow or
  animation. Every added section maps to a real workflow decision (scope, unit, indicators,
  exclusions, deadline, submission/receipt). No generated decoration.
- `antislop-human`: all new inputs are wrapped in visible `<label>` elements; email uses
  `type="email"`, counts use `type="number"` with `min`/`step`, dates use `type="date"`.
  Status and empty states use text, not colour alone. Existing focus styles and PSU tokens
  are reused; no `outline` rule was touched.
- `antislop-layoutmobile`: no new multi-column grid or fixed-width child. Added fields are
  block-level labels that stack at narrow widths; no new horizontal overflow source.
- `ponytail` full: reused existing components (`hub-form`, `panel`, `field`, `hub-check`,
  `hub-list`, `scope-note`, `tracking_strip`, `data-confirm`, tracking actions, signed
  document tokens) and added only the routes/services needed for the named rules.
- `frontend-design` read: PSU public-service identity, calm ENERGY 1 / RHYTHM 1 / MOTION 1
  retained from the existing shell. One focal action per screen (submit on public form,
  endorse/export or consolidation on report pages); explanatory scope notes sit under the
  controlling field instead of decorative headings.
- `web-design-guidelines` (fetched 27 November 2026): reviewed the changed templates.
  Native `<button>`, `<a href>`, `<label>`, `<fieldset>`/`<legend>`, semantic `h1`/`h2`,
  meaningful `name` and correct input types used. Inline error focus management and
  `autocomplete` attributes remain a project-wide pre-existing pattern and were not added
  here; no new dead control remains (`data-confirm` was removed from the public form because
  `public_base.html` does not load the confirm script).

## Outstanding institutional values

No fabricated value was supplied. Still unconfigured: Extension Agenda document and
identifier; verified implementing-unit directory; approved evidence-applicability checklist;
actual campus endorsement and university submission dates; university calendar file;
retention and private-link expiry policy. Director is labelled "Extension Services Director"
where workspace headings are introduced by other workstreams; no new Admin duty was added.

## Limitations

- No browser run, screenshot, physical-device, keyboard-only or screen-reader audit was
  performed; no server was started as instructed. Mobile and focus claims are source-level.
- No CSS build was needed: no CSS source or generated CSS was edited.
- Consolidation and annual routes are service- and route-level only; the four workspace
  shells in Phase B own their final composition.
- Two adjacent legacy tests remain failing from parallel workstream changes (listed above).

## Rollback

Revert only the files listed above. Data written by the new routes is additive JSON/status on
existing rows plus new consolidated/receipt/deadline/exclusion rows; retaining those rows
with an older route version is safe. Do not delete reports, versions, documents or tracking
history. Restore the original `tests/test_simple_hub_reports.py` assertion only if also
restoring the pre-decision calendar behaviour.
