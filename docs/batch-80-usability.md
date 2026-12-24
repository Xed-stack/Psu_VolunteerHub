# Batch 80 · Volunteer Hub regression and usability comparison

24 December 2026 · New-Flow at `dd8d1d34` · Lingayen · 2026 annual cycle

The six tasks took **17 actions** when Volunteer Home showed the new activity.
They took **18 actions** through Find activities. The [Batch 72 baseline](batch-72-usability.md)
was 21. That saves four actions (19%) or three (14%), respectively.

## Measured journeys

| Task | Batch 72 | Batch 80 | Actions in Batch 80 |
|---|---:|---:|---|
| Coordinator dashboard to endorsement | 5 | 4 | Masterlists → select Office A → Create masterlist draft → Submit masterlist to Director |
| Director dashboard to approval | 3 | 2 | Review Lingayen masterlist → Save document and approve masterlist |
| Approval to decision history | 2 | 1 | View completed reviews |
| Approved proposal to posting | 5 | 5 | Prepare activity → select SDG → confirm proposal review → Save and review activity → Post activity for volunteers |
| Volunteer Home to registration | 4 | 3 or 4 | Review before signing up → accept agreement → Confirm my registration. The full list adds Find activities first. |
| Registration to withdrawal | 2 | 2 | Cancel my registration → Yes, cancel my registration |

The shorter routes depend on context. This was the first masterlist with one
accepted revision and the Director had only one pending masterlist. The Home
shortcut requires the activity to appear on the volunteer's Home page.
Both runs registered for the newly posted Reading workshop.

Each link, button and checkbox activation counts once. Sign-in, setup, page
loads, scrolling, typing, dropdown choices and the file picker are excluded.
The Director supplied one PDF, authority, reference and decision date.
Posting used seven text, date or number entries and three dropdowns.
The Coordinator refreshed the masterlist once after approval, outside the count.

## What the browser checked

- The submitted list retained the selected proposal and revision. The Director's
  approval matched that revision. Completed reviews showed the decision and
  masterlist reference. The timeline identified both actors.
- A Coordinator from another campus received HTTP 404 on a direct API request.
  The response did not disclose the masterlist reference.
- Saving for review did not publish the activity. Explicit posting opened
  Documents and preserved the source proposal and version.
- Registration recorded agreement acceptance. Opening cancellation kept the
  registration confirmed until the volunteer explicitly cancelled it. The
  audit log contained the agreement acceptance and withdrawal.
- A separate activity required a confidentiality agreement. Accepting the
  participation agreement alone left the form invalid. Registration took
  three actions from review, including separate NDA acceptance and explicit
  confirmation. The saved registration included NDA version N1 and a timestamp.
- A separate completed activity used the open attendance window on 11 November
  2026. From Reports, the Coordinator opened unmarked attendance, marked and
  saved attendance, uploaded and verified a terminal PDF and created a private
  Q4 draft containing that activity. No report was endorsed during this check.

## Regression results

Both Chromium journeys, 147 targeted Python regression tests and 29 Node
tests passed. TypeScript checking and the React production build passed.
The Python total includes three checks that passed on rerun after updating
outdated test expectations. The full repository suite was not run.

The incomplete queue check now follows the move to Reports and verifies that
a required terminal file stays in the queue until verified. The PDF suggestion
check includes the activity identifier and date. The annual report check
expects a missing quarterly endorsement to block submission first. Project
and quarterly reports still check the midnight attendance deadline.
These changes affected tests only.

## Reproduce the comparison

Run from the repository root in a development environment with the project
dependencies, pytest, ReportLab, Python Playwright and its Chromium browser.
The test uses temporary uploads and a loopback server with an in-memory
database. It does not need a running PSU instance or real credentials.

```powershell
npm.cmd run build:react
.venv/Scripts/python.exe -m pytest -q -s tests/qa_batch_80.py
```

The two cases start independently with signed-in browser contexts at 1366 × 768
and the first-use guides dismissed. The staff starting page is
`/workspace/overview`, matching Batch 72. The test prints the actions for
each task. It is opt-in so ordinary unit tests do not require Chromium.

These are automated path counts. They do not measure how quickly older
participants work or how easily they understand the labels. A useful next
check is to observe first-time users completing the same tasks without
prompts, recording completion, errors and requests for help.
