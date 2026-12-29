# Batch 82 · Usability and accessibility checks

29 December 2026 · New-Flow · Chromium · Isolated demo accounts

All six tasks retained their [Batch 80](batch-80-usability.md) action counts.
Starting from Volunteer Home took 17 actions in total. Going through Find
activities took 18. These counts exclude data entry, dropdown selection, file
selection, scrolling, Tab presses and setup. They do not measure how quickly a
first-time user can finish.

| Task | Batch 80 | Batch 82 | Evidence checked |
|---|---:|---:|---|
| Coordinator submits campus masterlist | 4 | 4 | Endorsed status and proposal revision |
| Director approves masterlist | 2 | 2 | Approval PDF and covered revision, other campus denied |
| Director opens completed reviews | 1 | 1 | Masterlist reference and both actors in history |
| Coordinator posts activity | 5 | 5 | Review before publication and link to approved revision |
| Volunteer signs up | 3 or 4 | 3 or 4 | Explicit consent and confirmed registration |
| Volunteer withdraws | 2 | 2 | Confirmation before cancellation and audit entry |

## What changed

Both Discard Draft buttons in Profile were 20 CSS pixels high. The profile
rule now gives each a minimum target of 44 × 44 CSS pixels. Labels, colors,
permissions and save behavior are unchanged. At widths of 320, 390, 768, 900
and 1,440 pixels, the profile check verified keyboard focus, an unobstructed
button center, control heights, and no page-wide horizontal scrolling.
Campus changes, password errors and protection for unsaved edits also passed.

## Browser coverage

Five [Batch 82 walks](../tests/qa_batch_82.py) passed. Both volunteer routes
ran with emulated touch at 390 × 844. The checks measured the clickable
labels for checkboxes and the controls themselves for other measured targets.
The other walks used desktop keyboard navigation, a 683 × 384 viewport at
double pixel density to simulate 200% zoom, and a 200% root font size.
No page-wide horizontal overflow appeared at the measured steps. Text set
in fixed pixels may remain unchanged when the root font size increases.

The keyboard check reached measured controls by Tab and checked viewport
intersection and the browser's focus-visible state. Enter and Space activated
the measured actions. Playwright supplied field values, selections and files.
Both original desktop journeys and 72 focused regression tests passed.
The full-list runs used generated PNG (desktop), JPEG (phone) and WebP
(zoom) covers. Each recovered from an invalid file, reopened a saved draft,
verified the posted cover bytes, blocked a stale duplicate and completed
volunteer signup. The two desktop journeys remain the baseline for the
separate calendar and Director record-focus checks.

## Recommended next checks with people

1. Recruit older first-time users for isolated demo sessions. Give each person
   a goal from the table without naming the button to use. Use a fresh demo
   record for each attempt. Rotate the two volunteer starting points.
2. Watch how people reach the masterlist from each staff overview. The desktop
   test used 22 forward Tab presses to reach the first measured action in each
   role. This is one scripted route. Check whether people find a shorter route
   before changing focus order or adding shortcuts.
3. Repeat on a physical phone and with the participant's preferred text size.
   Record one row per attempt. Avoid names, credentials and document contents.

| Session code | Task and starting page | Device and text size | Finished unaided | Time | Errors, confusing words or help needed |
|---|---|---|---|---|---|
| | | | | | |

The original cover image is unavailable. If the failure recurs, note the
browser, file type and size, response status and visible error. Keep images
and private data out of Git.

No participant results or physical-device observations were available for
this batch. The checks do not establish full accessibility conformance.

## Repeat locally

Use the project environment with built frontend assets and Playwright Chromium.

```powershell
python -m pytest -q -s tests/qa_batch_80.py tests/qa_batch_82.py
python scripts/qa_profile_settings.py
python -m pytest -q tests/test_profile_settings.py tests/test_registration_ui.py tests/test_responsive_tables.py
```
