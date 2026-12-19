# PSU Volunteer Hub desktop usability audit

18 December 2026 · New-Flow at `7853c95` · Chromium · 1366 × 768 and 1440 × 900

**Fix masterlist approval first.** The button that saves evidence dominates the screen, the action that confirms the whole list loses part of its label, and a second disabled confirmation appears underneath. The underlying workflow correctly recorded one Director confirmation in each completed run.

![Director approval with the primary label cut off, a stretched secondary button and another disabled confirmation](desktop-2026-12-18/approval.jpg)

## What users could see

At each checkpoint the browser measured the next action before scrolling to activate it. A control counted as visible if its entire box fit in the viewport, its center was unobstructed and it was enabled. If two enabled controls shared a label, either could qualify. Coordinates are relative to the current viewport. The [measurement log](DESKTOP_BUTTONS_2026-12-18.csv) includes the existing scroll offset.

| Role | Visible at 1366 × 768 | Visible at 1440 × 900 | Main obstacle |
| --- | ---: | ---: | --- |
| Coordinator | 5 of 17 | 7 of 17 | Long forms, local save buttons and distant final actions |
| Director | 2 of 7 | 2 of 7 | Approval layout and package actions separated from the selection |
| Volunteer | 2 of 3 | 1 of 3 | Filters displace results. Consent changes the scroll position |
| All | **9 of 27** | **10 of 27** | The first strong button often serves a different task |

These are action opportunities along one scripted journey, including links, optional steps and re-endorsement. They exclude checkboxes, file selection, text entry, dropdowns and public submission. They measure placement, not human success or completion time. The browser centered earlier click targets and sometimes scrolled during field entry. For example, accepting the agreement moved the smaller viewport enough to show Join. A longer viewport alone does not guarantee a higher score. Necessary reading and consent should remain in sequence.

## Are the buttons standardized?

**Partly.** Of 54 measured action instances across both runs, 51 were 44 px high. Two were 40 px, and one was 140 px. Other controls outside this sample included 36 px secondary actions and a 624 px secondary save button. The main inconsistency is what a filled button means and where the user finds it.

| Dimension | Observed | Proposed desktop standard |
| --- | --- | --- |
| Priority | Apply, Save, Verify, Publish and Download can all use solid blue together. | One filled action for the active task. Use outlined controls for alternatives and text links for navigation. Separate filters from decisions. |
| Position | Primary actions occur in table cells, page headers, panels and long footers. | Short forms end with a right-aligned action row. Long forms use a persistent action row inside the active pane. Keep the record, version and status visible. |
| Appearance | Sampled labels range from 11 to 20 px including links. Button corners range from 4 to 8 px. | Reuse PSU blue #00408B, white text, 14 px semibold, 8 px corners and 44 px minimum height. Allow wrapping. Never stretch buttons to match a form column. |
| Wording | “Review & publish” and “Publish activity” coexist. “Open”, “Inspect” and “Apply” require context. | Use sentence case and a verb plus object. “Review draft” opens a preview. Only “Publish activity” publishes. Identify the affected record in accessible names. |
| Decisions | A blue disabled confirmation competes with an enabled confirmation. | Show one confirmation path for the current state. State the missing requirement beside it. Keep return, reject and withdrawal separate from routine progress. |
| Feedback | The participation success banner and field-level correction focus work well. | After saving, announce the result and show the next permitted task. If waiting, name the responsible role. Preserve unsaved edits, visible keyboard focus and duplicate-submit guards. |

## Prioritized implementation batches

### Batch 5 · Fix approval and navigation defects first

- **Director approval.** At 1440 × 900, “Save approval evidence” measured 187 × 624 px. The combined action measured 195 × 140 px with the long unit name. In a [shorter record](desktop-2026-12-18/approval-short.jpg), its content required 213 px in 193 px of available width. Tab reached the confirmation, but the label was clipped. The defect repeated with the standard fonts loaded. Move the editor below the selected row and give its actions a full-width row. Keep “Save evidence only” secondary. When full coverage is possible, show one explicit masterlist confirmation with the list reference, covered count and notification consequence. Retain separate evidence saves for mixed identifiers. Never confirm individual proposals.
- **Selected navigation.** The Director’s active Annual Proposals label measured #002B60 on #00408B, about 1.39:1 contrast. White on that background gives about 9.97:1. Keep the gold marker. When the external icon font fails, [staff icon names wrap vertically](desktop-2026-12-18/offline.jpg). Reuse local SVGs as the Volunteer shell does. Check the active label itself, not only its parent.
- **Acceptance.** At 1366, 1440, 1536 and 1920 px, test short and long names, one and multiple revisions, different evidence IDs, missing coverage, keyboard use, blocked fonts, zoom and a repeated submit. Every label must fit. Exactly one confirmation may be recorded per masterlist.

### Batch 6 · Make the Coordinator’s next action visible

- **Intake and review.** At laptop size, “Save and open campus call” began at y=967. Opening a submission retained the filters and list above the review. The unanswered-findings shortcut began at y=1315. Focus the selected review, show the submission reference, and keep the current decision row visible. Preserve individual No responses, correction deadlines and separate endorsement.
- **Masterlist and posting.** The endorsement action started at y=833 on the laptop. The posting page reached 4,621 px with one activity. Keep the useful missing-field shortcuts. Pin “Save draft” and “Save for review” within the editor. In the [draft preview](desktop-2026-12-18/publish.jpg), “Review & publish” was visible at y=556 while the actual publish action was at y=968. Replace the repeated shortcut with a clear preview state and one publish control. Keep external-agency clearance requirements visible when applicable.
- **Attendance and evidence.** The attendance choice began below the viewport. Keep roster heading, unsaved count and Save attendance together. After selecting three files the save action began at y=1162. After saving, verification was at y=1054. Bring the file review group into view. In the [verification panel](desktop-2026-12-18/evidence.jpg), three solid per-file buttons compete with the batch button. Make individual actions secondary, preserve review links and never infer verification.
- **Quarterly report.** The [single-activity draft](desktop-2026-12-18/report.jpg) reached 7,602 px. Readiness asked for decisions and results that were already suggested in editable controls. Distinguish “Suggested, review before saving” from “Missing”. Consolidate repeated Save controls into a persistent draft action and a separate explicit endorsement. After the last audited field, Save & endorse was at y=1953 and after correction at y=2745. Preserve automatic focus on the requested correction and the original frozen version.
- **Acceptance.** At each transition, a visible action or a named jump to the first unresolved requirement must be reachable without searching. Verify the pinned controls do not cover focused fields or the last row. Report the action’s purpose, record and save state to keyboard users.

### Batch 7 · Simplify Director review and consolidation

- **Annual call and home.** The annual publication action was below the viewport after autofill. Place it beside the reviewed year and target. On home, give the current pending task priority over parallel analytics and consolidation shortcuts. Keep the distinction between editing an existing call and publishing a new one.
- **Needs Attention and tracking.** Both staff queues put filters ahead of work. The first “Inspect” appeared at y=936 for the Director and y=1096 for the Coordinator in the final [queue check](desktop-2026-12-18/queue.jpg). Prioritize “Your action”, show the first actionable row and replace generic Inspect with a destination. Link reference, responsible role and next step in tracking. Keep waiting items accessible.
- **Review and correction.** Analytics is visible first. “Continue to consolidation” began at y=1085 on the laptop. Add a visible jump to the decision area beside frozen evidence. Preserve the optional editable remark, unsent recovery and explicit Return action. A return must never become an approval step.
- **Package.** Save package began at y=1475. After saving, Record external endorsement began at y=2185 on the laptop. Keep the selected count, saved version and next permitted action together. Before saving, prioritize review and Save package. After saving, surface the ZIP and a separate clearly labeled record of external endorsement. After locking, prioritize the ZIP and group the [individual exports](desktop-2026-12-18/exports.jpg) under other formats. Keep the exact source versions and explicit external record.
- **Acceptance.** Unchecking the last source prevents saving. Unsaved selections prevent endorsement. The user can identify the saved version and next action from the current viewport. No automatic endorsement or new approval gate.

### Batch 8 · Improve Volunteer discovery and the public handoff

- **Home and search.** The first-use guide scrolled Home down by 699 px on the laptop. After skipping it, Find activities was visible near the top. Keep guide dismissal visible. [Search results](desktop-2026-12-18/browse.jpg) started below the first laptop viewport. The first result title was at y=854 and the target at y=1069. Reclaim the duplicate heading and filter whitespace. Put search, applied filters and a compact reset above the first result.
- **Consent and registration.** Keep “Review and join” visible as it was at y=530. Keep the agreement and explicit consent before joining. A visible “Go to agreement” link can shorten scanning. On the [confirmation screen](desktop-2026-12-18/joined.jpg), Withdraw was visible at y=664 while View Activity Details began at y=773. Prioritize the date, venue and “View activity” or “My activities”. Keep withdrawal available with its deadline and separate confirmation.
- **History.** The first registration link began at y=801. Keep upcoming and past tabs, show the first activity and attendance status before secondary filters, and make the entire labeled row easy to activate. Preserve the distinction between registration and attendance.
- **Public department handoff.** The submission button began at y=831. Keep the file requirement and contact fields together with a visible route to Submit. Preserve the prominent private receipt link. On return, lead with the requested change, deadline and whether a replacement is required. Department submission remains account-free.
- **Acceptance.** At 1366 × 768 the first matching result and the first registration should be visible. After joining, the most prominent action should help the volunteer attend. Test no results, full and closed activities, duplicate registration and withdrawal separately.

## Retest and limits

Two complete browser runs used synthetic accounts, temporary databases, the standard fonts and one campus activity. Each recorded 71 screen states, including repeat checkpoints. Neither run showed document-level horizontal overflow. A separate blocked-font run exposed the icon fallback. The approval layout was also checked at 1536 × 864 and 1920 × 1080.

The walkthrough covered the annual call, campus opening, public submission and receipt, review, masterlist, one Director confirmation, draft and publication, Volunteer browsing and registration, attendance, four verified documents, quarterly endorsement, return, private revision, re-endorsement, analytics, consolidation, simulated external endorsement, ZIP integrity, tracking and history. A separate run returned a proposal and submitted a second revision. The withdrawal screen was inspected without withdrawing the participant needed for attendance.

The sessions started authenticated. Some stages used direct URLs. This audit did not test every alternative path, perform a live external submission, certify accessibility or measure real-user search time. External-agency controls were checked in source. No mobile layouts were evaluated. The [flowchart](../IMPLEMENTED_SYSTEM_FLOWCHART.md) provided the role sequence. Current screens supplied the observations where older documentation differed.

Repeat the same checkpoints after each batch. Ask a first-time user from each role to identify the next action without prompting. Record time to first correct action, unnecessary scrolling, wrong clicks, recovery after an error and completion. Count an explicit jump to mandatory review separately from a final decision. Keep all three roles, private drafts, version history and one Director confirmation per masterlist.
