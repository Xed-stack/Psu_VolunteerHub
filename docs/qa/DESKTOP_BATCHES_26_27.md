# Desktop form navigation and shortcuts

One Chromium walkthrough at 1366 × 768 used synthetic data and the same route as batch 25. All 66 checkpoints completed without horizontal overflow. The [action log](DESKTOP_BATCHES_26_27.csv) matches the previous route by role, stage, control and input length.

| Role | Clicks, 25 → 27 | Typed characters | Scroll to reveal click targets |
| --- | ---: | ---: | ---: |
| Coordinator | 18 → 18 | 30 → 30 | 0 → 0 px |
| Director | 5 → 5 | 0 → 0 | 0 → 0 px |
| Volunteer | 3 → 3 | 0 → 0 | 0 → 0 px |

Clicks include checkboxes. Setup, movement between stages, file pickers, dropdown choices, optional downloads and shortcut probes are excluded. Each scroll gap is the minimum distance to bring a measured click target into view before automation scrolls. Reading, input navigation and actual wheel travel were unmeasured. The route showed no reduction on these measures.

The route covered proposal intake, one Director confirmation per masterlist, posting, explicit agreement, attendance, the five internal forms, correction, resubmission, endorsement and ZIP checks. Five focused tests passed for registration, duplicate confirmation prevention, preparation from the confirmed revision, failed endorsement rollback and repeated report returns.

## Desktop controls

The header offers navigation from 1024 CSS pixels wide on supported forms. When multiple action groups are present, focus a field in the intended form first. A shortcut only moves focus. Press Enter or use the original button to activate an action.

| Shortcut | Destination verified during the walkthrough |
| --- | --- |
| Alt+Shift+N | Missing approving authority or unchecked Volunteer agreement |
| Alt+Shift+D | Coordinator posting draft button |
| Alt+Shift+A | Report endorsement, Director confirmation or Volunteer join button |

Shortcut probes restored the prior scroll position. A separate Chromium check covered a schedule conflict, navigation by mouse, an unchecked agreement, a collapsed required field, hidden controls below desktop width and calendar download. After the walkthrough, a focused validation check caught duplicate messages. The fix preserves the existing validator and supplies inline messages for later forms. The focused retest passed for both kinds of form, including clearing errors after correction.

JavaScript syntax and whitespace checks passed. Other browsers, system shortcut conflicts and a full mobile flow remain untested.
