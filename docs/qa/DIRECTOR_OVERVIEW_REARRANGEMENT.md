# Director Overview Rearrangement

## Scope and Direction

Local work on `codex/ui-workflow-overhaul`, based on published `3a158fe`.
No commit, push, deployment, migration, dependency, permission, or calculation change.
Unrelated SQL, documents, local runtime notes, review JPGs, output/tmp and private
preview data remain intact.

The approved reading order is summary → actions → campus results → annual goals →
trends → supporting statistics. Keep the PSU blue/deep blue/gold palette, existing
Inter typography, white surfaces, chart renderers and exact-value fallbacks.
Energy 2 / Rhythm 2 / Motion 1. No new visualization or competing visual style.

- Three Director headline tiles: Conducted Activities, Verified Attendees, and
  Campus Annual Achievement. The duplicate Findings to Review/Active Reviews tile
  is removed in both review modes. Needs Attention retains its own totals/actions.
- Needs Attention precedes Campus Accomplishments in DOM and visual order. At
  desktop widths, the pair uses approximately 45%/55%; below 1280px it stacks.
- Annual achievement details follow campus results. Campus figures and university
  targets have separate columns from 1024px when university scope applies; selected
  campus scope retains one section without an empty column.
- Activity Delivery and the sex-disaggregated attendance chart remain visible,
  with more space for the trend chart. They stack below 1280px.
- Approved Activities/all-time Volunteer Accounts follow the charts, then utility
  links. Coordinator Overview and Reports retain their original layout/five tiles.
- Headline tiles use three columns from 1024px, two columns with the last tile
  spanning the row on smaller tablets, and one column below 480px.

## Design Critique and Audit

Before implementation: moderate defects were duplicate review emphasis, supporting
counts interrupting the chart sequence, equal panel widths restricting comparisons,
and insufficient separation between annual and activity-period figures. The approved
layout resolves these through order, width allocation, scope notes and grouping.

Rendered review confirmed chart readability and the retained PSU direction. One
minor defect was repaired: the long annual heading left its help icon orphaned on
mobile. Its scoped heading now keeps the icon alongside the wrapping title.
The existing native details controls remain expandable; their expanded campus table
can make that panel taller than Needs Attention, which is expected behavior rather
than a reason to force equal card heights or hide records.

The Director guide retains its anchors and follows metrics, Needs Attention, campus
comparison and annual details. Its text no longer describes the removed KPI or ASP.
No Coordinator guide steps were changed.

Fetched the current [Web Interface Guidelines](https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/command.md)
and audited the changed Overview templates, scoped CSS and Director guide text.
Existing semantic headings, labels, visible focus, native links/details, chart text
alternatives, wrapping and mobile targets remain. No animation, unsized media,
external script or dependency was introduced. There are no remaining in-scope
design defects from the rendered review; a different chart style is an optional
preference and was deliberately excluded.

UI/UX Pro Max's two local searches did not return hierarchy-specific matches, so
no search result was treated as a design prescription. The approved hierarchy,
the skill's general UX priorities and the existing PSU patterns guided the work.

## Verification

All automated data was synthetic and isolated in-memory SQLite. Windows sandbox
temporary-directory/browser restrictions required these test processes outside
the sandbox; the original/operational database was not used.

- 57 distinct Python regressions passed across the Director refinement, staff
  Overview, finding review and partner/picker files. The initial run had 55 passes
  and two assertions that assumed a populated trend chart even in an empty fixture.
  After correcting that test expectation, all 14 Director cases passed.
- Both review modes retain one Needs Attention card, consistent category totals,
  queue context and actions. Other metric consumers retain five tiles.
- `scripts/qa_director_overview_rearrange.py`: 19 browser groups covering 1440,
  1280, 1024, 768, 390 and 320px; all four charts render once with identical input
  values across widths. Final layout checks include a 12-period annual series.
- Browser checks verify panel order/widths, three/two/one-column headline states,
  campus expansion, delivery exact values, 44px review actions, filtered scope,
  keyboard queue navigation, Director guide sequence, enlarged text and empty scope.
  Blocked Plotly and no-JavaScript cases retain exact values and review navigation.
- CSS build, JavaScript syntax, 140-template parsing and whitespace checks passed.
- Actual existing port-5000 preview returned HTTP 200 with three Director tiles and
  the approved section order. No restart or database upgrade was needed; its template
  auto-reload serves the local presentation edits.

Screenshots and results: `.qa-overhaul-temp/director-rearrange/` (ignored local
evidence). Isolated preview servers shut down after browser verification.

No full-suite, physical-device, manual screen-reader, true browser zoom, hosted
environment or production performance claim. Enlarged text used a larger root font.

## Skills and Rollback

Skills: UI/UX Pro Max, Frontend Design, Design Critique before/after, Ponytail full,
Antislop core/UI/Human/Layoutmobile during work, Web Design Guidelines, Webapp Testing.

Rollback only this task's Overview template/macro, scoped CSS/generated stylesheet,
Director guide text, affected tests, browser runner and documentation. Preserve
unrelated handoff entries and all application records; no database rollback applies.
