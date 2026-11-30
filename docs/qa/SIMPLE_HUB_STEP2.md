# QA: Simple Hub step 2 (26 November 2026)

## Scope

Approved-proposal integration with existing activities only. No Step 3 or 4 work. No real database
was migrated or seeded, and nothing was deployed or published.

## Behavior added

- Coordinator picks a confirmed proposal in `/hub/activities/new`. Available details are copied
  into the existing `activity:new` posting draft, including the uploaded proposal document.
- Proposal-driven postings are saved with `lifecycle_status='draft'`. A separate review page
  publishes them after rechecking confirmation, campus ownership, frozen version and schedule.
- Several activities may link to one confirmed proposal revision through `HubActivityLink`.
- External-agency references and the five-working-day report requirement are stored as recorded
  data. No approval is inferred.
- Tracking uses the Step 1 timeline: draft creation, external reference updates and publication
  append actions; reference, stage, responsibility, waiting since and next action are derived.

## Verification

- `tests/test_simple_hub_activities.py`: 6 passed. Covers creation gating and prefill, multiple
  activities per proposal, volunteer listing and direct-URL visibility before and after
  publication, role/campus authorization, stale or unapproved proposal publication rejection, and
  external-agency requirement plus tracking actions.
- `tests/test_simple_hub.py`: 7 passed (Step 1 unchanged).
- Regression subset: 46 passed with 6 failed after the final fix. The remaining five failures are
  the pre-existing `test_ui_structure.py` failures recorded in earlier QA notes. One initial
  `test_activity_journeys.py` failure was caused by hiding cancelled details; the direct-URL filter
  was narrowed to hide drafts but retain cancelled details, after which 11 related tests passed.
- Jinja parse: 167 templates parse. Python compile clean. Whitespace and em dash scans clean.
  `npm run build` clean.

## Enforcement matrix

- Coordinator: own campus only for proposal selection, draft review and publication.
- Director and volunteer: no access to the new draft or publish routes.
- Proposal status must be `confirmed` and version must match the frozen link at creation and under
  a row lock at publication. Returned, submitted, endorsed or stale proposals are rejected.
- Volunteers see only `approved` activities in listings, direct URLs and registration. Cancelled
  details remain viewable as before; drafts return 404.

## Audit

Fetched the current Web Interface Guidelines. No in-scope findings: native buttons and links,
visible labels, wrapped checkbox, specific button labels, empty states and preserved PSU classes.
No new palette, motion or decoration.

## Limitations and rollback

- No browser screenshot or device emulation this pass. Verification used tests, Jinja parse and
  build checks.
- The five-working-day rule is recorded as data and a visible statement only. Computing an exact
  due date is Step 3.
- Rollback removes `HubActivityLink`, the three new templates, `hub_activity.py`, the new routes and
  the surgical hunks in `workspace.py`, `proposal.py` and `events.py`. Existing activities and
  registrations are untouched by that rollback.
