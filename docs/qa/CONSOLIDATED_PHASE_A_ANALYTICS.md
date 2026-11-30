# Consolidated Phase A — Analytics and tracking QA note

Date: 27 November 2026. Workstream 4/4. Planning reference:
`docs/CONSOLIDATED_DESIGN_IMPLEMENTATION_PLAN.md` Phase A items A1, A2, A7, A10.

## Files changed

- `app/services/hub_analytics.py`
- `templates/hub/analytics.html`
- `app/services/hub_tracking.py`
- `templates/hub/components.html`
- `tests/test_consolidated_analytics.py` (new)
- `docs/qa/CONSOLIDATED_PHASE_A_ANALYTICS.md` (new)

No other file was edited. Routes, models, migration, commands, demo seed, other
services, other templates, other tests, the plan document, and other QA notes
were left untouched. No commit, push, migration, server start, or deploy.

## Implemented

### Analytics service

- Three named views: `overview_metrics`, `comparison_metrics`,
  `needs_attention_metrics`, aggregated by `analytics_views`. `live_metrics`
  attaches them as `live['views']` so the existing analytics route and template
  can use them without a route change.
- Live Results and Endorsed Accomplishments stay separate. Live values come from
  proposals, activities, attendance and draft reports; endorsed values come only
  from current frozen versions.
- Every rendered number is a source dict with `label`, `value`, `url`, `note`.
  Missing target, commitment, accomplishment, deadline reference and distinct
  evidence stay `None` and render as "Not recorded", never `0`.
- Target versus summed commitments: display-only comparison, never writes back.
  A positive difference is labelled overachievement and is not clamped.
  Accomplishment versus target and commitment is computed only when both sides
  are recorded. Per-campus rows compare commitment with endorsed accomplishment.
- Proposal processing days, awaiting-decision count and confirmed proposals
  versus linked activities are in the Comparisons view. Opening a call is not
  recorded as approval.
- Verified presence, beneficiary encounters, distinct-person evidence, and data
  coverage are in the Overview view. Encounters are never converted into
  distinct persons, impact, satisfaction or service hours. Quarterly
  distinct-person counts are never summed into an annual claim.
- Results by campus, category, SDG, implementing unit and reporting period are
  grouped with scoped source links.
- Reporting completeness, explicit overdue deadlines, evidence-linked
  follow-up, unconfigured values and superseded history are in the Needs
  Attention view. An overdue label requires an explicit deadline.
- Indicator groups 69 and 82 are reported separately with their codes and
  labels. One activity with several codes adds to each relevant category total
  but to the overall count only once.
- Superseded versions are listed with a badge and excluded from totals.
  `reports.current_reports()` drops corrected versions. Activity dedupe keys
  come from frozen `activity_id` or activity reference, so overlapping
  project, quarterly and annual reports and multi-goal activities count once.
  Category totals are built from the deduped activity set, not summed per
  report. Older frozen rows without activity detail keep a report-scoped
  fallback count.

### Tracking

- `tracking_state` returns the five tracking facts plus `reference`, explicit
  `deadline` and an append-only `history` derived from the same action rows
  that set `waiting_since`. Existing return keys are unchanged, so the nine
  callers and existing tests keep working.
- Overdue is true only when a `ProposalCall` is open and has an explicit past
  `deadline_at`. No deadline means no overdue label.
- `components.html` renders Reference, Current stage, Responsible role and
  campus, Waiting since, Next action, and an actor/time/action/revision history
  disclosure. It accepts the legacy `actions` argument and falls back to
  `state.history`. It states that opening a submission period does not record
  approval.
- `coverage(masterlist, strict=False)` keeps the legacy "a record exists"
  default. With `strict=True` it requires approving authority, identifier,
  decision date, supporting document or reusable document, and the exact
  covered revision on every masterlist item. The opt-in preserves existing
  callers while giving the route workstream the Phase A gate.
- `next_reference(..., attempts=3)` rechecks the sequence before returning.
  It is still a read-then-increment: a code comment records risk R1 and the
  caller-side `IntegrityError` retry requirement.

### Template and design

Three named views are selectable through `?view=overview|comparisons|needs_attention`.
The filter form carries the active view in a hidden field. Source tables expand
in place with native `<details>`; source records open read-only detail links
with explicit `aria-label` values. No new colours, gradients, icons or CSS were
added. Existing PSU classes (`panel`, `hub-list`, `hub-table`, `hub-kind`,
`scope-note`, `badge`, `btn`, `table-scroll`, `hub-timeline`) were reused.
Desktop and narrow widths use the existing role shell and wrapping hub styles.

## Verification

- `python -m py_compile app/services/hub_analytics.py app/services/hub_tracking.py` — pass.
- Jinja parse of `templates/hub/analytics.html` and `templates/hub/components.html` — pass.
- `py -m pytest tests/test_consolidated_analytics.py -q` — 6 passed.
- `py -m pytest tests/test_consolidated_analytics.py tests/test_hub_analytics.py -q` — 10 passed.
- Related regression suites (`test_hub_analytics.py`, `test_simple_hub.py`,
  `test_simple_hub_activities.py`, `test_simple_hub_reports.py`,
  `test_consolidated_reports.py`, `test_consolidated_workflow.py`) — 44 passed,
  2 failed. Both failures are in `tests/test_simple_hub.py`:
  `test_return_and_revision_keep_history` (returns 400 because the route now
  requires the A4 PDF-decision note) and `test_approval_coverage_gates_confirmation`
  (approval POST returns 400 because the route now requires coverage fields).
  They are route-side parallel-work changes in workstream 2, not caused by the
  analytics or tracking files in this workstream.
- Web Interface Guidelines gate applied to both changed templates: semantic
  `<a>`, `<button>`, `<details>`, `<table>`; labels wrap every filter control;
  `aria-current="page"` on the active view; `aria-label` on every total,
  breakdown and follow-up link; explicit empty states; query parameters carry
  view and filter state; no dead controls, images, inline handlers, animations
  or zoom blocking. No in-scope defect found.

## Design critique and skill gates

- Design Critique (current state and proposed view): no high-severity defect
  found. Hierarchy is h1 then view h2 then metric h3; the three views answer
  distinct questions ("what happened", "how it compares", "what needs a
  decision"). Category codes live in disclosures so the headline stays scannable.
- Optional preferences not applied: tabular numerals for number columns and a
  browser-driven keyboard/mobile pass would require CSS or browser files owned
  by other workstreams.
- Skills loaded and applied: `caveman` (voice), `ponytail` full, `antislop`
  core in DURING mode (session override), `antislop-ui`, `antislop-human`,
  `antislop-layoutmobile`, `frontend-design`, `web-design-guidelines`.

## Outstanding institutional values

These stay unconfigured and are shown explicitly, never invented:

- Extension Agenda document and identifier.
- Verified implementing-unit directory.
- Approved evidence-applicability checklist content.
- Actual campus endorsement and university submission dates and references.
- University calendar file.
- Retention and private-link expiry policy.
- University target and campus commitments remain manually entered; only
  values actually recorded are compared.

## Limitations

- No server, real database, screenshot, device emulation, or keyboard click-through
  was performed. Browser verification and mobile breakpoint evidence remain open
  for Phase C.
- Loaded and served pages are server rendered; loading and error states come
  from the existing platform, not from these templates.
- The analytics route is owned by another workstream, so the three views are
  exposed through `live['views']` and selected by query parameter rather than
  by a new route parameter.
- Strict approval coverage is available as an opt-in; the route workstream must
  call `coverage(masterlist, strict=True)` to enforce the Phase A gate.
- `next_reference()` remains non-atomic across workers (risk R1).
