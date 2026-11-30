# Consolidated Phase A workflow QA — 27 November 2026

Scope: workstream 2 (proposal / approval / activity workflow). Only the files
listed under "Files changed" below were edited. No commit, push, deploy, server
start, real database write, or migration was performed.

## Design read before implementation

- Direction source: `design.md` and the existing PSU hub templates. Dials stay
  ENERGY 2 / RHYTHM 2 / MOTION 1. Palette, type, radius, and spacing stay on the
  established PSU tokens (`#00408B`, `#001A41`, `#F6BF22`, `#111C2C`).
- One focal action per screen: review decisions, evidence recording, and
  publication keep their existing primary/outline button hierarchy.
- Structure follows the real workflow: call setup, proposal decision, batch
  coverage, then activity. No template filler and no new CSS file.
- Unconfigured institutional values are stated as text, never filled with
  invented document identifiers, holidays, or dates.
- Mobile: fields reuse the existing single-column `.hub-form`, `.panel`, and
  `.hub-tracking` patterns. Native `input type="date"`/`number` and `<select>`
  keep the existing 44px control styles. No new grid, hover-only control, or
  overflow container was introduced.

## Rules implemented

### Annual call

- `CallMemorandum` fields edited in place at `/hub/calls/<id>/edit`; a second
  POST to `/hub/calls/new` with the same year returns 409 with the instruction
  to edit the existing call.
- Director-only `/hub/calls/<id>/target` writes a positive university target.
  Coordinator-only `/hub/calls/<id>/commitment` writes a positive campus
  commitment, memorandum receipt flag, optional descriptor, and timestamp.
- `_planning_state()` sums recorded commitments for display only. It never
  mutates the target or a commitment. Overachievement is shown as the positive
  difference; campuses without a recorded value are listed as unrecorded.
- A planning identifier is stored only when supplied. Verification requires
  both an uploaded document and an identifier. Missing values render
  "Planning reference not configured" and "University target not configured".

### Proposal review

- Accept, return with correction note plus cycle-bound deadline and explicit
  new-PDF decision, and reject with reason are distinct POST routes.
- Coordinator findings for campus ownership, completeness, and alignment are
  stored in `review_findings` and `ProposalUnitReview`. A catalogued unit is
  verified only through this review; an uncatalogued unit stays unverified and
  no catalogue row is created. College-level proposals have no department
  requirement.
- Masterlist selection filters out superseded revisions and records the exact
  selected revision number.

### Masterlist and approval

- Approval evidence requires approving authority, approval identifier, decision
  date, supporting document, and a covered revision matching the frozen masterlist
  item. A shared `ApprovalDocument` may cover several proposals via
  `batch_document_id`.
- Local `_approval_coverage()` gates "Confirm Institutional Approval". The
  template lists each coverage gap by field.
- Director return records the reason, notifies campus Coordinators, and creates
  the replacement masterlist revision before re-endorsement. The revise action
  reuses that revision instead of creating a duplicate.
- Confirmation notifies campus Coordinators. Wording states that this records
  external authorization, not committee, council, Presidential, or Board action.

### Activities

- Proposal-driven drafts carry campus, implementing unit, annual cycle, and
  planning alignment into both the posting draft payload and `HubActivityLink`.
- External-agency record stores participant clearance references and the
  configured calendar reference. Five-working-day due date is calculated only
  from an imported university calendar; otherwise the page states "Reporting
  deadline not configured" and "University calendar not configured".
- Approval still does not publish. The existing publication transaction and its
  approval/ownership/schedule recheck are unchanged.
- The activities view derives an "Ended but Incomplete" queue with separate
  attendance and required-evidence reasons.

## Verification performed

- `python -m py_compile app/routes/simple_hub.py app/services/hub_activity.py`:
  PASS.
- Jinja parse of all 11 changed templates through `create_app('testing')`:
  PASS; repeated after the final guideline edits.
- `.venv\Scripts\python.exe -m pytest tests/test_consolidated_workflow.py -q`:
  **9 passed**.
- Related regression run
  `tests/test_simple_hub.py tests/test_simple_hub_activities.py
  tests/test_simple_hub_reports.py tests/test_hub_analytics.py
  tests/test_consolidated_schema.py -q`: **27 passed, 3 failed**.

### Legacy failures caused by the confirmed rules

- `tests/test_simple_hub.py::test_return_and_revision_keep_history` (400 instead
  of 302): the old POST supplies only a note. Confirmed decision 9 requires an
  explicit new-PDF decision and a cycle-bound deadline; the note must state the
  decision. This test needs an update to the new form contract.
- `tests/test_simple_hub.py::test_approval_coverage_gates_confirmation` (400 at
  evidence recording): the old POST supplies no approving authority and no
  supporting document for the second record. Confirmed decision 8 requires all
  coverage fields on every included revision. This test needs an update to the
  full-coverage form.
- `tests/test_simple_hub_reports.py::test_five_working_day_requirement` (due date
  stays `None`): caused by the calendar requirement already present in
  `app/services/hub_reports.py::record_report_deadline` from parallel schema
  work; this workstream did not edit that service or remove that call. It is a
  parallel-work failure, not caused by the new route fields.

No failure was hidden by weakening a confirmed rule.

## Skill gates

- `antislop` core in during mode (explicit session instruction), `antislop-ui`,
  `antislop-human`, `antislop-layoutmobile`, `ponytail` full, `frontend-design`
  design read, and current `web-design-guidelines` fetched from the source URL.
- Guideline review: every new form control has a wrapping visible `<label>`,
  native input type, explicit `name`, and `autocomplete="off"` for codes and
  counts; actions are `<button>` or `<a>`; empty and status states use
  `role="status"`; no icon-only controls, images, new CSS, animation, or
  decorative badge was added.
- Remaining guideline limitations: no destructive-action confirmation dialog
  was added because the project uses explicit labelled buttons and flash
  feedback, not nested dialogs; no browser screenshot, keyboard-only pass, or
  device-width measurement was performed in this workstream. Focus, hover, and
  active states are inherited from the existing PSU CSS and were not visually
  verified.

## Outstanding institutional values

- Extension Agenda document and identifier (reference title is the default
  "Extension Agenda"; no identifier is invented).
- Verified implementing-unit directory.
- Approved evidence-applicability checklist content.
- Actual campus endorsement and university submission dates and references.
- University calendar file (the five-working-day rule stays unconfigured until
  supplied).
- Retention and private-link expiry policy (no automatic period introduced).

## Files changed

- `app/routes/simple_hub.py`
- `app/services/hub_activity.py`
- `templates/hub/calls.html`
- `templates/hub/call_form.html`
- `templates/hub/call_detail.html`
- `templates/hub/call_open.html`
- `templates/hub/proposals.html`
- `templates/hub/proposal_review.html`
- `templates/hub/masterlists.html`
- `templates/hub/masterlist_detail.html`
- `templates/hub/activities.html`
- `templates/hub/activity_start.html`
- `templates/hub/activity_review.html`
- `tests/test_consolidated_workflow.py` (new)
- `docs/qa/CONSOLIDATED_PHASE_A_WORKFLOW.md` (new)
