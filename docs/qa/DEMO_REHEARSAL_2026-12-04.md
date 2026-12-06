# Remaining demo flow rehearsal — 4 December 2026

## Follow-up browser verification — 4 December 2026

Headless Chromium through Python Playwright is available even though the earlier
interactive browser connection was unavailable. Checked the rebuilt UI against
the running SQLite demo and an isolated copy, `instance/demo-check-isolated.db`.
The correction replay changed only synthetic fixtures in that copy; no source
demo data was changed. Local script: `instance/check_demo_browser.py` (ignored).

### Returned masterlist and replacement

- Real browser login as Coordinator, endorsement, Director login and return,
  then Coordinator login to the automatically created draft revision.
- Newly accepted proposal v2 appears; stale v1 is disabled and says Replacement
  required. Saving v2, entering the correction response and re-endorsing succeeds.
- Database checks confirm the old masterlist retains v1 and the new one contains
  v2. Endorsed membership is read-only.

### Participant and attendance rosters

- Both rosters render five then two participants. Page 2 survives reload.
- Search, Attended and Confirmed registration filters work together, reset page
  selection, and display the correct single person. An unmatched search displays
  the explicit empty state. Ended attendance stays Attended and disabled.
- Found and fixed omitted roster query parameters in the React API request:
  `roster_q`, `attendance_status` and `registration_status`. API-only tests had
  passed without detecting this browser integration defect.

### Confirmed proposal and masterlist progress

- The confirmed proposal renders all four stages completed with recorded dates;
  no Upcoming label remains in its timeline. At 390px, the timeline wraps and
  the page has no horizontal overflow. This is not a full mobile/accessibility
  certification of every surrounding table or control.
- Found and fixed the Coordinator masterlist's unrecognized Confirmed status.
  It now shows mapped evidence, confirmed approval, activity preparation available
  and a disabled Endorsed — read-only action. Draft no longer says Current stage
  after confirmation; readiness no longer says Ready to endorse. Returned heading
  no longer incorrectly uses the endorsement date as the return date.
- No browser page errors in the complete replay. Ten focused route regression
  cases pass; TypeScript, production build and whitespace checks pass. Existing
  Modern Web Guidance accessibility guidance and current Web Interface Guidelines
  applied. Changes remain local and uncommitted.

## Environment and limits

Local server: http://127.0.0.1:5001. Uses `instance/two-campus-rehearsal.db`,
a copy of the original SQLite demo database. Synthetic records are labeled
REHEARSAL ONLY. Activity schedules were moved to simulate an ongoing session
and then its end; no real delivery or institutional approval is asserted.
The synthetic proposals originate in the 2028 rehearsal cycle; the lifecycle
replay uses the current 2026 quarter to exercise reporting. This is route and
state verification, not evidence of compliance with a real annual schedule.

Browser checks cover the listed screens. The local lifecycle replay used Flask
clients with existing campus identities and CSRF disabled only on that script's
app instance; the running browser server retains CSRF. Initial activity drafts
were prepared as synthetic fixture records. The complete activity-details
wizard was not manually filled in this replay.

## Fixes

- PDF previews use Mozilla PDF.js with a locally bundled worker, page controls,
  loading/error text, extracted page text and an original-file link. Proposal,
  approval evidence, activity document drawers and the full-width document
  viewer use the shared renderer. No files are sent to external rendering services.
- Shared Vite CSS dependencies are collected by `vite_entry`; shared preview
  styles load for every consuming entry.
- Earlier local changes require a Coordinator correction response before
  re-endorsement, preserve it in workflow history, show it to the Director,
  and return the Director to their authorized masterlist board after a return.

Modern Web Guidance security/forms workflows informed the work. The optional
canvas-html guide was gated; no canvas-html or other experimental API was used.
Current Web Interface Guidelines reviewed: semantic page controls, keyboard
focus, status announcements, text alternative, wrapping and download fallback.
PDF.js follows https://mozilla.github.io/pdf.js/examples/.

## Results

- Focused tests: `test_full_two_campus_journey` and
  `test_volunteer_registration_and_attendance_rules`: **2 passed**.
- Local replay: activities **91 (Lingayen)** and **92 (Urdaneta)** published
  through the real publication route, seven external registrations each.
- Bulk attendance saved seven Attended records per activity. An attempted
  change after the simulated end did not change the saved attendance.
- Missing terminal applicability produced an evidence gap. Uploaded synthetic
  terminal reports cleared it. Required report applicability and results were
  submitted through the real routes; blank results blocked endorsement.
- Campus quarterly reports **2** and **3** endorsed with frozen endorsed
  identity. Director consolidation **1 / CR-2026-0001 v1** endorsed from both
  exact source versions: two activities, 14 recorded attendees and 14 reported
  beneficiary encounters. These remain distinct measures.
- Browser: actual proposal PDF text visibly painted; full-width preview reports
  Page 1 of 1; terminal PDF drawer also reports a rendered page. External
  attendance pages show five then two entries, all Attended and locked after end.
  Director final package shows two campus sources and the expected figures.
- React production build and targeted diff whitespace checks passed. Shared
  stylesheet collection checked for documents, proposals and activities.
- Repository TypeScript check now passes. Removed the unused legacy calendar
  layout and unused analytics components, removed unused declarations, and
  declared the optional fields used by proposal and staff views. The loaded
  calendar board remains the active implementation; its loading fallback is
  an announced status message.

## Local state

## Release checks

- Affected eight-file regression run: initially 98 passed, 11 failed, 3 expected
  failures. Failures were stale confirmed-proposal fixtures, legacy-template
  tests accidentally reading React redirect shells, and obsolete form/redirect
  assertions. Test fixtures now exercise confirmed proposal publication while
  retaining the separate unlinked-publication rejection test.
- Follow-up three-file run: 41 passed and 2 stale assertions remained. Those
  final two cases were corrected and rerun: 2 passed. The additional audited
  correction-response regression passed separately. No unresolved failures from
  this affected test set remain; this was not a full repository test run.
- TypeScript `tsc --noEmit`, production React build, and `git diff --check` pass.
- Current Web Interface Guidelines reviewed for the loading fallback and forms.
  Browser rendering checks were completed before browser access became
  unavailable; the latest calendar loading cleanup was checked by TypeScript
  and build only. Modern Web Guidance informed the announced loading status.

Submission `REHEARSAL-OVPREI-SUBMISSION-001` and receipt
`REHEARSAL-OVPREI-RECEIPT-001`, both dated 4 December 2026, were recorded through
the local Director screen. Both persisted under package 1 with Director actor
ID 5. Receipt evidence is optional and none was attached; evidence review is not
claimed. These are local rehearsal references, not external transmissions.
Browser access became unavailable before the final receipt screen could be
re-read; persistence was confirmed directly in SQLite.

Both remote New-Flow branches were checked at `720188d` before publication.
Private script/database/uploads under `instance` are not publication artifacts.
