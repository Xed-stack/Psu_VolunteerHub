# Five-form workflow audit

18 December 2026 · Desktop Chromium, 1440 × 900 · Disposable Flask test databases

## Scope

One Lingayen proposal, one masterlist, one activity, one registered volunteer, five required forms, a Q2 2027 correction and one university package. The other eight campuses had no endorsed reports in scope. No prior applicability decisions or reasons were seeded.

The test exercised the built staff screens from annual call publication through intake, findings, masterlist, institutional confirmation, posting, attendance, evidence, endorsement, return, revision, analytics, consolidation, recording a simulated external endorsement and ZIP download. Department submission and volunteer registration used the application's test clients. No external submission was sent.

## Workload

| Scenario | Coordinator clicks | Coordinator typed fields | Director clicks | Director typed fields | Total clicks | Total typed fields |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Manual control | 33 | 27 | 10 | 6 | 43 | 33 |
| Memo and approval PDFs plus attendance, five form readers disabled | 33 | 25 | 10 | 3 | 43 | 28 |
| All readers enabled, forms available before close | 33 | 9 | 10 | 3 | 43 | 12 |
| All readers enabled, three forms first available after close | 23 | 13 | 10 | 3 | 33 | 16 |

The first three paths each used 12 Coordinator dropdown selections, five Coordinator file selections and one Director file selection. The Director used no dropdowns. The attached proposal was reused.

| Role and stage | Clicks | Manual fields | Autofill fields | Dropdowns |
| --- | ---: | ---: | ---: | ---: |
| Director publishes annual call | 1 | 2 | 2 | 0 |
| Coordinator opens campus intake | 2 | 2 | 0 | 0 |
| Coordinator checks findings, accepts and endorses | 6 | 0 | 0 | 0 |
| Director saves evidence and confirms masterlist | 2 | 3 | 0 | 0 |
| Coordinator prepares and publishes | 4 | 5 | 2 | 3 |
| Coordinator reuses and verifies proposal | 3 | 0 | 0 | 0 |
| Coordinator records attendance | 2 | 0 | 0 | 0 |
| Coordinator uploads and verifies four forms, creates draft | 12 | 0 | 0 | 0 |
| Coordinator completes and endorses v1 | 2 | 19 | 6 | 9 |
| Director returns v1 | 1 | 1 | 1 | 0 |
| Coordinator revises services and endorses v2 | 2 | 1 | 1 | 0 |
| Director opens analytics from v2 | 1 | 0 | 0 | 0 |
| Director selects v2, saves, records endorsement and downloads ZIP | 5 | 0 | 0 | 0 |

## What the app filled

The five forms saved 16 entries for the Coordinator. The campus memo supplied 30 days and 12 activities. The Director's authorization PDF supplied the authority, identifier and date. The two PDFs account for five more saved entries.

- **1.1 Proposal.** Start, end and location carried into posting. The five expected fields contained 27 beneficiaries, Farmers, three volunteers, Reading workshops and Increased Access to Services. Public description, slot capacity and SDG selection remained manual.
- **1.2 Evaluation.** The report suggested 22 actual beneficiaries, Farmers and five reported volunteers. Recorded attendance remained one. The Coordinator selected Conducted and entered 24 encounters separately.
- **1.3 Impact analysis.** The reader extracted “Access to library materials” from the overall impact summary in isolation. The shared outcomes field displayed the verified terminal indicator instead. No second impact narrative was inserted. The form remained attached.
- **1.4 Terminal report.** The draft showed Two workshops, Readers gained skills, Rain and Repeat. Printed sample rows were excluded.
- **1.5 Survey.** The draft showed an individual 90% rating matching 45/50. This is one response, not a campus average.

The browser assertions checked all five expected and eight populated actual fields before editing. V1 saved those values. V2 changed the services wording to “Two guided reading workshops” and retained the same five attachment references. V1's frozen snapshot remained unchanged. The Director received HTTP 403 for private v2. One masterlist confirmation was logged. The endorsed package selected v2 only. Its ZIP passed integrity checks and contained summary.pdf, report.xlsx and activities.csv.

## Timing issue

The main comparison uploaded Forms 1.2, 1.3 and 1.5 at 10:50, before the simulated 11:00 end. Staff verified them after close and then uploaded and verified Form 1.4. This timing is a test condition. It may be impractical for documents completed after delivery.

In a separate run, the same three forms were first available after close. The activity screen marked them Locked because no requirement had been recorded before the end. The Coordinator attached them directly to the quarterly report. All five attachments survived correction and export used v2, but three activity-level reviews were absent. This path used nine dropdowns and the same six staff file selections. Its lower click count reflects omitted actions. The report needed manual beneficiaries, beneficiary group, survey rating and an override of the attendance suggestion from one to five volunteers.

**Recommended change:** Let Coordinators upload and verify the first missing post-activity forms after delivery while preserving prior explicit decisions and frozen reports. Retest both paths before treating the lower count as an efficiency gain.

## Counting rules and limits

A click is a scripted button, link, disclosure, checkbox or radio action. A typed field is one fill or replacement, including dates and numbers. Dropdowns and native file selections are separate. Sign-in, field focus, scrolling, prepared file creation, reading or downloading Word files for human review, and non-staff actions are excluded. The harness opened stage URLs directly, including role handoffs. These are task actions, not a count of every navigation click from Home. The previous sample-PDF audit used different navigation, evidence, fixture data and end points.

The manual control disabled proposal, verified form, PDF label and attendance suggestions in the isolated process. Normal defaults, title linkage and saved authorization reuse remained active. The second control disabled only proposal and verified form extraction. These switches are test controls, not user settings. The test filled copies in memory using the supplied Word layouts, checked the five source file hashes, and advanced application time. It did not validate signatures, policy approvals or the quality of human review.
