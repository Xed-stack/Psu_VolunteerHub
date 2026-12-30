# Batch 85 download and print verification

30 December 2026 · New-Flow · Digital previews only

## Findings and fixes

Desktop Excel 16.0 split the 11 columns of the saved Activities sheet across
two pages even for a single activity. The sheet now fits one landscape A4
page across and repeats its headings on subsequent pages. Wider operational
reports keep their existing print settings. Long responses now continue at
word boundaries where possible. Unbroken strings still wrap across rows.

| Synthetic sample | Direct PDF | Excel preview before | Excel preview after |
| --- | ---: | ---: | ---: |
| One activity | 1 page | 5 pages | 4 pages |
| 28 activities and a long response | 5 pages | 11 pages | 7 pages |

The Excel counts include every worksheet. The 28 activities printed in two
groups of 18 and 10 with all columns visible. Both long previews retained
the final activity, all 95 repeated test sentences and the final observation.
The A4 checks covered page numbers, repeated headings, margins and final rows.
Desktop Excel opened the CSV and workbook samples with Peña and Muñoz intact.
No jobs were sent to a printer.

## Downloads and access

- For an isolated Director account, the ZIP matched the separate downloads
  by CSV bytes, workbook sheet names and cell values, and extracted PDF text.
  The quarterly and annual reports shared an activity. The export retained
  one row, one recorded attendee and five beneficiary encounters. Editing the
  live activity after consolidation did not change the saved title.
- Coordinators from both campuses and a Volunteer received HTTP 403 for
  Director-only report and package downloads. The second campus Coordinator
  could not open the first campus report. Denials created no report export
  entries. The two successful individual report downloads recorded the
  Director and correct formats. The existing consolidation route does not
  write individual ReportExport entries. Audit behavior was left unchanged.
- The Director and Coordinator downloads of the 2026 proposal, post-evaluation,
  terminal report and client survey matched the installed DOCX files byte for
  byte and passed archive integrity checks. Volunteers were denied all four.
  The comparison used the installed copies, without independent certification
  of their approval status.

## Regression checks

56 focused tests passed using isolated test data. The checks included
[download and print cases](../tests/test_downloads_batch85.py),
[long reports and missing values](../tests/test_downloads_batch84.py),
report filters and journeys, REI forms, frozen reports and consolidation.
The flow and form group reported 13 warnings. The full suite and deployed
environment were outside this check.
