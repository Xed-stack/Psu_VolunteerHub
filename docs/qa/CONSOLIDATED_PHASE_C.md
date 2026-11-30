# QA: Consolidated Design Phase C, 28 November 2026

## Scope

Phase C only. Public layout states, workspace interaction states, responsive verification and accessibility checks. No backend business rule, service, model or migration file was changed. Phase D release work remains unstarted.

## Files changed

- `templates/public/form.html`: saving and upload progress status, validation-failure summary, `autocomplete` and `spellcheck` attributes, and `data-no-draft` so the global draft widget does not offer "Discard Draft" to anonymous proponents.
- `templates/public/receipt.html`: explicit Saved status and next-step guidance.
- `templates/public/status.html`: current review stage and next action.
- `templates/public/closed.html`: error state with an explicit next action and planning year from the fixed link context.
- `templates/layouts/workspace_fragment.html`: Saving status with `aria-live="polite"`, scroll restoration on Back, and query-param state behavior.
- `templates/workspaces/annual.html`, `activities.html`, `reports.html`: tab links preserve year, call and campus filters.
- `app/routes/hub_public.py`: UI-only `attempted` flag so validation failures render the save-failure message. No validation rule changed.
- `app/routes/workspaces.py`: UI-only `_state_params()` to carry filters into tabs and Back links.
- `ui/app.css` and generated `static/styles/app.css`: state panel styling, anchor scroll clearance, and `touch-action: manipulation` for workspace and public controls.
- `tests/test_consolidated_phase_c.py`: new focused suite.
- `docs/CONSOLIDATED_DESIGN_IMPLEMENTATION_PLAN.md`: Phase C status.

## States added or fixed

- Public submission: "Preparing submission…" before submit, then "Uploading proposal…" when a file is selected or "Saving submission…" otherwise. Native submit spinner is retained from `static/scripts/form-submit-state.js`.
- Public validation failure: "Submission not saved. Review the highlighted fields below and try again." with `role="alert"`.
- Public receipt: "Saved." plus the next review step.
- Public status: current stage and next action from the derived tracking state.
- Public unavailable link: explicit closed reason, next action, call reference and planning year.
- Workspace fragments: Saving status, preserved scroll position, and filter-preserving tab links.
- Director activity variant: authorized read-only details, no Publish Activity action.

## Defect found and fixed

The global `static/scripts/drafts.js` attached a "Discard Draft" button and draft-saving status to the anonymous public proposal form. `data-no-draft` was added to that form. In-app browser recheck showed zero Discard Draft buttons after restart.

Template caching in the running dev server required a restart before edited templates rendered. The server was stopped and restarted with the same approved throwaway database and the project `.venv`.

## Local setup performed

- Applied guarded `flask migrate-consolidated-design --database C:/Users/arlro/AppData/Local/Temp/opencode/psu_local_hub.db --dry-run`, then the same command without `--dry-run`. Both operated only on the approved throwaway path. 29 additive schema changes reported and applied.
- The applied migration did not create `hub_call_memoranda.year`, which the current model requires. No migration file was edited. The approved throwaway file was deleted and recreated, then dev auto-create built the current schema. Demo logins with password `password` were created, and `flask seed-simple-hub-demo --database C:/Users/arlro/AppData/Local/Temp/opencode/psu_local_hub.db` seeded the two-campus journey. Result: `seeded: memo=MEM-DEMO-CALL, calls=2, proposals=5, masterlists=3, reports=2`.
- No other database was touched.

## Browser verification actually performed

In-app browser, port 5000, project `.venv`, coordinator session:

- `/auth/login`: opened, snapshot read, signed in as `coordinator@psu.edu`. No console errors.
- `/workspaces/home`: loaded, single `h1` "Home", no horizontal overflow at the in-app viewport, 985 px client width.
- `/public/proposals/demo-token-1`: opened. Campus Lingayen and "Planning year: Not set" visible from the link. Zero Discard Draft buttons after fix.
- Empty submit forced through native validation: server returned the field error list and "Submission not saved." No console errors.
- Keyboard: Tab focused the skip link and then the error links. Computed focus outline was `solid`, `3px`.
- Workspace selected states opened for proposal 1, activity 1, report 1 and analytics comparisons. Each had one contextual panel, zero nested dialogs, one `h1`, no overflow, and active tab state.

In-app screenshots were attempted but the desktop window was not visible, so `browser.screenshot` refused. Playwright was used instead for real viewport screenshots.

Playwright evidence: 25 PNG captures and `results.json` in `C:\Users\arlro\AppData\Local\Temp\opencode\phase_c_shots\`. Viewports 1440x900, 1024x768, 768x1024 and 390x844. Roles: coordinator and director. Pages: home, annual selected proposal, activities selected draft, report detail, analytics comparisons, public form, and director read-only activity.

Representative paths:

- `C:\Users\arlro\AppData\Local\Temp\opencode\phase_c_shots\coordinator_home_390.png`
- `C:\Users\arlro\AppData\Local\Temp\opencode\phase_c_shots\coordinator_public_form_390.png`
- `C:\Users\arlro\AppData\Local\Temp\opencode\phase_c_shots\coordinator_annual_390.png`
- `C:\Users\arlro\AppData\Local\Temp\opencode\phase_c_shots\director_activities_readonly_1440.png`
- `C:\Users\arlro\AppData\Local\Temp\opencode\phase_c_shots\results.json`

Measured results: no horizontal overflow at any tested width; one `h1` per page; workspace tab links 47 to 48 px high; primary buttons 44 px; mobile nav grid appears only at 390 px; zero nested dialogs; zero console errors. Director activity view reported `role: Extension Director`, `readonly: true`, `publish: false`.

## Tests and checks

`pytest tests/test_consolidated_schema.py tests/test_consolidated_workflow.py tests/test_consolidated_reports.py tests/test_consolidated_analytics.py tests/test_consolidated_workspaces.py tests/test_consolidated_phase_c.py tests/test_simple_hub.py tests/test_simple_hub_activities.py tests/test_simple_hub_reports.py tests/test_hub_analytics.py tests/test_sidebar_navigation.py -q -p no:cacheprovider`

Result: **81 passed, 0 failed**. The new Phase C module alone: 7 passed, 0 failed. No new failures. The 34 known pre-existing failures were not part of this subset and remain untouched.

Python compile passed. Jinja parse passed for 178 templates. `npm run build` passed and regenerated `static/styles/app.css`. Whitespace and em dash scan on changed files was clean. Contrast checker passed: `#111C2C` on `#F9F9FF` 16.33:1, `#00408B` on `#FFFFFF` 9.97:1, `#424752` on `#F9F9FF` 8.88:1.

## Web Design Guidelines and antislop gates

Guidelines fetched fresh. Findings fixed:

- `templates/public/form.html`: added `autocomplete`, `spellcheck="false"`, ellipsis-ended loading text, and an error message with a next step.
- `templates/layouts/workspace_fragment.html`: status uses `aria-live="polite"` and ellipsis-ended loading text.
- `ui/app.css`: added `touch-action: manipulation` to workspace and public controls.

Remaining limitation: the shared error macro lists validation messages above the form rather than beside each field. The messages are actionable and announced, but they are not inline field-level errors. No new colors, decoration, motion, or dialogs were added. Dials stayed ENERGY 1, RHYTHM 2, MOTION 1.

## Outstanding institutional values

Planning year is "Not set" because no Extension Agenda document and identifier were supplied. Reporting deadline is "Reporting deadline not configured". University calendar is unconfigured. Unit directory, evidence checklist content, retention and private-link expiry also remain unconfigured. No value was invented.

## Rollback

Revert the files listed above, rerun `npm run build`, and restart the dev server. No real database, commit, push, deploy, or production migration was involved. The approved throwaway file can be deleted and recreated again.
