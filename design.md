# PSU Volunteer Hub design specification

Updated: 27 November 2026

Status: agreed compact Director/Coordinator remake and Stitch design brief.
This supersedes the earlier separate-screen inventory. It does not certify
that every behavior is implemented or deployed.

## Purpose

Design a simple PSU outreach and volunteer workspace that follows the agreed
proposal-to-accomplishment flow. Staff enter information once, review documents
in the browser, see who must act next, and obtain analytics from recorded work.

This file can be supplied directly to Stitch. Design four staff workspaces:
**Home, Proposals, Activities, and Reports & Analytics.** Treat review, editing,
preview, tracking, confirmation and export as states within those workspaces,
not separate pages. Retain existing Volunteer and Administrator interfaces,
functions and permissions; they are not redesign targets.

> Keep users with the record they are working on. If a related task can be
> completed in the current workspace, do not navigate to another page. Preserve
> selected records, filters, scroll position and entered information. Compact
> means fewer steps and less repetition, not smaller text or crowded controls.

Generate the four workspace templates first, then role, interaction-state and
responsive variants. Add one public departmental submission/status layout.
Do not recreate the previous 67-item inventory as 67 navigable screens.

## Design read

- Redesign audience: campus coordinators and university Director staff, with a
  compact departmental submission layout for proponents without accounts.
  Existing Volunteer and Administrator interfaces remain in place.
- Primary job: move a document or activity to its next valid stage with enough
  evidence to understand the decision.
- Identity: Pangasinan State University; institutional, practical, accountable,
  and welcoming rather than promotional.
- Hierarchy: next action first, record identity and scope second, evidence and
  results third. On review pages the document itself is the focal point.
- Typography: retain the existing Inter/system sans-serif family. Consistent
  headings, readable body text, and tabular numerals support document review.
- Composition: left-aligned content, restrained surfaces, structural whitespace,
  purposeful tables, and reusable review layouts.
- Dials: ENERGY 2 / RHYTHM 2 / MOTION 1. Brand color supplies identity; layout
  changes with the task; motion is limited to interaction feedback.
- Design filter: antislop during work, as selected in this conversation.
- Implementation approach: Ponytail full; reuse existing PSU patterns and native
  platform controls before adding components or dependencies.

The sidebar and compact metrics have a purpose here: the sidebar connects
recurring institutional tasks, while metrics summarize actual workload. They
must not displace the document or pending action that the user came to handle.

## Workflow and authority

Director releases memorandum -> Coordinator opens campus call -> Department
submits proposal -> Coordinator reviews and consolidates -> Coordinator endorses
masterlist -> Director confirms completed institutional approval -> Coordinator
creates and publishes activities -> Volunteers register and participate ->
Coordinator records attendance, results, and evidence -> Coordinator endorses
reports -> Director consolidates, exports, and records onward submission.

At multi-campus level, start with the university call and branch into linked
campus calls. Each campus owns its submissions, masterlists, activities and
reports. Campus deadlines may differ. University consolidation combines current
endorsed campus versions and identifies missing submissions.

### Approval confirmation

Institutional committee, council, Presidential, and BOR decisions occur outside
the application. The Director verifies and records those decisions. The button
label is **Confirm Institutional Approval**; it does not replace the decisions.

Require approving authority, approval reference/identifier, date, supporting
authorization documents and the exact proposal revisions covered. For an
unnumbered authorization, use its document title; never invent an official
reference. One document may cover several proposals, and one batch may have
several supporting documents. Every included proposal must be covered before
the whole masterlist can be confirmed.

This is a system verification rule derived from the manual's approval and
documentation requirements, not a claim that the manual prescribes those exact
software fields. Basis: REI Manual sections 3.1.4-3.1.6, 3.6 and 3.16, printed
pages 79-82, 92 and 103-104.

Approval never publishes an activity. A confirmed proposal may produce several
activities, each published separately by its Coordinator.

External-agency volunteer engagements have their applicable endorsement and
Presidential approval evidence recorded separately. The five-working-day
post-activity reporting requirement applies to that route. Holiday handling
needs an approved institutional calendar before a deadline can be presented as
an authoritative working-day calculation.

### Roles and visibility

| Role | Access and primary actions |
| --- | --- |
| Coordinator | Own campus calls, submissions, masterlists, activity drafts, registration, attendance, evidence, and reports. |
| Director | Released calls, endorsed masterlists, approval confirmation, authorized activity records, endorsed campus reports, university consolidation, exports, and onward submission records. |
| Department | Public call and its own private receipt/status/revision link; no account. |
| Volunteer | Published activities, own registrations, participation history, and profile. |
| Administrator | Retain existing administrative functions; no new institutional approval authority. |

Director cannot access unendorsed submissions through search, tracking,
previews, downloads, or exports. A public receipt link reveals only the relevant
submission. Public opportunity screens never expose internal approval evidence.
Production screens do not contain an unrestricted role switcher.

Confirm the institutional office represented by the Director role during
implementation. Do not silently merge the Extension Services Director and
Volunteerism Focal Person into one institutional position.

## Visual system

Use the established tokens in `static/styles/base.css`; reconcile implementation
with that source rather than introducing a competing global palette.

| Token | Value | Purpose |
| --- | --- | --- |
| Primary | `#00408B` | Primary actions, links, and institutional emphasis. |
| Deep navy | `#001A41` | Staff navigation and strong brand surfaces. |
| Gold | `#F6BF22` | Restrained accent; use dark text on gold. |
| Page | `#F9F9FF` | Application background. |
| Surface | `#FFFFFF` | Documents, forms, and content areas. |
| Main text | `#111C2C` | Headings and body text. |
| Secondary text | `#424752` | Supporting information and scope labels. |
| Border | `#C2C6D4` | Structural separation; not the only control affordance. |
| Error | `#BA1A1A` | Errors with explicit text. |

- Retain Inter with system sans-serif fallback; do not add a new font service.
- Body: 16px equivalent with approximately 1.5 line height.
- Supporting text: 14px equivalent; do not hide essential meaning in tiny text.
- Page headings: approximately 28-32px desktop and 24-28px mobile.
- Section headings: approximately 20-24px.
- Spacing scale: 4, 8, 12, 16, 24, and 32px equivalents.
- Desktop page padding: 24-32px; mobile: 16px.
- Controls: at least 44px high; use the existing 8px control radius.
- Surfaces: 8-12px radius where appropriate. Use tables and plain sections when
  a separate card adds no hierarchy.
- Gold and semantic colors are not automatically safe for every text pairing.
  Verify contrast for actual combinations, selected states, and chart labels.
- Avoid decorative gradients, glass, exaggerated shadows, ornamental badges,
  fabricated statistics, and looping animation.
- Use the existing PSU logo asset. Do not invent or replace official branding.

## Navigation and application shell

Staff primary navigation:

1. Home
2. Proposals
3. Activities
4. Reports & Analytics

Within Proposals, organize Calls, Submissions, and Masterlists according to role.
Director receives endorsed masterlists rather than an unendorsed intake queue.

Within Activities, combine Drafts and published schedule views, with a
List/Calendar toggle. Coordinator may create and publish; Director receives a
read-only variant of authorized records. Keep the established Director schedule
tabs Upcoming, Ongoing, Past Activities and All Activities.

Reports & Analytics has Reports and Analytics tabs. Within Reports, use
Project/Activity, Quarterly and Annual type filters. Within Analytics, use
Overview, Comparisons and Needs Attention views. Templates open in a contextual
panel. Merge old and new report journeys rather than duplicating destinations.

Place Partners, AOP Goals, existing Management and Help under an authorized More
menu. Keep partner/MOA selection available directly during activity editing.
Notifications, Saved Drafts and account controls open panels. Existing supporting
management pages may remain separate; they are not newly redesigned workspaces.

Volunteer navigation and existing account/registration pages remain unchanged.
Public departmental submission, receipt/status and revision use one compact
layout with a public header, not a staff sidebar.

## Shared page patterns

### Home

Order: pending actions -> compact workload/results measures -> two purposeful
charts -> document movement and reporting readiness.

Coordinator priorities: review submissions, correct returned batches, create
activities from confirmed proposals, complete evidence, and endorse reports.

Director priorities: review masterlists, verify approval coverage, review endorsed
campus reports, consolidate, export, and record onward submission.

Use four compact measures only when each is meaningful. Label scope and period.
Pending tasks remain visible outside the selected analytics period, with their
different scope stated explicitly. Do not silently filter away unfinished work.

Open routine document reviews in a contextual panel within Home. Substantial
work such as attendance opens Activities directly on the selected record and
tab. A change of task may change workspace; a routine action must not add a page.

### Record header and tracking

Every proposal, masterlist, and report shows reference, title, campus, version,
stage, responsible role/campus, waiting since, and next action.

Provide linked records, version history, and an actor/time/action timeline.
Tracking follows actual actions; there is no separate manual tracking-status
form. Opened does not mean reviewed or approved. Overdue requires an explicit
deadline. Expected future stages must not look completed.

### Document review

Desktop: a large PDF/image preview beside submission information, required
evidence, correction notes, and the relevant decision. Keep a clear return link,
version indicator, optional download, and full-width viewing action.

Mobile: stack the details and controls; provide a full-width document view rather
than squeezing a PDF beside a form. Unsupported formats have an explicit download
fallback. Document access is protected equally for preview and download.

### Forms and decisions

Use visible field labels, short instructions, inline errors, preserved input,
and save feedback. Show readiness requirements with links to resolve them.

Complete substantial work in the selected workspace's main detail area. Use
short dialogs for return reasons, endorsement, approval confirmation,
publication and cancellation. A disabled primary action must have an adjacent
explanation. Preserve existing schedule and attendance locks.

Allow at most one substantial contextual panel at a time. Do not nest dialogs
or panels. Use tabs or replace the detail area's contents when more space is
needed. A full-width document view is a temporary mode with a clear return to
the unchanged record, not a new workflow destination.

Use Previous/Next for consecutive proposal reviews. Support bulk membership
selection for masterlists, not blanket review or approval shortcuts. Prefill
shared information, show Saving/Saved/Failed for drafts, and preserve entered
values after validation failures. Endorsement, approval confirmation,
publication and onward submission always remain explicit actions.

Store selected workspace/record/tab and filter state in meaningful deep links.
Browser Back restores prior selection and context rather than returning users
to an unrelated list. Protect unsaved work before changing records. Readiness
links reveal the relevant field or section in place.

Endorsed versions are read-only. Corrections create a new version and retain the
previously endorsed record. Submission to OVPREI and receipt are different events.

## Compact workspace specification for Stitch

These are four navigable staff workspaces with role variants. Frames below are
interaction states, tabs or panels, not new pages.

### W1 - Home

| Role | Main content and next actions |
| --- | --- |
| Coordinator | Review submissions, correct returned masterlists, create activities from confirmed proposals, finish evidence and endorse campus reports. |
| Director | Review endorsed masterlists, confirm institutional approvals, review campus reports, inspect university coverage and complete onward reporting. |

Frames: Coordinator Home, Director Home, routine task open in a review panel,
empty pending queue, and results with incomplete reporting coverage. Show
document movement and waiting times without a separate tracking page.

### W2 - Proposals

Tabs: **Calls, Submissions, Masterlists**, filtered by role and authorization.
Director has no unendorsed Submissions queue.

| Context | Same-screen work |
| --- | --- |
| Calls | List memoranda/campus calls; create/edit in the detail area; upload/preview memo, select recipient campuses, open campus period, set deadline, copy public link and close an authorized call. |
| Submissions | Select a proposal; preview its PDF beside details; accept directly or return/reject with a short reason form; Previous/Next advances through the queue. |
| Masterlist preparation | Accepted revisions populate a draft selection list; select membership, review readiness, save and endorse in place. |
| Director review | Select an endorsed batch and switch between its proposal documents without leaving the batch. |
| Approval evidence | Enter authority, identifier/date, upload multiple documents and map them to proposal revisions; show covered/missing counts. |
| Decision and correction | Confirm full institutional approval explicitly, or return with notes; revised membership and version history stay in the same detail area. |

Frames: Calls list/setup, submissions with PDF review, masterlist selection,
endorsement preview, Director coverage review, confirmation dialog, and
returned/confirmed states. Tracking and version history are expandable sections.

Create Activity moves to W3 because it starts a different task. Carry the exact
confirmed proposal revision forward without another selection step.

### W3 - Activities

Keep one activity list with schedule/stage filters and a List/Calendar toggle.
The selected activity has **Details, Participants, Documents, Results** tabs.

| Tab or mode | Same-screen work |
| --- | --- |
| Details | Select a confirmed proposal when starting from the activity list; prefill posting; edit schedule, location, description, capacity/targets, audience, skills, SDGs and partners in collapsible sections. |
| Publication preview | Replace the Details editing area with the public preview; Back to Edit restores values; Publish uses an explicit confirmation. No multi-page posting wizard. |
| Participants | Search registrations, distinguish account/external participants, open individual/CSV entry in one panel, and record attendance inline during the permitted window. |
| Documents | Upload, preview and inspect revisions; record required/not-applicable decisions and reasons. |
| Results | Expected/actual beneficiaries and volunteers, services, supported outcomes, challenges and recommendations; preserve source distinctions. |
| External-agency section | Conditionally show applicable Presidential approval, endorsements, participant clearances and reporting deadline within Details. |

Frames: list/calendar, draft creation, publication preview, activity detail,
roster/attendance, external entry panel, evidence preview/upload and results
editing. Include schedule-edit/cancel confirmations and locked attendance states.
Director uses the authorized read-only variant with no publishing or editing.

Partner/MOA selection happens in one contextual panel and returns the choice to
Details. Never stack a partner editor over another substantial panel. Registration
in advance does not create attendance.

### W4 - Reports & Analytics

Top tabs: **Reports, Analytics**. Templates open in a panel. Reports uses
Project/Activity, Quarterly and Annual filters; Analytics uses Overview,
Comparisons and Needs Attention views.

Within a selected report, use **Summary, Activities and Evidence, History** tabs.

| Context | Same-screen work |
| --- | --- |
| Generation | Compact period selector; fixed Coordinator campus; generate and select the draft without an intermediate page. |
| Draft review | Included/excluded activities with reasons; expand rows for evidence, preview documents, fix gaps and record concise results. Project reports may cover several linked activities. |
| Preview and endorsement | Preview in Summary, show readiness and version-freezing explanation, then endorse explicitly. |
| Director report review | Read frozen totals and evidence, preview documents, return with reasons, export PDF/XLSX and inspect previous versions. |
| Correction | Select/create the corrected version in the same workspace; keep earlier endorsed versions read-only. |
| Consolidation | Select current endorsed campus versions, show missing submissions and review quarterly/annual totals in Summary. |
| Onward submission | Expand a form for OVPREI reference/date and submission evidence; separately record receipt. |
| Templates | Five supplied form types, applicability guidance, working-copy label and versions in one panel; no five long online questionnaires. |
| Analytics | Shared year/quarter/category/campus filters; charts expand matching source tables; records open a read-only preview rather than navigating away. |

Frames: report list, generated draft with gaps, endorsement preview, Director
frozen report, corrected version, consolidation, submission/receipt section,
analytics Overview/Comparisons/Needs Attention, and expanded source records.

Director analytics separates authorized operational information from official
endorsed accomplishments. Show proposal processing/waiting times, approved
proposals and linked activities, delivery, verified attendance, reported
beneficiary reach/coverage, target achievement and evidence completeness.
Recommendations cite the records supporting them. Use exact-value tables and
meaningful empty states alongside charts.

Offer Open Activity/Report when a user deliberately changes from analysis to
substantial work; understanding a metric must not require leaving Analytics.
Primary filters are year, quarter, campus where authorized, and existing category.
Put secondary filters under More Filters and preserve scope during drill-down.

Provide a print report layout with identity, period, version, endorsement,
summary, activity appendix and evidence index. XLSX uses Summary, Activities and
Evidence Index sheets. Export the selected frozen report/consolidation version,
not newly calculated live values. Do not include named rosters or evidence
binaries by default. Export preparation is not a separate page.

### Supporting templates and retained interfaces

Use one compact departmental layout for the public call/submission, receipt,
private status, correction and unavailable-link states. The private link restores
only its authorized submission. Departmental submission remains account-free.

Retain existing Volunteer, Administrator, sign-in/recovery, registration, policy,
profile, external registration-management and supporting management screens.
Preserve their functions and permission boundaries; do not redesign them as new
workspace families. Preserve existing AOP/recognition calculations.

Shared panels cover document previews, version/timeline history, notifications,
saved drafts, template library, partner/MOA selection and external participant
entry. Shared short dialogs cover return/rejection reasons, endorsement,
approval confirmation, publication and cancellation. Each opens from its source
record and returns focus/context there.

### Existing screens as design references

| Target | Existing templates to use as the baseline |
| --- | --- |
| Home | `templates/workspace/overview.html` and its Director/Coordinator components. |
| Proposals | `templates/hub/calls.html`, `proposal_review.html`, `masterlists.html`, `masterlist_detail.html`. |
| Activities | `templates/workspace/activities.html`, `activity.html`, `attendance.html`, plus `templates/hub/activity_review.html`. |
| Reports & Analytics | `templates/hub/reports/index.html`, `detail.html`, `templates/hub/analytics.html`, and `templates/workspace/results.html`. |
| Shared viewer/tracking | `templates/hub/document_viewer.html` and `components.html`. |

Capture role-appropriate rendered screenshots as Stitch references. Local
template paths and authenticated URLs are implementation references, not images
that Stitch can automatically see. Preserve the PSU identity and useful content;
do not copy duplicate navigation or separate-page transitions from these bases.

### Stitch generation instructions

1. Generate the shared shell and W1-W4 desktop workspace templates.
2. Add Director/Coordinator variants; keep the same reusable components.
3. Add the working frames listed above inside their parent workspaces.
4. Add the compact public departmental template and shared panels/dialogs.
5. Add mobile/tablet and empty/error/locked/read-only variants.
6. Connect complete tasks; do not turn every frame into a navigable page.

Each workspace needs a default state, selected-record state, inline review/edit
state, applicable document preview, explicit primary action/confirmation, and
completion feedback. A static dashboard-only design does not satisfy this brief.

## Forms and analytics boundaries

Support the five supplied forms as uploaded, versioned documents:

1. Outreach and Volunteerism Proposal.
2. Outreach and Volunteer Evaluation.
3. Impact Analysis.
4. Extension Terminal Report.
5. Client Satisfaction Survey.

Do not rebuild every paper section as an online form. Reuse project/activity
information and collect concise structured figures needed for reporting.

- The Outreach Evaluation is post-activity evaluation, not proposal scoring.
- Beneficiaries and volunteers are separate populations.
- Reported volunteer totals and verified attendance are separate measures.
- Expected outcomes and actual documented results remain separate.
- A project report may cover several activities; avoid double-counting the
  project and its activities.
- Satisfaction, service hours, adoption, and impact require their own evidence;
  they are not inferred from attendance.
- Missing values are not zero. Explain data coverage and denominators.
- Separate live operational analytics from endorsed accomplishment snapshots.
- A metric expands its authorized source records in the same workspace; filters
  persist in drill-downs.
- Consolidation uses selected current endorsed campus versions, not superseded
  versions added again. Do not sum overlapping project/activity reports or
  quarterly unique-person counts into a misleading annual unique-person total.
- Show a named comparison period before showing a change percentage.
- Narrative outcomes are not automatically scored or treated as causal impact.

Confirmed first-release decision: use existing activity categories, verified
attendance, reported results and endorsed campus totals. Defer the unconfirmed
three-category Conducted/Participated matrix; do not require those classifications
or display the matrix as an official report. Institutional form applicability,
exact evidence eligibility and hour-verification rules remain to be validated.
All five forms are not automatically mandatory.

The supplied CSS has ten rated questions and a total-score/50 x 100 calculation.
If a structured CSS view is later introduced, retain question-specific labels,
response counts and valid denominators. Missing-response policy and survey
administration must be confirmed. Full online survey collection is deferred.

Community Extension submission remains in HRIS/REI-IS; this design covers the
agreed outreach/volunteer workflow and references other systems where needed.
Reference form layouts must remain replaceable pending the authorized release.

## Responsive behavior and accessibility

Design reference canvases: 1440px desktop, 1024px tablet, and 390px mobile.
Also check 320px and intermediate widths; let content determine actual reflow.

- Label the mobile Menu control; preserve current location and page identity.
- Stack review columns before either becomes unreadable.
- On narrow screens a contextual panel may occupy the available width, but keep
  the parent selection and a clear return action; never squeeze a desktop split.
- Reflow tables or contain their scrolling within a labelled region.
- Never allow page-level horizontal overflow or clip essential text.
- Provide 44px touch areas and spacing between adjacent actions.
- Long references, titles, and department names wrap naturally.
- Maintain visible keyboard focus, logical source order, and labelled controls.
- Dialogs support keyboard operation, focus return, and Escape where appropriate.
- Text/status pairs accompany semantic colors; charts need labels/tables.
- Verify text contrast of at least 4.5:1 for normal text and 3:1 for WCAG-defined
  large text; relevant control/focus boundaries require 3:1 contrast.
- Allow 200% text zoom and avoid fixed controls covering content or focused fields.
- Respect reduced-motion preferences; do not add autoplay decoration.

## Required states

For each applicable view, design:

- First-use empty state with the next useful action.
- No matching filtered results with a clear-filter action.
- Loading with context.
- Inline validation preserving entered values.
- Upload progress, unsupported file, upload failure and successful upload.
- Saving/saved/save-failed feedback.
- Returned-for-correction state with specific reasons.
- Read-only confirmed/endorsed version and historical version selection.
- Unavailable document and browser-preview fallback.
- Unauthorized/not-found state that does not reveal private data.
- Record changed elsewhere: refresh/review before confirming.
- Duplicate submission/action feedback without a second record.

## Prototype journeys and acceptance

Connect these journeys within the four workspaces:

1. Director releases a memo; Coordinator opens a campus call.
2. Department submits, follows its private receipt, and revises a returned proposal.
3. Coordinator accepts proposals, builds a masterlist, and endorses it.
4. Director reviews PDFs, records approval coverage, and confirms the entire batch.
5. Coordinator creates an activity from the proposal, saves, reviews and publishes.
6. Volunteer registers; Coordinator records attendance during the activity.
7. Coordinator uploads applicable evidence, records results and endorses a quarter.
8. Director reviews the frozen version, exports, consolidates and records submission.
9. Returned report becomes a corrected version without overwriting the previous one.
10. An analytics total expands matching authorized source records in place.

Deliver a four-workspace index, named role variants, connected same-screen tasks,
shared component library, responsive/state variants and print-report layout.
Do not deliver a separate page for every frame or an unconnected set of mockups.

Acceptance checks:

- Staff primary navigation has exactly Home, Proposals, Activities, and Reports
  & Analytics. Supporting retained tools remain under authorized secondary access.
- Review/return, masterlist construction/confirmation, activity editing/preview,
  attendance/evidence, report endorsement/export and metric inspection each stay
  in their task workspace.
- Approval confirmation and activity publication remain different explicit actions.
- Proposal filters, selected record, unsaved edits and scroll context survive
  validation and temporary preview/dialog states; browser Back behaves predictably.
- No nested substantial panels/dialogs or unnecessary review/preview/export pages.
- Director variants never expose unendorsed submissions or draft campus reports.
- Existing Volunteer and Administrator interfaces and permissions are retained.
- Compact layouts remain readable with keyboard access, 44px targets and zoom.

Audit changed UI against the current Web Design Guidelines before implementation
handoff. This change updates a design document only; it does not claim that a
rendered UI audit has passed. Design mockups alone do not establish working
backend authorization, correct analytics or accessibility conformance.

## Scope and source notes

Source decisions come from this planning conversation and the reviewed REI
manual, READ ME note, and five supplied forms. These materials are requirements
evidence, not authority to distribute documents or modify external systems.

The inspected local workspace contains Simple Hub routes/templates and legacy
staff journeys. Implementation documentation also records unfinished behaviors.
Reconcile this target design with actual routes and services before coding; do
not assume a flowchart or screen mockup proves the backend is complete.

Preserve unrelated working changes, legacy activities and current Administrator
functions. This document does not authorize production migration, deployment,
publishing, electronic signatures, new approving-office accounts, or advanced
automated impact scoring.
