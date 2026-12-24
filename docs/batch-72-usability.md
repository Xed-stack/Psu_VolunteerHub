# Batch 72 • PSU Volunteer Hub usability baseline

24 December 2026 · New-Flow at `a9403526` · Lingayen · 2026 annual cycle

## What the walkthrough measured

Chromium at 1366 × 768, signed in, first-use guides dismissed, in-memory
test database. One campus call and one accepted Office A revision were
prepared before counting. The Director and Coordinator used separate sessions.
The volunteer used an account with no conflicting registrations.

Count each link, button or checkbox activation once. Count typing, choosing
dropdown values and selecting files separately as field work. Exclude sign-in,
scrolling, waiting, test setup and OS file picker actions. These are measured
paths through the app, not estimates of how quickly a first-time user will finish.

| Task and starting point | Activations in order | Count | Result |
|---|---|---:|---|
| Coordinator dashboard to endorsement | Masterlists → Prepare masterlist → select Office A → Create draft → Send to Director for authorization | 5 | Membership frozen, awaiting Director |
| Director dashboard to confirmation | Review Masterlists → Open → Save evidence and confirm masterlist | 3 | One revision fully covered. One PDF, authority, identifier and date entered separately. Covered revision already filled. |
| Director confirmation to recorded decision | Needs Attention → Reviewed History | 2 | Confirmed institutional approval and masterlist reference visible |
| Coordinator confirmed record to publication | Prepare activity → select SDG → check proposal review → Save for review → Publish activity | 5 | Private preview before publication. Documents opened with Published status. |
| Volunteer Home to registration | Find activities → Review and join → check agreement → Agree and Join | 4 | Registration Details showed Confirmed |
| Volunteer registration to withdrawal | Withdraw → Confirm Withdrawal | 2 | Registration Details showed Withdrawn |

The Coordinator refreshed the existing record once after the Director acted.
That refresh is separate from the two Coordinator tasks. The approved proposal
reference, revision and institutional approval carried forward. Posting involved
seven text, date or number entries and three dropdown selections. The title
defaulted to Office A. This fixture had no structured activity title. Verify
real proposal imports before assuming users routinely retype those fields.

The first registration used Coastal Cleanup Drive. A second pass found the
new Reading workshop on the first results page and confirmed its registration
in the database. With focus placed on the agreement, Space selected consent,
Tab moved to Agree and Join with a 3 px blue outline, and Enter submitted.
The withdrawal used this second registration.

## Priorities for the next batches

| Observed friction | Proposed change | Preserve |
|---|---|---|
| Director sees “Map authorization”, “Save approval evidence”, a combined action and a separate decision section. | Use “Record approval for this proposal”, “Save evidence only” and “Save evidence and approve masterlist”. Explain which proposals still need evidence. | Existing combined action, separate save, coverage checks and explicit Director decision |
| “Save draft membership” and “Send to Director for authorization” describe different commitments. | Use “Save selected proposals” and “Submit masterlist to Director”. State that submission locks this version. | Revision history and correction route |
| “Save for review” can sound like another approval request. Publishing opens Documents. | Use “Save and preview activity” and “Post activity for volunteers”. Show a direct link to the volunteer listing after posting. | Coordinator preview, publication checks and document access |
| The same empty venue reads “Location not provided”, “Location not provided. Contact the campus coordinator.” and “Not recorded”. | Use “Location not provided” consistently and keep the contact instruction on the review and registration screens. | Current location check before consent |
| “Confirmed” describes both masterlist approval and volunteer registration. | Use “Approved by Director” on confirmed masterlists and “Registration confirmed” for volunteers. | Stored status codes and formal report wording |
| Completed approvals are under Needs Attention. | Link to “View approval history” from the confirmation screen. Keep the existing history page. | Campus visibility, actor, timestamps and audit entries |

The combined Director action already avoids a separate evidence save for the
last covered revision. Keep that shortcut. The volunteer route already skips a
separate details screen. Keep agreement acceptance and final confirmation.
The most promising click reduction here is one direct link to history.

## Readability and follow-up

Desktop masterlist filters measured 12 px text and 40 px height. The proposal
selection label measured 24 px high, and Director evidence labels used 13 px
text. At 390 × 844, the Director record, Coordinator documents and Volunteer
registration screens had no page-wide horizontal overflow. Director record
and PDF links measured 17 px high. Coordinator document controls included
36 px and 40 px heights. Check actual clickable areas and spacing against
the project's 44 px target. Keep the PSU colors, layout hierarchy and visible
keyboard focus.

This was an automated walkthrough. Older users have yet to try these tasks.
The initial synthetic PDF lacked an EOF marker. A valid generated PDF was
used for approval. File replacement during setup is excluded from the count.
Report preparation was disabled for the upcoming workshop. Recheck after
delivery with attendance, evidence and reporting fixtures. Also measure
call creation, department submission, returns, multiple revisions, an NDA
and second-campus access before changing those paths. Repeat the same
starting states and counting rules in Batch 80.
