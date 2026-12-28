# Batch 81 workflow reliability

29 December 2026 · New-Flow · comparison revision `c6d44761`

## What changed

- Cover replacement now keeps the saved file until the database commit succeeds.
  Failed saves discard the staged replacement. Tests interrupt both the initial
  save and replacement, reject a mismatched extension and an oversized file,
  then verify a successful replacement.
- When finding review storage is disabled, the Director queue now uses the
  latest matching reminder. Changed evidence permits a fresh reminder even
  when the previous one is unread. Schedule reminders stay within the reporting
  period. Missed-target evidence includes the number present and the target.
- The browser test saves and reopens a cover draft, posts it and attempts to
  save another copy from a stale tab. It verifies the 409 response, a single
  linked activity, the saved image bytes and volunteer signup.
- The two-campus test checks rejection of negative findings, stale revisions
  and duplicate publication. Test records now include verified terminal files
  and confirmed masterlist membership where required. No production approval,
  permission or evidence requirement was relaxed.

## Regression results

The initial collection contained 1,706 Python cases. They ran in 49 groups
with separate temporary folders while fixes were in progress. **1,400 passed,
287 failed and 19 skipped.** Each failing case also failed in a separate copy
of the published revision. Failure messages matched exactly for 269 cases.
The comparison alone cannot establish identical causes for the other 18.
Sixteen skips required optional database environments and three covered
retired withdrawal behavior.

All 15 cases in the final focused run passed, including nine previously
failing cases, four new regression cases and both browser journeys. The
full suite was not repeated after those changes. **278 failures remain
unresolved.** The local list is in `tmp/tests/batch81/remaining.csv`.
Start with the 106 failures in `tests/test_app.py` and the dashboard tests.
Check each against the current route and role permissions before changing
expectations. Recheck timing failures without parallel load.

The 29 Node tests and TypeScript checking passed. The original reported
cover was unavailable. Browser testing used generated images in Chromium,
temporary uploads and an in-memory database.

## Recheck

From the repository root, use the existing development environment with
Playwright, Chromium, Pillow and ReportLab installed.

```powershell
python -m pytest -q tests/test_simple_hub_activities.py tests/test_attention_attendance_refinements.py tests/test_finding_reviews.py tests/test_coordinator_needs_desktop.py tests/test_prescriptive_guidance.py
python -m pytest -q tests/test_consolidated_e2e.py tests/test_consolidated_workflow.py tests/test_consolidated_workspaces.py tests/test_e2e_smoke.py
npm.cmd run build:react
python -m pytest -q tests/qa_batch_80.py
python -m pytest
```
