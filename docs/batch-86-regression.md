# Batch 86 regression and export history review

30 December 2026 · New-Flow · Local verification against Batch 85

## Export history

The local *Pedeglorio et al APA Audited Manuscript* describes authorized exports,
retained report scope and Director access to audit records. I found no explicit
requirement for a separate event per consolidated download in that copy. The
[consolidation plan](CONSOLIDATED_DESIGN_IMPLEMENTATION_PLAN.md) requires
exports to use the selected frozen versions.

| Director action | Observed application record |
| --- | --- |
| Download an individual campus report | One `ReportExport` for that report, format, actor and time |
| Save a consolidated version | One `report_draft` workflow entry under its package reference |
| Record the package endorsement | One `report_endorsed` workflow entry under the same reference |
| Download the saved package as PDF, XLSX, CSV or ZIP | No additional `ReportExport`, `WorkflowAction` or `AuditLog` row |

The [new regression test](../tests/test_export_history_batch86.py) checks that
all four downloads leave the endorsed snapshot, workflow entries and prior
campus export intact. A separate isolated check counted the three tables before
and after each download. The counts stayed at 1, 2 and 0 respectively.

The existing history establishes who saved and endorsed a package. It cannot
establish who downloaded it or when. If PSU requires that evidence, confirm
the requirement for a package-specific audit event first. Attributing the
download to each source campus would misstate what the Director downloaded.
No audit records were backfilled and no approval or permission rules changed.

## Digital A4 verification

Desktop Excel 16 opened workbooks from a Director test account against an
in-memory database. Excel generated digital previews only. No physical print
jobs were sent.

| Workbook | A4 pages | Checks |
| --- | ---: | --- |
| Activity accomplishments | 13 | All 42 numbered activities repeated in each of three column groups, plus one matching seeded activity. The scope showed 43 matches and the campus counts summed to 42 conducted activities. |
| Historical participation | 6 | All 42 records, source pages, six unknown counts and the sum of known participations matched the fixture. |
| Annual Operational Plan | 5 | The indicator repeated across both column groups. The comparison showed a target of 10 and a verified actual of 2. |

Checked page dimensions, numbering and numeric overflow in all 24 preview
pages. Visually inspected representative detail and chart pages. In the first
preview Excel placed gridlines through titles and left months out of the legend.
The [workbook formatter](../app/services/report_layout.py) now places labels
on the axes, keeps the comparison legend below the bars, and uses PSU blue
and gold. The delivery line connects monthly counts directly, avoiding a
false dip below zero. Official document templates and report data are unchanged.

## Regression verification

**1,721 unique tests passed across the grouped runs and targeted reruns.**
The first run recorded 1,702 passes, two failures and 16 skips. Both failures
passed after the test corrections below. All 16 skipped cases matched passing
MariaDB tests by class and test name. The final collection added one new
export history test, which passed in the focused run. No unresolved failures
or skips remained. The 42 reporting system tests also passed on rerun.

The grouped Python run used the default test collection with separate temporary
folders. The 16 opt-in SQL cases ran against a separate MariaDB server bound
to loopback, using a new temporary data directory. The server shut down after
the checks. Results below count each test once across reruns.

Two Coordinator tests moved an activity two days ahead while keeping the
2026 list selected. On 30 December that puts the activity in 2027. The tests
now request the year of the new start date. The edit case always crosses a
year boundary and confirms that the previous year returns HTTP 404. All nine
Coordinator cases in that file passed. No application date filter changed.

The 36 focused report, history, form and download checks passed. This group
reproduced the 13 Batch 85 warnings. An isolated import of Matplotlib 3.8.4
with pyparsing 3.3.2 produced six deprecated `parseString` calls, six
`resetCache` calls and one `enablePackrat` call. Separate test processes
can repeat those warnings. The installed dependency check passed. No warnings
were hidden and no dependencies were changed. Verify a compatible Matplotlib
update separately before changing the deployment environment.
