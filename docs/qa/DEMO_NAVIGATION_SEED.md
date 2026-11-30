# QA: Hub navigation and throwaway demo seed (27 November 2026)

## Files changed or created

- `app/ui.py`: `PAGES` entries for staff hub endpoints with dedicated `ui_section` values.
- `templates/partials/sidebar.html`: role-specific Outreach Workflow group.
- `templates/partials/mobile_nav.html`: contained, scrollable hub link row for staff only.
- `templates/workspace/overview.html`: compact Outreach Workflow queue card for Coordinator and Director.
- `ui/app.css` and generated `static/styles/app.css`: mobile hub row sizing and reserved bottom padding.
- `app/simple_hub_demo.py`: guarded, idempotent demo seed.
- `app/commands.py`: `flask seed-simple-hub-demo --database <approved throwaway path>`.
- `app/services/hub_tracking.py`: skip `ApprovalRecord` in the tracking feed (it has no document reference).
- This note.

## Navigation

Coordinator sidebar: Proposals, Masterlists, Activity Drafts, Reports, Tracking, Analytics.
Director sidebar: Calls, Masterlists, Reports, Analytics. Director form templates remain in `/hub/reports`.
Volunteer navigation unchanged. Mobile nav gets the matching staff-only hub row; volunteers get none.

## Seed

Command run:
`flask seed-simple-hub-demo --database C:/Users/arlro/AppData/Local/Temp/opencode/psu_local_hub.db`
with `DATABASE_URL=sqlite:///C:/Users/arlro/AppData/Local/Temp/opencode/psu_local_hub.db`.

Result: `seeded: memo=MEM-DEMO-CALL, calls=2, proposals=5, masterlists=3, reports=2`. A second run returned `already-seeded` and changed nothing. The seed refuses every database except that exact disposable path, and requires SQLite.

Seeded: released Director memo; two open campus calls with tokens; five proposals across two campuses including a returned submission and its version 2 revision; draft, fully covered confirmed, and deliberately incomplete endorsed masterlists; approval evidence with authority/reference/date/supporting PDF; draft, published, external-agency (five-working-day due date) and ended activities; registration and attendance; five working form templates; required/not-applicable form decisions; quarterly draft and endorsed frozen report with OVPREI reference.

## HTTP verification against the running server

- Coordinator sidebar hub links: all six present; Outreach Workflow group present; all six hub pages returned HTTP 200.
- Director sidebar hub links: all four present; Outreach Workflow group present; all four hub pages returned HTTP 200.
- Volunteer dashboard sidebar: no hub links; Outreach Workflow absent; all six hub URLs returned HTTP 403.
- Active states: `/hub/calls` highlights Calls, `/hub/reports` highlights Reports, `/hub/proposals` highlights Proposals, `/hub/analytics` highlights Analytics in both sidebar and mobile row.
- Coordinator overview shows the Outreach Workflow card with a Review Proposals action.
- Browser check on `/hub/analytics`: sidebar and mobile hub rows rendered, analytics active in both, no console errors, no horizontal overflow at the browser's current (desktop) width.

## Checks

Jinja parse, Python compile, whitespace, `npm run build` passed. Test subset: 42 passed, 5 failed. All five are the known pre-existing `test_ui_structure.py` failures. A Director 500 during the first HTTP run was traced to `hub_tracking.visible_records` including `ApprovalRecord` (no `reference`); fixed by skipping that model. The server was restarted twice with the same temp `DATABASE_URL` and `.venv` so templates and code reloaded.

## Web Interface Guidelines audit

Fetched current guidelines. Native anchors with real destinations, decorative icons `aria-hidden`, `aria-current` active states, wrapped scrollable mobile row with `role="group"`, no new colors or motion. No in-scope findings after adding the group role.

## Limits and rollback

No real mobile-device emulation or pixel screenshot; mobile width was checked only through the rendered DOM and CSS. Rollback: delete the temp file `C:\Users\arlro\AppData\Local\Temp\opencode\psu_local_hub.db` and revert the listed code edits; no real database is involved. No production migration, deploy or publish was performed.
