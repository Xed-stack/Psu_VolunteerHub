# Report corrections and Director review

One 1366 × 768 Chromium walkthrough with synthetic data completed 67 checkpoints through ZIP validation. No horizontal page overflow. Compare the [action log](DESKTOP_BATCHES_34_35.csv) with [batch 33](DESKTOP_BATCHES_32_33.md).

| Role | Button and checkbox clicks | Dropdown selections | Characters | Automated vertical travel |
| --- | ---: | ---: | ---: | ---: |
| Coordinator | 18 → 18 | 1 → 1 | 30 → 30 | 29,993 → 30,205 px |
| Director | 5 → 6 | 1 → 0 | 0 → 0 | 11,376 → 11,196 px |
| Volunteer | 3 → 3 | 0 → 0 | 0 → 0 | 1,271 → 1,255 px |

The Director used one visible topic button in place of a dropdown choice. Both runs used six actions including the choice. The earlier script selected an option directly, so physical mouse clicks cannot be compared precisely. Links, file selections and keyboard probes are excluded from button counts. Travel includes automatic centering, reloads and jumps. The script returned to the page top after testing Review correction options, leaving the new topic button 286 px below the viewport at its lower edge. All other measured click targets fit. Small travel differences may reflect timing, including on unchanged Volunteer screens.

The Coordinator replaced the selected original services text by typing directly. The baseline used programmatic field filling, so it did not measure manual selection effort. A separate keyboard check moved between two requests and verified that revisiting edited services kept the edit without selecting it.

The Director added a remark without returning the report, verified duplicate prevention and recovered the remark after reload. Explicit return created the opportunity for a private revision. The Coordinator re-endorsed with the original attachments and v1 stayed frozen. The workflow retained one masterlist confirmation. Eight targeted tests passed (director report review module and masterlist endorsement freeze), along with the React build and TypeScript check. Other browsers and mobile were outside this run.
