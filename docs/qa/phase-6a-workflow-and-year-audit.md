# Phase 6A | Workflow and year rollover audit

15 December 2026 · Local working tree including Phase 5 · Read-only application review

## Priority decisions

1. **Protect attendance totals.** Repeating an external roster submission created a second registration for the same participant. Both appeared in the attendance total. Add a pre-import preview, detect repeated requests, compare incoming rows against one another and the activity roster, and let staff resolve ambiguous matches. Never merge people by name alone. Flag existing possible duplicates for review and preserve frozen reports.
2. **Correct rollover behavior.** Replace the fixed Analytics year and legacy notices. Use Philippine local time for default cycle selection. Use the explicitly selected cycle for planning and reporting. Decide whether each reference prefix identifies the record creation year or the planned cycle before changing its generator. Preserve issued references.
3. **Extend the current queues.** Surface outstanding corrections, evidence and report deadlines with the responsible role, due date and a link to the specific record. Suppress resolved items and repeated notifications. Keep campus-private drafts out of the Director view.

## What the system already does

| Workflow | Existing behavior | Gap or next check |
| --- | --- | --- |
| Annual call and campus intake | Publishing a call creates campus calls and notifies coordinators. The Director shortcut derives the next cycle and checks for existing calls. | Test rollover without an explicit year and old bookmarks separately. No annual auto-publication needed. |
| Department submission | The initial submission checks call, field values and file digest. A returned proposal has a correction deadline and revision history. | A changed PDF or slightly changed fields can evade an exact match. Suggest possible matches inside the authorized campus review only. Keep legitimate revisions possible. |
| Masterlist and approval | Unit coverage, active membership and duplicate revisions are checked before endorsement. | Keep these checks. Link failures to the specific unit or proposal in the existing queue. |
| Activity posting | The system checks confirmed proposal, campus and revision. Posting defaults can reuse the proposal. | The link is unique by event. Similar sessions under one proposal may be legitimate. Warn on same campus, proposal, time and venue before another posting. |
| Registration and attendance | PSU registrations are unique by user and event. The combined roster checks stale marks and the attendance window. Dashboard and inbox reminders start 90 minutes before the activity. | Repeated external uploads create new identities. Reminders are calculated when pages load. No background delivery was verified. |
| Evidence and reporting | Eligibility checks attendance and evidence. Endorsement rechecks campus, period, completion and midnight lock. Private recovery, document reuse and revision comparison exist. | A duplicate registration can satisfy completeness while inflating the count. Add an unresolved-duplicate check before endorsement. Keep unconfigured deadlines explicit. |
| Director consolidation | The dashboard has campus coverage and waiting reports. Consolidation checks source versions and overlaps. Saved packages export PDF, XLSX and CSV together. | Keep final OVPREI preparation external. Supporting files are separate from these exports. Consider an authorized evidence index before adding any bulk file download. |
| Tracking | Record histories exist by reference. Coordinator and Director queues already exist, alongside separate follow-up findings. | Connect related references into one read-only history with role-aware links. Carry unresolved earlier-period tasks forward with their original cycle labels. |

## Year inventory

| Location | Finding | Treatment |
| --- | --- | --- |
| app/routes/api_v1_proposals.py 590–598 and ui/proposals/main.tsx 473 | Selected year plus one, after publication, if the next call does not exist. | Keep. The year changes on page load or cycle selection. |
| ui/analytics/main.tsx 435 | Director overview choices contain 2027, the selected year and the previous year. In 2028 these collapse to 2028 and 2027. | Derive options from available reporting years and the current and selected cycles. The Coordinator uses a separate relative-year control in CoordinatorAnalytics.tsx 95. |
| app/routes/workspace.py 1120–1125 and templates/workspace/overview.html 13 | The older overview queries and announces 2027 regardless of year. | Derive the intended upcoming call from the relevant cycle and label it explicitly. |
| app/routes/workspaces.py 119–126 and templates/workspaces/home.html 17, 27, 97, 105 | Fixed 2027 status query, 2025–2028 choices and 2026 task labels. | The generic home template is a legacy branch. Director and Coordinator have separate home templates. Remove the redundant query from their routes. |
| templates/layouts/role_base.html 84 | Shared footer uses 2026. | Use the existing footer_year context variable. |
| templates/workspace/agreement_form.html 19 | Example identifiers contain 2026. | Use the current year for examples. Preserve actual agreement identifiers. |
| templates/hub/reports/index.html 14, 23, 43, 54 | Four fallback years use 2026. | Low priority. The current index redirects to the reports workspace. |
| app/routes/simple_hub.py 284, 353, 358 and app/services/hub_tracking.py 290 | Some defaults use UTC. UTC is still in the previous year from midnight through 07:59 Philippine time on January 1. | Use local calendar years for defaults. Keep UTC timestamps for storage. Quarterly references already receive the report year explicitly. |
| templates/Homepage.html, templates/historical_activities.html, templates/director/Director_impact_anlaytics_dash.html and app/routes/director.py | Historical source captions and filters use 2020–2025. | Preserve the source range. Revisit filters if another historical dataset is imported. |
| scripts/setup_windows.ps1, app/commands.py, app/seed_2026.py and demonstration datasets | Local setup references a 2026 database and example data. | Keep separate from live reporting. Label sample years clearly. Do not rename or reseed existing databases. |
| Goal, history, call and reporting forms | Different year bounds include 1900–2100, 2000–2100 and 2000–9998. | Validation limits are distinct from annual defaults. Align controls with their own backend limits. The calendar uses 2020 as a month-name formatting anchor. |

## Verification and scope

- Scanned 597 tracked source, template, configuration, script and data files by extension. Reviewed application matches separately from tests, fixtures, generated assets, third-party code and historical data. Binary documents, deployed data and external scheduling services were outside this audit.
- Used an isolated Flask testing database. Simulated January 1 in 2026, 2027, 2028 and 2029. With a released call, the API returned preparation links for 2027, 2028, 2029 and 2030. Selecting 2028 after creating the 2029 call hid the shortcut.
- Requested the 2029 overview without a 2027 memo. The old overview displayed a 2027 notice. The current Director home and annual workspace did not. All three rendered the fixed footer.
- Submitted the same external name and email twice to one test event. The roster grew from two to three to four. Marking only the two repeated rows present yielded a report snapshot count of two. No production or local user records were changed.
- Other findings are source review observations. No year rollover, notification service or production database changes were made.

## Implementation references

- Intake and approval — app/routes/hub_public.py 48–59 and 163–170, app/routes/simple_hub.py 332–346 and 886–900, app/services/hub_tracking.py 70–106 and 255–269.
- Posting and registration — app/services/hub_activity.py 48–84, app/routes/workspace.py 1009–1044, app/models/event.py and app/routes/events.py 287–329.
- Deadlines and oversight — app/services/coordinator_home.py, app/services/director_home.py, app/services/workspace_reports.py, app/routes/api_v1_reports.py 362–369 and app/services/hub_reports.py 43–55, 184–208, 313–331, 366–390 and 752 onward.
