# Director and Coordinator Enhancements

Improve how Directors and Coordinators act on attention items, manage event details, and move through reports and proposals. The source is the user's `Enhancements.txt`; its bullets are proposed requirements for this plan.

## In scope

- **Needs Attention:** Director Inspect actions open prescriptive advice for the campus event Coordinator. Coordinator Inspect actions open the selected event details and make the jump visible. Tabs keep a stable position, show the selected state, and display matching content.
- **Coordinator overview and activities:** Show labels on Needs Attention buttons. Activity detail actions scroll to the detail section. Evidence upload opens the file picker.
- **Ended events:** An event ends when its scheduled end date and time pass in Philippine time, even if attendance is incomplete. If an older event has no end time, lock it after its scheduled start time. Require an end time for new events. Lock event edits and attendance changes after the applicable boundary. Coordinators may upload only evidence that is missing; they cannot replace an existing document after the event ends. They may also mark attention notices as read. Directors may still give prescriptive advice to the campus Coordinator.
- **Reports:** Add an Apply action for Year and Period filters.
- **Analytics:** Keep Overview, Comparisons, Needs Attention, and Executive Brief inside the Analytics tab. Overview is the default. Each selection shows its content and selected state; remove “Open reports” from the other three views.
- **Annual Proposals:** Keep the “University call: Not published” tag and visibly disable the unpublished campus-call form until it can be edited.
- **Director consolidation:** Let the Director download consolidated campus report data as CSV, with one row per included activity, for preparing the OVPREI report outside the system. Each row identifies its campus, activity, reporting period, and recorded result measures from the selected frozen version. Remove the action and workflow that record submission to OVPREI or its receipt. Keep existing saved submission records readable as history.

## Proposed implementation order

1. **Set the event boundary and enforce it on the server.** Trace every event, schedule, and attendance write path. Require end times when creating new events. Reject event and attendance edits after the scheduled end, or after the start for older records with no end time. Allow a Coordinator to upload only a document for an unmet evidence requirement, with no replacement of an existing document. Keep explicit, campus-scoped paths for marking an attention notice as read and for Director advice. Show the same permissions in the UI. This comes first because hiding controls alone would leave direct requests able to change records.
2. **Fix Needs Attention actions and tabs.** Make Director Inspect open the selected item's prescriptive advice and Coordinator Inspect open that event's detail section. Use a stable tab row, a visible selected state, and matching content for Active Queue, Your Action, and the other existing tabs. Preserve the selected tab and item in the URL so return navigation works.
3. **Fix Coordinator activity entry points.** Add labels to Overview attention buttons. Have activity rows and all detail actions select the correct record, then scroll and focus the detail heading. Make Upload evidence open the native file picker and show the selected file before submission.
4. **Finish Reports and Analytics navigation.** Add an explicit Apply control for Year and Period on Reports. Keep Analytics as the parent tab with Overview as default; make Comparisons, Needs Attention, and Executive Brief right-side mini-tabs that update content and selected state. Show “Open reports” only in Overview.
5. **Change Director consolidation output.** Add a CSV export from the selected saved version, with one row per included activity and stable column names for campus, activity, period, and recorded measures. Label it as data for external OVPREI report preparation. Remove new OVPREI submission and receipt actions from the Director interface, update status and tracking text, and close their write routes. Preserve historical submission records for viewing.
6. **Make unpublished calls visibly unavailable.** Keep “University call: Not published” visible. Dim the campus-call setup card and disable its inputs and tabs while the Director call is unpublished; include readable text explaining why.
7. **Verify the role flows.** Check Coordinator campus scope and Director permissions with direct requests as well as UI actions. Walk an upcoming and an ended event, missing evidence, attendance edits, Inspect destinations, tab selection, filters, CSV output, and unpublished call state at desktop and narrow widths.

## Current system note

The existing Coordinator activity edit route already rejects changes once the scheduled start is reached. The implementation pass must inspect other event and attendance write paths before claiming the ended-event rule is complete.

Director consolidation already saves a versioned package and exports PDF and XLSX. A separate live report export supports CSV, while OVPREI submission and receipt have their own write routes and status history. The CSV must come from the selected frozen consolidation so it matches the Director's reviewed data.

## Completion criteria

- Upcoming events retain allowed actions. Ended events reject event and attendance changes through direct requests and hide or disable those actions in the interface.
- An ended event accepts a Coordinator upload only for an unmet evidence requirement; existing evidence remains unchanged.
- Each Inspect action opens the role's intended destination and reveals the relevant detail or advice. Selected tabs and filters display matching content without jumping position.
- Reports filters apply only when requested. Analytics mini-tabs remain within Analytics and show the correct selected state and content.
- An unpublished campus call has a readable disabled state, with no usable form controls.
- The Director can export the selected frozen consolidation as CSV with one row per included activity. The exported data matches that saved version. No new OVPREI submission or receipt can be recorded; prior records remain readable.
