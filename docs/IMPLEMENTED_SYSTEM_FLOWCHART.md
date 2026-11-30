# PSU Volunteer Hub — Implemented System Flowchart

This describes the workflow **as it is currently implemented locally**, not the
proposed flowchart in `Flowchart.pdf`. Routes are the authoritative source; the
SVG companion is `docs/system_flowchart.svg`.

```mermaid
flowchart TD
    A["Director: upload call memorandum<br/>/hub/calls/new"] --> B["Director: release memorandum<br/>/hub/calls/&lt;id&gt;/release"]
    B --> C["Coordinator: open campus call<br/>deadline + public link<br/>/hub/calls/&lt;id&gt;/open"]
    C --> D["Department (no account): submit<br/>info + proposal PDF<br/>/public/proposals/&lt;token&gt;"]
    D --> E{"Submission period open?"}
    E -- No --> X["Submission unavailable"]
    E -- Yes --> F["Receipt + private status/revision link<br/>/public/proposals/status/&lt;token&gt;"]
    F --> G["Coordinator: review PDF in browser<br/>accept or return with notes<br/>/hub/proposals"]
    G -- "Return" --> D
    G -- "Accept" --> H["Accepted proposal revision"]
    H --> I["Coordinator: build masterlist draft<br/>/hub/masterlists"]
    I --> J["Endorse masterlist to Director"]
    J --> K["Director: review batch + record<br/>approval authority/reference/date/<br/>documents/covered revisions"]
    K --> M{"Every proposal covered?"}
    M -- No --> N["Return masterlist → new revision"]
    N --> I
    M -- Yes --> O["Confirm Institutional Approval<br/>(whole batch)"]
    O --> P["Coordinator: create activity<br/>from confirmed proposal<br/>/hub/activities/new"]
    P --> EA["External-agency route:<br/>Presidential approval + endorsements<br/>five-working-day report requirement"]
    EA --> Q["Draft saved → separate review<br/>(approval alone does not publish)"]
    Q --> R{"Publish?"}
    R -- No --> Q
    R -- Yes --> S["Published activity visible to volunteers"]
    S --> T["Volunteer: browse, register,<br/>participate, participation history"]
    T --> U["Coordinator: attendance + evidence uploads<br/>required / not-applicable with reasons<br/>results summary, expected vs actual"]
    U --> V["System: assemble quarterly draft<br/>included activities + evidence"]
    V --> W["Coordinator endorse → frozen version<br/>correction creates a new version"]
    W --> Y["Director: consolidate, export PDF/XLSX,<br/>record OVPREI submission"]
    Y --> Z["Tracking: reference · stage · responsible<br/>role/campus · waiting since · next action<br/>action timeline + protected document viewer"]
```

## Role lanes

| Role | Entry point | Main queues |
|---|---|---|
| Director | `/hub/calls`, `/hub/masterlists`, `/hub/reports`, `/hub/analytics` | Calls, Masterlists, Reports (form templates at `/hub/reports/templates`) |
| Coordinator | `/hub/proposals`, `/hub/masterlists`, `/hub/activities`, `/hub/reports`, `/hub/tracking`, `/hub/analytics` | Review Submissions, Masterlists, Activity Drafts, Reports |
| Department | Public link from an open campus call | Submit, receipt/status, revise — **no account** |
| Volunteer | Existing published activities | Browse, register, participate, history — **no internal hub access** |

## Notes on the current implementation

- Institutional approvals by committees, councils, the President and BOR happen
  **outside** the application. The system records their evidence and gates
  "Confirm Institutional Approval" on full per-proposal coverage. It does not
  replace those decisions.
- Publication is a separate transaction from approval, and approval never
  publishes an activity automatically.
- Every endorsed report version is frozen; corrections create a new version and
  keep history. Director exports read the frozen version, not live data.
- The tracking view is derived from recorded workflow actions, not a second
  manual status process. "Opened" does not mean approved; overdue labels require
  an explicit deadline.
- UI presentation is the legacy Flask route with compact styling; the prototype
  SPA is not in the request path. Director/Admin call tracking links go to the
  reviewer route `/workspaces/annual?tab=submissions&call_id=...`, because the
  bare `/hub/proposals?call_id=...` list is Coordinator-only.

## Known gaps against `Handoff.md`

Not yet implemented: Coordinator rejection with reasons, masterlist readiness
checks, approving-authority/revision-coverage/multi-document approval fields,
a distinct external-agency authorization route, quarterly exclusions with
reasons, OVPREI receipt evidence, CSS scoring, signatories, budget results,
the full structural clones of the Comparisons and Needs Attention analytics
views (Overview is cloned; the other two remain legacy), and concurrency
/rollback tests. These are detailed in `docs/qa/SIMPLE_HUB_STEP4.md` and the
gap table produced from the handoff audit.
