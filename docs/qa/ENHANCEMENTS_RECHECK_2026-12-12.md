# Enhancements recheck, 12 December 2026

Source: the user asked to check the remaining items in `C:/Users/arlro/Downloadsbading/Enhancements.txt`. The requested behaviors and earlier user decisions define scope; the source file was not changed.

## Fixed in this follow-up

- Director Inspect: the generated queue used to open report results when Finding Reviews was disabled. It now opens prescriptive advice for that exact activity/finding, with evidence and the existing explicit Coordinator notification action. No notification is sent by opening it. With Finding Reviews enabled, Inspect retains the exact review destination.
- Needs Attention: active, own-action, waiting, and history views now use the same queue shell with a clear selected state. History no longer switches layout. Review sorting, category filters, CSV export, exact history links, and Coordinator completion remain available when their review feature is enabled.
- Analytics: both roles use one Reports/Analytics row with Overview, Comparisons, Needs Attention, and Executive Brief on the right. Overview is the default. Only Overview displays Open Reports. Navigation stays in the same position across views at desktop and mobile widths; all URLs retain Analytics as the parent section. Removed duplicate nested navigation in the Coordinator overview.
- Evidence upload: selecting Upload evidence opens the native file picker even when the disclosure is already expanded. The Complete evidence action also opens the picker for a missing required document.
- Ended-event lock: a Director could still request a document correction after the end and change verification metadata. The server now rejects it and the UI hides this action. Advice remains available. Coordinator Home no longer asks users to record missing attendance after the lock.

## Existing behaviors rechecked

- Coordinator Home attention actions have visible text labels.
- Coordinator Inspect and activity title links select the exact record, scroll its heading into view, and focus it.
- Reports Year/Period filters have Apply filters and do not navigate on selection alone.
- Unpublished calls retain University call: Not published, disable their fieldset and navigation, and visibly dim the form.
- Ended activities retain the previously implemented write locks and missing-required-evidence-only upload rule.

## Evidence

- TypeScript check and React production build passed.
- Eleven focused tests passed: advice access and read-only behavior; queue views with review storage disabled/enabled; exact review links; completed history; Director/Coordinator permissions; ended document correction denial; and missing-only evidence uploads.
- Playwright checked Director and Coordinator at 1365px and 390px: all four Analytics views and all four queue views selected correctly, tab positions stayed stable, and no page-level overflow or JavaScript errors appeared.
- Playwright also checked visible action labels, Coordinator Inspect/title scrolling, the file chooser on two consecutive Upload evidence clicks, explicit report filtering, and the unpublished call state.
- Screenshots and browser script are local in `instance/enhancements-*` and `instance/check-enhancements-remaining.py`. Checks did not save reports/packages, record endorsement, upload a document, or send a notification.
- Reviewed changed navigation, labels, focus, keyboard behavior, responsive wrapping, and native upload controls against current Web Interface Guidelines and Modern Web Guidance. Ponytail remains off. Existing unrelated Volunteer/auth changes were preserved.

## Scope boundaries

These changes are local and uncommitted. They do not implement the broader Home task-list plan, change external document approval policy, expose all activity creation settings, or add schedule/location extraction from proposal documents. The latter two requests were discussed earlier and remain pending.
