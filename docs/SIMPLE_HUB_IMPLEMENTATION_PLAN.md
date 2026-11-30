# Simple PSU Outreach and Volunteer Hub: implementation plan

Source of truth: `C:\Users\arlro\Desktop\Simple PSU Outreach and Volunteer Hub.txt`.
Status: all four steps implemented locally. No real database migration, seeding, deployment or publish.
Date: 26 November 2026. Branch: `codex/ui-workflow-overhaul`.

## Confirmed decisions

- Three working roles: Coordinator, Director, Volunteer. Administrator keeps current abilities; no new admin duty.
- Departments submit through a public link with no account.
- Committee, council, President and BOR approvals happen outside the app. The app records references, dates and supporting documents. `Confirm Institutional Approval` is gated on every included proposal having recorded authorization. No in-app committee workflow.
- Uploaded institutional forms are used, not a rebuilt online questionnaire. Forms are captured as versioned templates, not published as final official format.
- Returned submissions and masterlists keep earlier versions and history.
- Calendar quarters and several activities per approved proposal are retained.
- Additive migrations only. Existing activities and historical approvals are untouched.
- antislop applies during implementation.

## Proposed views, not confirmed rules

- Three-category Conducted and Participated matrix stays a proposal until institutional definitions are confirmed.
- Expected results and actual results stay separate; no impact, satisfaction or service hours inferred from attendance.
- Electronic signatures, approving-office accounts, full online questionnaires and advanced impact scoring are deferred.

## Rules still needing confirmation

1. What counts as complete coverage evidence for an external approval: reference alone, reference plus date, supporting document, or all three.
2. Whether Director may return an endorsed quarterly report, and who may revise it.
3. Exact definitions of conducted and participated, and the primary category rule.
4. Whether a department resubmission after return is required to upload a new document or may keep the earlier one.
5. Retention period for public receipt links and document links.

## Step 1: Proposal intake, masterlists, approval confirmation, tracking (implemented)

Models in `app/models/simple_hub.py`: `CallMemorandum`, `ProposalCall`, `DepartmentProposal`,
`ProposalMasterlist`, `ProposalMasterlistItem`, `ApprovalRecord`, `WorkflowAction`. Versions are
new rows linked by `replaces_id`; membership freezes proposal versions on endorsement.

Service `app/services/hub_tracking.py`: stage rules, automatic action recording, derived
tracking state (reference, stage, responsible role or campus, waiting since, next action), and
approval coverage check. No manual tracking record exists.

Service `app/services/hub_documents.py`: signed document references; one authorization check
for viewer, inline file and download. PDF/images inline, unsupported formats download only.
No path appears in a URL.

Routes in `app/routes/simple_hub.py` and `app/routes/hub_public.py`, plus `app/__init__.py`
blueprint registration. Director call upload and release; Coordinator campus period, deadline
and public link; public submission and resubmission with receipt status link; Coordinator review
with accept or return; masterlist selection and endorsement; Director approval record entry and
gated confirmation; action timeline and tracking list.

UI in `templates/hub/` and `templates/public/` reuses the PSU role and public shells, existing
buttons, panels and tables. No new palette, motion, decoration or third-party viewer.

Migration: `app/simple_hub_migration.py`, `migrations/20261126_simple_hub.sql`, CLI
`migrate-simple-hub --database <name> [--dry-run]`. Explicit only; no startup hook, no seeding.
Development auto-create includes the new additive tables; production and existing databases use the explicit migration. No startup hook writes to a real database.

## Step 2: Approved-proposal integration with activities (implemented)

`app/models/simple_hub.py` adds `HubActivityLink` with a unique event id and a non-unique proposal
id, so several activities can come from one confirmed proposal revision. The link also holds
external-agency references and the five-working-day report requirement.

`app/services/hub_activity.py` rechecks proposal confirmation, campus and frozen version before a
posting draft is saved and again under a row lock at publication. `app/routes/simple_hub.py` adds
the proposal picker, prefilled posting-form start, draft list, review page, external-agency
reference form and publish route. `publish_draft` accepts a `draft` flag; proposal-driven postings
are saved with `lifecycle_status='draft'`, so existing volunteer queries that require `approved`
hide them without new visibility code. Publication sets `approved`, records a tracking action and
notifies volunteers. `events.opportunity_detail` now also requires `approved`, closing the direct
URL gap. No existing activity, registration or attendance rule was replaced.

## Step 3: Evidence, quarterly and annual reports, exports (implemented)

`app/services/hub_reports.py` holds the five-form requirement logic, five-working-day weekday
calculation, eligibility and quarter rules, expected versus actual separation, frozen snapshots
and PDF/XLSX exporters built with the project's existing reportlab and openpyxl dependencies.

`app/models/simple_hub.py` adds `EvidenceTemplate`, `HubReport`, `HubReportItem` and `ReportExport`.
`app/routes/hub_reports.py` adds Director template upload, Coordinator quarterly and project
drafts, form and result entry, item classification, atomic endorsement, Director return, corrected
versions, OVPREI recording and Director-only exports. `hub_documents` reuses signed protected
access for form and template files. Tracking stages cover draft through OVPREI submission.

Quarter assignment and one primary category per activity follow working defaults, not confirmed
rules. The three-category Conducted/Participated matrix remains a proposed view only; exports show
recorded category totals without asserting the definitions. Annual reporting reuses the same
report records; no separate annual encoding was added.

## Step 4: Analytics and usability verification (implemented)

`app/services/hub_analytics.py` derives live metrics from proposals, `build_events_report`,
registrations, attendance and draft reports, and endorsed metrics only from frozen report
versions. `app/routes/simple_hub.py` adds `hub.analytics`; `templates/hub/analytics.html` shows
Live Results and Endorsed Accomplishments in separate panels with a source link on every total.
Filters are shared campus, year, quarter and category. Attendance is labelled verified presence
only, never impact, satisfaction or service hours. No separate analytics store was added.

`docs/qa/SIMPLE_HUB_STEP4.md` records the two-campus verification matrix and limitations.

## Verification

Focused tests for deadline and file validation, return versions, endorsement, coverage gating,
tracking derivation and role/campus authorization. Jinja parse, Python compile, whitespace and
build checks. No real database migration, seeding, deployment or publish.
