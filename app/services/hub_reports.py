"""Evidence requirements, quarterly drafts, frozen exports and OVPREI records."""
import io
import csv
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

from flask_login import current_user
from sqlalchemy import or_

from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.simple_hub import (ActivityEvidenceDecision, ConsolidatedReport,
                                   EvidenceTemplate, HubActivityLink, HubReport,
                                   HubReportItem, OvpreiReceipt, ReportingDeadline,
                                   ReportingExclusion, ReportExport)
from app.services import hub_categories as categories
from app.services import hub_tracking as tracking
from app.services.rei_forms import read_results
from app.services.roster_identity import repeated_presence
from app.services.activity_workflow import POST_ACTIVITY_FORMS, attendance_close, local_now
from app.services.attendance_state import default_condition

FORM_KINDS = ('proposal', *POST_ACTIVITY_FORMS)
FORM_NUMBERS = {'proposal': '1.1', 'post_evaluation': '1.2', 'terminal_report': '1.4', 'client_survey': '1.5'}
VERIFIED_REASONS = {
    'proposal': 'The proposal documents the planned activity.',
    'post_evaluation': 'The evaluation records how the activity was carried out.',
    'terminal_report': 'The terminal report documents services and results.',
    'client_survey': 'The survey records client feedback.',
}
FORM_LABELS = {'proposal': 'Proposal', 'post_evaluation': 'Post-activity evaluation',
               'terminal_report': 'Terminal report',
               'client_survey': 'Client satisfaction survey'}
REQUIRED_EXPECTED_RESULTS = ('beneficiaries', 'beneficiary_groups', 'volunteers', 'services', 'outcomes')
REQUIRED_ACTUAL_RESULTS = ('beneficiaries', 'beneficiary_groups', 'reported_volunteers', 'services', 'outcomes')
TERMINAL_ACTUAL_LABELS = {
    'actual beneficiaries': 'beneficiaries',
    'actual beneficiary groups': 'beneficiary_groups',
    'actual services': 'services',
    'actual outcomes': 'outcomes',
    'challenges': 'challenges',
    'recommendations': 'recommendations',
}
CALCULATION_VERSION = 'simple-hub-frozen-v1'
UNCONFIGURED_DEADLINE = 'Reporting deadline not configured'


def impact_review_date(event):
    end = (event.end_date or event.date).date()
    year = end.year + 5
    if year > date.max.year:
        return None
    if end.month == 2 and end.day == 29:
        end = end.replace(day=28)
    return end.replace(year=year).isoformat()


def impact_suggestion(report, base):
    """Keep existing recommendations and append complete five-year reminders only."""
    excluded = excluded_ids(report)
    notes = []
    for item in sorted(report.items, key=lambda row: row.activity_id):
        if item.activity_id in excluded or not item.event:
            continue
        due = impact_review_date(item.event)
        if due:
            note = f'Assess the impact of {item.event.title} on {due}.'
            if note not in base and note not in notes:
                notes.append(note)
    if not notes:
        return None
    prefix = base.rstrip()
    if prefix:
        prefix += ' ' if prefix.endswith(('.', '!', '?')) else '. '
    value = prefix + ' '.join(notes)
    # Browser maxlength counts UTF-16 code units.
    return dict(base=base, value=value if len(value.encode('utf-16-le')) <= 4000 else None,
                count=len(notes))


def working_days_after(start, days=5, holidays=()):
    """Count weekdays after the end date, excluding supplied university holidays."""
    if not isinstance(start, date) or days < 1:
        raise ValueError('Provide an end date and a positive number of working days.')
    skipped = set(holidays or ())
    value, counted = start, 0
    while counted < days:
        value += timedelta(days=1)
        if value.weekday() < 5 and value not in skipped:
            counted += 1
    return value


def record_report_deadline(link):
    """Compute the due date only from an imported university calendar."""
    from app.services import hub_calendar
    if not link.is_external_agency or not link.event or not link.event.end_date:
        link.report_due_date = None
        return None
    if not hub_calendar.is_configured():
        link.report_due_date = None
        return None
    link.report_due_date = working_days_after(link.event.end_date.date(),
                                              link.report_deadline_days or 5,
                                              hub_calendar.holidays())
    return link.report_due_date


def validate_endorsement_forms(report):
    statuses = {k: v for k, v in (report.form_statuses or {}).items() if k != 'impact_analysis'}
    if report.scope == 'quarterly':
        missing = [FORM_LABELS[kind] for kind in FORM_KINDS if kind not in statuses]
        if missing:
            raise ValueError('Record a form decision for ' + ', '.join(missing) + '.')
    from app.services.hub_documents import private_file
    validate_form_statuses(statuses, require_reason=report.scope == 'quarterly')
    if report.scope == 'quarterly':
        for kind, form in statuses.items():
            if form['status'] == 'required' and not private_file(form['document'].get('path')):
                raise ValueError(f'{FORM_LABELS[kind]} is unavailable. Attach the file again before endorsement.')
    return statuses


def validate_form_statuses(statuses, require_reason=False):
    """Applicability is categorical, never a decimal score. Not applicable needs a reason."""
    if not isinstance(statuses, dict):
        raise ValueError('Record a decision for each form you are supplying.')
    for kind, value in statuses.items():
        if kind not in FORM_KINDS or not isinstance(value, dict):
            raise ValueError('Choose a listed form.')
        # shortcut: decisions stay words; numeric or decimal scoring is never accepted.
        if value.get('status') not in ('required', 'not_applicable'):
            raise ValueError('Choose Required or Not applicable for each form.')
        reason = (value.get('reason') or '').strip()
        if require_reason and not reason:
            raise ValueError('Give a reason for each form decision.')
        if value['status'] == 'not_applicable' and not reason:
            raise ValueError('Give a reason when a form is not applicable.')
        if value['status'] == 'required' and not value.get('document'):
            raise ValueError('Upload the document for a required form.')
        value['reason'] = reason[:2000]
    return statuses


def validate_quarterly_results(report):
    """Require the core planned and observed results before endorsement."""
    for group, fields in ((report.expected or {}, REQUIRED_EXPECTED_RESULTS),
                          (report.actual or {}, REQUIRED_ACTUAL_RESULTS)):
        missing = [field.replace('_', ' ') for field in fields
                   if not str(group.get(field) or '').strip()]
        if missing:
            section = 'Expected' if fields == REQUIRED_EXPECTED_RESULTS else 'Actual'
            raise ValueError(f'Complete {section.lower()} results before endorsement: '
                             + ', '.join(missing) + '. Enter N/A where a measure does not apply.')


def quarter_for(value):
    return (value.month - 1) // 3 + 1


def evidence_count(event_id):
    return Milestone.query.filter_by(event_id=event_id).filter(
        or_(Milestone.category.is_(None), Milestone.category != 'impact_analysis')).count()


def attendance_gaps(event_id, now=None):
    """List unresolved attendance after applying the midnight default."""
    rows = _unmarked(now).filter(Registration.event_id == event_id)
    return [f'Attendance not recorded for registration {row.id}' for row in rows]


def _unmarked(now):
    return (db.session.query(Registration.event_id, Registration.id).join(Event, Event.id == Registration.event_id)
            .outerjoin(Attendance, Attendance.registration_id == Registration.id)
            .filter(Registration.status != 'cancelled',
                    Attendance.id.is_(None), ~default_condition(now)))


def correction_gaps(decisions, *, verifying_terminal=False):
    gaps = []
    for row in decisions:
        if row.kind not in FORM_KINDS:
            continue
        doc = row.document or {}
        if doc.get('correction_requested_at'):
            gaps.append(f'{row.kind}: replace the document returned for correction')
        elif (doc.get('replaces_milestone_id') and not doc.get('verified_at')
              and not (verifying_terminal and row.kind == 'terminal_report')):
            gaps.append(f'{row.kind}: verify the replacement document')
    return gaps


def report_corrections(report):
    included = {item.activity_id for item in report.items} - excluded_ids(report)
    decisions = ActivityEvidenceDecision.query.filter(
        ActivityEvidenceDecision.activity_id.in_(included), ActivityEvidenceDecision.kind.in_(FORM_KINDS)).all()
    gaps = correction_gaps(decisions)
    for row in decisions:
        form = (report.form_statuses or {}).get(row.kind, {})
        doc = row.document or {}
        if (form.get('source_activity_id') == row.activity_id and doc.get('replaces_milestone_id')
                and form.get('source_id') != f"milestone-{doc.get('milestone_id')}"):
            gaps.append(f'{row.kind}: select the corrected file for this report')
    return gaps


def _required_file_gap(decision, verifying_batch, uploads=None):
    from app.services.hub_documents import private_file

    doc = decision.document or {}
    kind = decision.kind
    if not doc:
        return f'{kind}: required form has no document'
    if doc.get('correction_requested_at'):
        return None  # Already listed by correction_gaps.
    if doc.get('milestone_id'):
        upload = (db.session.get(Milestone, doc['milestone_id']) if uploads is None
                  else uploads.get(doc['milestone_id']))
        if (not upload or upload.event_id != decision.activity_id or upload.category != kind
                or not private_file(upload.upload_path, 'milestones')):
            return f'{kind}: the uploaded file is unavailable'
    elif not private_file(doc.get('path')):
        return f'{kind}: the attached file is unavailable'
    if (kind in POST_ACTIVITY_FORMS and not doc.get('verified_at') and not verifying_batch
            and not doc.get('replaces_milestone_id')):
        return f'{kind}: verify the uploaded file'
    return None


def evidence_gaps(event_id, *, corrections_only=False, verifying_terminal=False):
    """List missing evidence. Coordinator decisions take priority over legacy uploads."""
    decisions = ActivityEvidenceDecision.query.filter_by(activity_id=event_id).filter(
        ActivityEvidenceDecision.kind.in_(FORM_KINDS)).all()
    return _decision_gaps(event_id, decisions, corrections_only, verifying_terminal)


def _decision_gaps(event_id, decisions, corrections_only=False, verifying_terminal=False,
                   supporting_events=None, uploads=None):
    terminal = next((row for row in decisions if row.kind == 'terminal_report'), None)
    gaps = correction_gaps(decisions, verifying_terminal=verifying_terminal)
    if corrections_only:
        return gaps
    if terminal is None or terminal.status not in ('required', 'not_applicable'):
        gaps.append('Terminal report applicability not recorded')
    elif terminal.status == 'not_applicable' and not (terminal.reason or '').strip():
        gaps.append('Terminal report not applicable needs a reason')
    required = [row for row in decisions if row.status == 'required']
    if required:
        gaps.extend(gap for row in required if (gap := _required_file_gap(row, verifying_terminal, uploads)))
    else:
        supported = evidence_count(event_id) if supporting_events is None else event_id in supporting_events
        if not supported:
            gaps.append('No supporting evidence file recorded')
    return gaps


def _window(year, quarter):
    """Calendar quarter window; no quarter means the whole year."""
    if quarter is None:
        return datetime(year, 1, 1), datetime(year + 1, 1, 1)
    start = datetime(year, 3 * (quarter - 1) + 1, 1)
    end_month = 3 * quarter + 1
    return start, datetime(year + (1 if end_month == 13 else 0),
                           1 if end_month == 13 else end_month, 1)


def ended_activities(campus_id, year, quarter, now=None):
    now = now or local_now()
    start, end = _window(year, quarter)
    rows = Event.query.filter(Event.campus_id == campus_id,
                              Event.lifecycle_status == 'approved',
                              Event.end_date > Event.date, Event.end_date <= now,
                              Event.date >= start, Event.date < end).order_by(Event.date, Event.id).all()
    return rows


def eligible_activities(campus_id, year, quarter, now=None, *, verifying_terminal_for=None):
    """Ended, published, non-cancelled activities with complete attendance and evidence."""
    now = now or local_now()
    return [event for event in ended_activities(campus_id, year, quarter, now)
            if not attendance_gaps(event.id, now) and not evidence_gaps(
                event.id, verifying_terminal=event.id == verifying_terminal_for)]


def active_quarterly_reports(campus_id, year, quarter):
    return HubReport.query.filter_by(campus_id=campus_id, year=year, quarter=quarter,
        scope='quarterly').filter(HubReport.status != 'superseded')


def terminal_draft_option(event, milestone, now):
    from app.services.hub_documents import private_file

    year, quarter = event.date.year, (event.date.month - 1) // 3 + 1
    if (not 2000 <= year <= 9998 or not milestone.filename.lower().endswith(('.pdf', '.docx'))
            or not private_file(milestone.upload_path, 'milestones')
            or active_quarterly_reports(event.campus_id, year, quarter).first()):
        return None
    events = eligible_activities(event.campus_id, year, quarter, now,
                                 verifying_terminal_for=event.id)
    if any(row.id == event.id for row in events):
        return dict(year=year, quarter=quarter, activity_count=len(events))
    return None


def endorsement_issue(report, now=None, *, lock=False):
    now = now or local_now()
    included = {item.activity_id for item in report.items} - excluded_ids(report)
    if not included:
        return 'Include at least one completed activity before endorsement.'
    quarter = report.quarter if report.scope == 'quarterly' else None
    if not 2000 <= report.year <= 9998 or (report.scope == 'quarterly' and quarter not in (1, 2, 3, 4)):
        return 'Choose a valid reporting period.'
    start, end = _window(report.year, quarter)
    query = Event.query.filter(Event.id.in_(included), Event.campus_id == report.campus_id,
        Event.lifecycle_status == 'approved', Event.date >= start, Event.date < end,
        Event.end_date > Event.date, Event.end_date <= now).order_by(Event.id)
    if lock:
        query = query.populate_existing().with_for_update()
    events = query.all()
    if len(events) != len(included):
        return 'Review included activities. Each must be published, completed and in this campus and reporting period.'
    if report.scope == 'annual':
        query = HubReport.query.filter_by(campus_id=report.campus_id, year=report.year,
                                          scope='quarterly').filter(
            HubReport.status.in_(['endorsed', 'submitted']))
        if lock:
            query = query.with_for_update()
        sources = [row for row in current_reports(query.all())
                   if row.frozen and not frozen_evidence_findings(row.frozen)]
        if included.difference(annual_activities(sources)):
            return 'Each annual activity needs a current endorsed quarterly report with complete evidence.'
    closes = max(attendance_close(event) for event in events)
    if now < closes:
        return f'Attendance is still editable. Endorsement opens at midnight on {closes:%d %b %Y} Philippine time.'
    for event in events:
        if repeated_presence(event.id):
            return f'Review attendance for {event.title}. Multiple attended entries share an email.'
        if attendance_gaps(event.id, now) or evidence_gaps(event.id):
            return f'Complete attendance and evidence for {event.title} before endorsement.'
    return None


def incomplete_activities(campus_id, year, quarter, now=None):
    return activity_readiness(campus_id, year, quarter, now)[1]


def activity_readiness(campus_id, year, quarter, now=None):
    """Classify one set of ended activities using the same checks as individual reports."""
    now = now or local_now()
    start, end = _window(year, quarter)
    query = Event.query.filter(Event.lifecycle_status == 'approved',
                               Event.end_date > Event.date, Event.end_date <= now,
                               Event.date >= start, Event.date < end)
    if campus_id is not None:
        query = query.filter(Event.campus_id == campus_id)
    events = query.order_by(Event.date, Event.id).all()
    if not events:
        return [], []
    ids = query.with_entities(Event.id)
    missing = defaultdict(list)
    rows = _unmarked(now).filter(Registration.event_id.in_(ids)).order_by(Registration.id)
    for event_id, registration_id in rows:
        missing[event_id].append(f'Attendance not recorded for registration {registration_id}')
    decisions = defaultdict(list)
    for decision in ActivityEvidenceDecision.query.filter(
            ActivityEvidenceDecision.activity_id.in_(ids), ActivityEvidenceDecision.kind.in_(FORM_KINDS)):
        decisions[decision.activity_id].append(decision)
    uploads = {row.id: row for row in db.session.query(
        Milestone.id, Milestone.event_id, Milestone.category, Milestone.upload_path
    ).filter(Milestone.event_id.in_(ids))}
    supporting = {row.event_id for row in uploads.values() if row.category != 'impact_analysis'}
    references = dict(db.session.query(HubActivityLink.event_id, HubActivityLink.reference)
                      .filter(HubActivityLink.event_id.in_(ids)).all())
    ready, incomplete = [], []
    for event in events:
        reasons = missing[event.id] + _decision_gaps(
            event.id, decisions[event.id], supporting_events=supporting, uploads=uploads)
        if reasons:
            incomplete.append(dict(
                event=event, reasons=reasons, attendance_missing=bool(missing[event.id]),
                reference=references.get(event.id, f'Legacy activity {event.id}'),
                campus_id=event.campus_id))
        else:
            ready.append(event)
    return ready, incomplete


def _code_parts(entry):
    if isinstance(entry, dict):
        code = str(entry.get('code', ''))
        group = str(entry.get('group') or code.split('-', 1)[0])
        label = str(entry.get('label') or categories.LABELS.get(code, code))
        return group, code, label
    code = str(entry)
    return code.split('-', 1)[0], code, categories.LABELS.get(code, code)


def frozen_category_totals(items):
    """Separate totals per indicator code. One activity counts once per code."""
    totals = {}
    for item in items:
        for entry in item.category_codes or []:
            parts = _code_parts(entry)
            totals[parts] = totals.get(parts, 0) + 1
    return [dict(group=group, code=code, label=label, count=count)
            for (group, code, label), count in sorted(totals.items())]


def excluded_ids(report):
    return {int(row['activity_id']) for row in (report.exclusions or [])
            if isinstance(row, dict) and str(row.get('activity_id', '')).isdigit()}


def reported_volunteer_suggestion(report, now=None):
    """Suggest a distinct count only from complete, closed volunteer rosters."""
    if report.scope != 'quarterly':
        return None
    now = now or local_now()
    excluded = excluded_ids(report)
    events = [item.event for item in report.items if item.activity_id not in excluded]
    if not events or any(
        not event or event.campus_id != report.campus_id
        or event.lifecycle_status != 'approved' or event.participant_type != 'Volunteer'
        or not event.end_date or event.end_date <= event.date or now < attendance_close(event)
        for event in events
    ):
        return None
    ids = {event.id for event in events}
    roster = (db.session.query(Registration.event_id, Registration.user_id,
                               Registration.external_participant_id, Attendance.status)
              .outerjoin(Attendance, (Attendance.registration_id == Registration.id)
                         & (Attendance.event_id == Registration.event_id))
              .filter(Registration.event_id.in_(ids), Registration.status != 'cancelled').all())
    if ({row.event_id for row in roster} != ids or
            any(row.user_id is None or row.external_participant_id is not None or row.status is None
                for row in roster)):
        return None
    present = [row.user_id for row in roster if row.status == 'present']
    if not present or len(present) != len(set(present)):
        return None
    return len(present)


def _present_counts(event_ids):
    if not event_ids:
        return {}
    return dict(db.session.query(Attendance.event_id, db.func.count(Attendance.id))
        .join(Registration, Registration.id == Attendance.registration_id)
        .filter(Attendance.event_id.in_(event_ids), Attendance.status == 'present',
                Registration.event_id == Attendance.event_id, Registration.status != 'cancelled')
        .group_by(Attendance.event_id).all())


def draft_inputs(report):
    """Return private document choices and editable suggestions for included activities."""
    from app.services.hub_documents import private_file

    excluded = excluded_ids(report)
    events = [item.event for item in report.items if item.activity_id not in excluded
              and item.event and item.event.campus_id == report.campus_id]
    ids = [event.id for event in events]
    decisions = {(row.activity_id, row.kind): row for row in ActivityEvidenceDecision.query.filter(
        ActivityEvidenceDecision.activity_id.in_(ids)).all()}
    files, plans, plan_sources = {}, {}, {}
    for event in events:
        reference = tracking.reference_for_activity(event.id)
        proposal = event.proposal_document or {}
        if event.proposal_record:
            source = proposal.get('path') or event.id
            plans[source] = event.proposal_record.content or {}
            plan_sources[source] = proposal.get('name') or event.title
        for kind in FORM_KINDS:
            decision = decisions.get((event.id, kind))
            if decision and decision.status != 'required':
                continue
            doc = (decision.document or {}) if decision else {}
            if doc.get('correction_requested_at') or (doc.get('replaces_milestone_id') and not doc.get('verified_at')):
                continue
            if doc.get('milestone_id') and doc.get('verified_at'):
                row = db.session.get(Milestone, doc['milestone_id'])
                if not row or row.event_id != event.id or row.category != kind:
                    continue
                path = private_file(row.upload_path, 'milestones')
                key, name = f'milestone-{row.id}', row.filename
            elif kind == 'proposal' and not doc:
                path = private_file(proposal.get('path'))
                key, name = f'proposal-{event.id}', proposal.get('name')
            else:
                continue
            if path and name and name.lower().endswith(('.pdf', '.docx')):
                files.setdefault(kind, {})[key] = dict(activity_id=event.id, path=path,
                    name=name, label=f'{event.title} · {reference} · {event.date:%d %b %Y} · {name}')
    expected = {}
    if events and all(event.proposal_record for event in events):
        for key, field in [('beneficiaries', 'beneficiary_count'), ('volunteers', 'volunteer_count')]:
            counts = [str(plan.get(field, '')) for plan in plans.values()]
            if all(value.isdecimal() and len(value) <= 9 for value in counts):
                expected[key] = str(sum(map(int, counts)))
        services = [plan.get('expected_services') for plan in plans.values()]
        if all(isinstance(service, str) and service.strip() for service in services):
            value = ', '.join(dict.fromkeys(service.strip() for service in services))
            if len(value) <= 2000:
                expected['services'] = value
        for field in ('beneficiary_groups', 'outcomes'):
            groups = [plan.get(field) for plan in plans.values()]
            if all(isinstance(group, list) and group for group in groups):
                value = ', '.join(dict.fromkeys(item for group in groups for item in group))
                if len(value) <= 2000:
                    expected[field] = value
    reasons = {}
    for kind in FORM_KINDS:
        rows = [decisions.get((event.id, kind)) for event in events]
        if not rows or any(not row for row in rows):
            continue
        values = {(row.status, (row.reason or '').strip()) for row in rows}
        if values == {('required', '')}:
            values = {('required', VERIFIED_REASONS[kind])}
        if len(values) != 1:
            continue
        status, reason = values.pop()
        verified_ids = {source['activity_id'] for key, source in files.get(kind, {}).items()
                        if key.startswith('milestone-')}
        if reason and len(reason) <= 2000 and (status == 'not_applicable'
                                    or (status == 'required' and verified_ids == set(ids))):
            reasons[kind] = dict(status=status, reason=reason, activities=len(ids))
    present = sum(_present_counts(ids).values())
    return files, expected, present if events else None, dict(
        expected_sources=list(plan_sources.values()) if expected else [], reason_suggestions=reasons)


def _terminal_values(source):
    labels = {**TERMINAL_ACTUAL_LABELS, 'campus role': 'role', 'beneficiary encounters': 'encounters'}
    return read_results(source, 'terminal_report', labels)


def supporting_suggestions(report, files, *, include_saved=False, reviews=None):
    if report.scope != 'quarterly' or report.status != 'draft':
        return {}
    included = {item.activity_id for item in report.items} - excluded_ids(report)
    if len(included) != 1:
        return {}
    candidates = {}
    for kind in ('post_evaluation', 'client_survey'):
        choices = files.get(kind, {})
        if len(choices) != 1:
            continue
        source_id, source = next(iter(choices.items()))
        if source['activity_id'] not in included or not source_id.startswith('milestone-'):
            continue
        review = reviews.setdefault(source_id, {}) if reviews is not None else None
        results = read_results(source, kind, review=review)
        if review is not None:
            review['values'] = results
        for key, value in results.items():
            saved = (report.actual or {}).get(key)
            if include_saved or saved is None or not str(saved).strip():
                candidates.setdefault(key, []).append(dict(
                    value=value, source_id=source_id, label=source['label'], kind=kind))
    return {key: rows[0] for key, rows in candidates.items() if len({row['value'] for row in rows}) == 1}


def terminal_item_suggestions(report, files, parsed):
    if report.scope != 'quarterly' or report.status != 'draft':
        return {}
    items = {item.activity_id: item for item in report.items}
    suggestions = {}
    for source_id, source in files.get('terminal_report', {}).items():
        item = items.get(source['activity_id'])
        if not item or not source['name'].lower().endswith(('.pdf', '.docx')):
            continue
        if (item.evidence_versions or {}).get('reviewed_terminal') == source_id:
            continue
        needs_role = not (item.conducted or item.participated)
        if not needs_role and item.beneficiary_encounters is not None:
            continue
        values = parsed[source_id] = _terminal_values(source)
        role = values.get('role', '').casefold()
        count = values.get('encounters', '')
        details = {}
        if needs_role and role in ('conducted', 'participated'):
            details['role'] = role
        if item.beneficiary_encounters is None and count.isascii() and count.isdecimal() and len(count) <= 9:
            details['encounters'] = int(count)
        if details:
            suggestions[item.id] = dict(source_id=source_id, label=source['label'], **details)
    return suggestions


def terminal_actual_suggestion(report, files=None, parsed=None):
    """Read actuals from the current verified terminal report for one included activity."""
    if report.scope != 'quarterly':
        return None
    included = {item.activity_id for item in report.items} - excluded_ids(report)
    if len(included) != 1:
        return None
    choices = (draft_inputs(report)[0] if files is None else files).get('terminal_report', {})
    if len(choices) != 1:
        return None
    source_id, source = next(iter(choices.items()))
    if source['activity_id'] not in included or not source['name'].lower().endswith(('.pdf', '.docx')):
        return None

    fields = parsed[source_id] if parsed and source_id in parsed else _terminal_values(source)
    values = {key: fields[key] for key in TERMINAL_ACTUAL_LABELS.values() if key in fields}
    count = values.get('beneficiaries')
    if count and not (count.isascii() and count.isdecimal() and len(count) <= 9):
        del values['beneficiaries']
    return dict(source_id=source_id, label=source['label'], values=values) if values else None


def current_reports(reports_rows):
    """Drop any version that a later correction supersedes."""
    rows = list(reports_rows)
    superseded = {row.supersedes_id for row in rows if row.supersedes_id}
    return [row for row in rows if row.id not in superseded and row.status != 'superseded']


def deadline_for(campus_id, year, quarter=None):
    """Explicit unconfigured state until a dated, referenced deadline is supplied."""
    row = ReportingDeadline.query.filter(
        ReportingDeadline.year == year,
        or_(ReportingDeadline.campus_id == campus_id, ReportingDeadline.campus_id.is_(None)),
        or_(ReportingDeadline.quarter == quarter, ReportingDeadline.quarter.is_(None))
    ).order_by(ReportingDeadline.quarter.isnot(None).desc(),
               ReportingDeadline.campus_id.isnot(None).desc(), ReportingDeadline.id.desc()).first()
    if row is None or not (row.endorsement_due or row.submission_due):
        return dict(configured=False, label=UNCONFIGURED_DEADLINE, reference=None,
                    endorsement_due=None, submission_due=None)
    return dict(configured=True,
                label='Endorsement due ' + row.endorsement_due.strftime('%d %b %Y') if
                row.endorsement_due else 'Submission due ' + row.submission_due.strftime('%d %b %Y'),
                reference=row.reference,
                endorsement_due=row.endorsement_due, submission_due=row.submission_due)


def deadline_state(report):
    return deadline_for(report.campus_id, report.year, report.quarter)


def build_exclusions(report, entries):
    """Validate exclusions against included activities and require a reason."""
    valid = set(report.activity_ids or [])
    result = []
    for entry in entries or []:
        raw_id = str(entry.get('activity_id', '')).strip()
        reason = (entry.get('reason') or '').strip()
        if not raw_id.isdigit() or int(raw_id) not in valid or not reason:
            raise ValueError('Choose an included activity and give a reason for each exclusion.')
        activity_id = int(raw_id)
        if any(row['activity_id'] == activity_id for row in result):
            continue
        result.append(dict(activity_id=activity_id, reason=reason[:2000]))
    return result


def build_frozen(report):
    """Snapshot the selected version. No binaries, rosters or private file paths."""
    campus = db.session.get(Campus, report.campus_id)
    excluded = excluded_ids(report)
    items = [item for item in report.items if item.activity_id not in excluded]
    by_id = {item.activity_id: item for item in items}
    events = {}
    for activity_id in by_id:
        event = db.session.get(Event, activity_id)
        if event is not None:
            events[activity_id] = event
    totals = {}
    for item in items:
        totals[item.category] = totals.get(item.category, 0) + 1
    activities = []
    present_by_activity = _present_counts(list(events))
    for activity_id, item in by_id.items():
        event = events.get(activity_id)
        if event is None:
            continue
        # shortcut: evidence snapshots keep names only; private paths never enter a frozen row.
        evidence = {kind: {key: value.get(key) for key in ('name', 'version') if key in value}
                    for kind, value in (item.evidence_versions or {}).items()
                    if kind != 'impact_analysis' and isinstance(value, dict)}
        activities.append(dict(title=event.title, start=event.date.isoformat(),
                               activity_id=activity_id,
                               reference=tracking.reference_for_activity(activity_id),
                               category=item.category,
                               categories=[_code_parts(code)[1] for code in item.category_codes or []],
                               conducted=item.conducted, participated=item.participated,
                               beneficiary_encounters=item.beneficiary_encounters,
                               recorded_present=present_by_activity.get(activity_id, 0),
                               distinct_person_supported=item.distinct_person_supported,
                               evidence_versions=evidence))
    evidence_index = [dict(activity=row['reference'], kind=kind,
                           document=value.get('name'), version=value.get('version', 1))
                      for row in activities for kind, value in (row['evidence_versions'] or {}).items()]
    verified = sum(present_by_activity.values())
    receipt = OvpreiReceipt.query.filter_by(submission_id=report.id).first()
    return dict(campus=campus.name if campus else 'Unassigned',
                period=f'{report.year} Q{report.quarter}' if report.quarter else str(report.year),
                reference=report.reference, version=report.version, scope=report.scope,
                status=report.status, title=report.title,
                endorsed_at=report.endorsed_at.isoformat() if report.endorsed_at else None,
                endorsement_reference=report.ovprei_reference,
                calculation_version=report.calculation_version or CALCULATION_VERSION,
                totals=totals, category_totals=frozen_category_totals(items),
                overall_count=len({row['activity_id'] for row in activities}),
                conducted_count=sum(1 for row in activities if row['conducted']),
                participated_count=sum(1 for row in activities if row['participated']),
                beneficiary_encounters=(sum(row['beneficiary_encounters'] for row in activities)
                    if all(row['beneficiary_encounters'] is not None for row in activities) else None),
                distinct_person_supported=any(row['distinct_person_supported'] for row in activities),
                beneficiary_basis=report.beneficiary_basis,
                exclusions=[dict(row) for row in report.exclusions or []],
                deadline={key: (value.isoformat() if hasattr(value, 'isoformat') else value)
                          for key, value in deadline_state(report).items()},
                receipt_reference=receipt.reference if receipt else None,
                receipt_at=receipt.received_at.isoformat() if receipt else None,
                activities=activities, evidence_index=evidence_index,
                evidence_complete=(all(not evidence_gaps(item.activity_id) for item in items) if items else None),
                expected=report.expected or {}, actual=report.actual or {},
                reported_volunteers=(report.actual or {}).get('reported_volunteers'),
                attendance_verified=verified,
                form_statuses={kind: {**item, 'document': {'name': item['document'].get('name')}}
                               if item.get('document') else item
                               for kind, item in (report.form_statuses or {}).items() if kind in FORM_KINDS},
                documents_excluded=True, rosters_excluded=True)


def frozen_evidence_findings(saved):
    findings = []
    # Only saved deficiencies are findings on the frozen version. Live gaps are context.
    if saved.get('evidence_complete') is False:
        findings.append(dict(label='This version recorded incomplete activity evidence at endorsement.',
                             remark='Complete the missing activity evidence and resubmit the report.',
                             href='#review-evidence', link_label='Inspect frozen evidence'))
    forms = saved.get('form_statuses') or {}
    for kind, value in forms.items():
        if not isinstance(value, dict):
            continue
        label = FORM_LABELS.get(kind, kind.replace('_', ' ').capitalize())
        if value.get('status') == 'required' and not value.get('document'):
            findings.append(dict(label=f'{label}: required document was not recorded in this frozen version.',
                                 remark=f'Attach the required {label} document.',
                                 href='#review-report-forms', link_label='Inspect frozen report forms'))
        elif value.get('status') == 'not_applicable' and not (value.get('reason') or '').strip():
            findings.append(dict(label=f'{label}: no Not applicable reason was saved.',
                                 remark=f'Explain why {label} is not applicable.',
                                 href='#review-report-forms', link_label='Inspect frozen report forms'))
    return findings


def validate_consolidation_sources(rows):
    if not rows:
        raise ValueError('Select at least one current endorsed report.')
    superseded = {row.supersedes_id for row in HubReport.query.all() if row.supersedes_id}
    for row in rows:
        if row.status not in ('endorsed', 'submitted') or not row.frozen:
            raise ValueError('Only current endorsed campus report versions can be consolidated.')
        if frozen_evidence_findings(row.frozen):
            raise ValueError(f"{row.reference} v{row.version} needs evidence corrections before consolidation.")
        if row.id in superseded:
            raise ValueError('A corrected version replaces one of the selected reports.')


def consolidation_in_period(row, year, quarter=None):
    if row.year != year:
        return False
    if quarter is None or row.quarter == quarter:
        return True
    if row.quarter is not None:
        return False
    activities = (row.frozen or {}).get('activities') or []
    try:
        dates = [date.fromisoformat(activity['start'][:10]) for activity in activities]
    except (KeyError, TypeError, ValueError):
        return False
    return bool(dates) and all(day.year == year and quarter_for(day) == quarter for day in dates)


def consolidation_snapshot(selected, year, quarter=None):
    rows = list(selected)
    validate_consolidation_sources(rows)
    if not all(consolidation_in_period(row, year, quarter) for row in rows):
        raise ValueError('Select source reports from the consolidation period.')
    rows.sort(key=lambda row: (row.endorsed_at or datetime.min, row.id), reverse=True)
    sources = [dict(reference=row.reference, version=row.version, campus_id=row.campus_id,
                    report_id=row.id, campus=row.frozen.get('campus'),
                    activity_count=row.frozen.get('overall_count'),
                    endorsed_at=row.endorsed_at.isoformat() if row.endorsed_at else None,
                    period=row.frozen.get('period'), title=row.frozen.get('title') or row.title)
               for row in rows]
    activities = {}
    memberships = {}
    category_counts = {}
    evidence_index = {}
    exclusions = {}
    for row in rows:
        frozen = row.frozen or {}
        for index, activity in enumerate(frozen.get('activities') or []):
            reference, activity_id = activity.get('reference'), activity.get('activity_id')
            key = ('activity', str(activity_id)) if activity_id is not None else (
                ('reference', reference) if reference else ('source', row.id, index))
            memberships.setdefault(key, {})[row.id] = f'{row.reference} v{row.version}'
            record = activities.setdefault(key, {
                field: activity.get(field) for field in ('activity_id', 'reference', 'title',
                    'start', 'category', 'conducted', 'participated', 'beneficiary_encounters',
                    'recorded_present', 'distinct_person_supported')})
            record.setdefault('campus', frozen.get('campus'))
            record['categories'] = sorted(set(record.get('categories', []))
                                          | set(activity.get('categories') or []))
            evidence = record.setdefault('evidence_versions', {})
            for kind, document in (activity.get('evidence_versions') or {}).items():
                if isinstance(document, dict):
                    evidence.setdefault(kind, {field: document.get(field)
                        for field in ('name', 'version')})
        for entry in frozen.get('evidence_index') or []:
            key = tuple(entry.get(field) for field in ('activity', 'kind', 'document', 'version'))
            evidence_index[key] = dict(zip(('activity', 'kind', 'document', 'version'), key))
        for entry in frozen.get('exclusions') or []:
            key = (entry.get('activity_id'), entry.get('reason'))
            exclusions[key] = dict(activity_id=key[0], reason=key[1])
    details = list(activities.values())
    for activity in details:
        for code in activity['categories']:
            category_counts[code] = category_counts.get(code, 0) + 1

    def total(field):
        values = [activity[field] for activity in details]
        return sum(values) if values and all(isinstance(value, int) for value in values) else None

    # Report level counts can only be added once complete source lists establish that
    # they cover different activities. Older versions may lack per-activity attendance.
    disjoint = sum(len(row.frozen.get('activities') or []) for row in rows) == len(details)
    complete = all(row.frozen.get('overall_count') == len(row.frozen.get('activities') or [])
                   for row in rows)

    def report_total(field):
        if len(rows) == 1:
            value = rows[0].frozen.get(field)
            return value if str(value).isdecimal() else None
        values = [str(row.frozen.get(field)) for row in rows]
        if disjoint and complete and all(value.isdecimal() for value in values):
            return sum(int(value) for value in values)
        return None

    attendance_total = total('recorded_present')
    beneficiary_total = total('beneficiary_encounters')

    included_ids = {str(activity['activity_id']) for activity in details}
    campus_counts = Counter(activity['campus'] or 'Unassigned' for activity in details)
    saved_on = datetime.utcnow()
    frozen = dict(campus='University', period=f'{year} Q{quarter}' if quarter else str(year),
                  reference='', version=1, scope='consolidated', status='draft',
                  title=f'{year} consolidated campus reports',
                  saved_on=saved_on.isoformat(), endorsed_at=None,
                  calculation_version=CALCULATION_VERSION,
                  totals={categories.LABELS.get(code, code): count
                          for code, count in category_counts.items()},
                  category_totals=[dict(group=code.split('-', 1)[0], code=code,
                                        label=categories.LABELS.get(code, code), count=count)
                                   for code, count in sorted(category_counts.items())],
                  overall_count=len(details) if complete else None, sources=sources, activities=details,
                  campus_comparison=[dict(campus=campus, activity_count=count)
                                     for campus, count in sorted(campus_counts.items())],
                  beneficiary_encounters=beneficiary_total,
                  attendance_verified=(attendance_total if attendance_total is not None
                                       else report_total('attendance_verified')),
                  reported_volunteers=report_total('reported_volunteers'),
                  selected_references=[row.reference for row in rows],
                  evidence_index=list(evidence_index.values()),
                  exclusions=[entry for entry in exclusions.values()
                              if str(entry['activity_id']) not in included_ids],
                  documents_excluded=True, rosters_excluded=True,
                  deadline=UNCONFIGURED_DEADLINE)
    overlaps = [dict(title=activities[key]['title'] or activities[key]['reference'] or 'Untitled activity',
                     sources=list(members.values()))
                for key, members in memberships.items() if len(members) > 1]
    return frozen, overlaps, saved_on


def build_consolidation(selected, year, quarter=None, actor_id=None):
    rows = list(selected)
    frozen, _, saved_on = consolidation_snapshot(rows, year, quarter)
    consolidation = ConsolidatedReport(reference=tracking.next_reference(ConsolidatedReport, 'CR'),
        version=1, year=year, quarter=quarter,
        selected_report_ids=[source['report_id'] for source in frozen['sources']], frozen=frozen,
        status='draft', created_by_id=actor_id, created_at=saved_on)
    db.session.add(consolidation)
    frozen['reference'] = consolidation.reference
    for row in rows:
        row.consolidated = True
    return consolidation


def annual_activities(source_reports):
    included = {}
    for report in source_reports:
        frozen = report.frozen or {}
        excluded = {entry['activity_id'] for entry in frozen.get('exclusions', [])}
        for activity in frozen.get('activities', []):
            identity = activity.get('activity_id')
            if identity and identity not in excluded:
                included.setdefault(identity, activity)
    return included


def reusable_activity_ids(source_reports):
    return list(annual_activities(source_reports))


def record_receipt(report, reference, received_at, document=None):
    """Receipt is a separate record from the recorded OVPREI submission."""
    report.ovprei_receipt_reference = reference[:120]
    report.ovprei_receipt_at = received_at
    return OvpreiReceipt(submission_id=report.id, reference=reference[:120],
                         received_at=received_at, document=document)


def _result_rows(frozen):
    expected, actual = frozen.get('expected') or {}, frozen.get('actual') or {}
    for label, planned, reported in (
        ('Beneficiaries', 'beneficiaries', 'beneficiaries'),
        ('Beneficiary groups', 'beneficiary_groups', 'beneficiary_groups'),
        ('Volunteers', 'volunteers', 'reported_volunteers'),
        ('Services', 'services', 'services'),
        ('Outcomes', 'outcomes', 'outcomes'),
        ('Challenges', None, 'challenges'),
        ('Recommendations', None, 'recommendations'),
        ('Survey summary', None, 'survey_summary'),
        ('Documented hours', None, 'documented_hours'),
    ):
        if planned in expected or reported in actual:
            yield [label, expected.get(planned) if planned else 'Not applicable', actual.get(reported)]
    if frozen.get('beneficiary_basis'):
        yield ['Beneficiary counting basis', 'Not applicable', frozen['beneficiary_basis']]


FORM_HEADERS = ['Form', 'Decision', 'Reason', 'Document name']


def _form_rows(frozen):
    for kind in FORM_KINDS:
        item = (frozen.get('form_statuses') or {}).get(kind)
        if item:
            decision = {'required': 'Required', 'not_applicable': 'Not applicable'}.get(item.get('status'))
            yield [FORM_LABELS[kind], decision, item.get('reason'), (item.get('document') or {}).get('name')]


def _sources(frozen):
    for row in frozen.get('sources') or []:
        yield [row.get(key) for key in ('campus', 'period', 'reference', 'version',
                                        'title', 'activity_count', 'endorsed_at')]


SOURCE_HEADERS = ['Campus', 'Period', 'Reference', 'Version', 'Source report', 'Activities', 'Endorsed on (UTC)']
RESULT_HEADERS = ['Measure', 'Expected', 'Actual']


def export_pdf(frozen):
    from reportlab.platypus import PageBreak, SimpleDocTemplate, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from xml.sax.saxutils import escape
    from app.services.report_layout import BLUE, build_pdf, display, report_table

    styles = getSampleStyleSheet()
    for name in ('Title', 'Heading2'):
        styles[name].textColor = colors.HexColor('#' + BLUE)

    styles['Heading2'].keepWithNext = True
    styles['Heading2'].spaceBefore = 6
    styles['Heading2'].spaceAfter = 4
    styles['Heading2'].fontSize = 13

    def recorded(key):
        return escape(display(frozen.get(key)))

    def section(label, rows, widths):
        content.extend([Paragraph(label, styles['Heading2']),
                        report_table(rows, widths)])

    content = [Paragraph(f'PSU · {recorded("title")}', styles['Title']),
               Paragraph(f'{recorded("campus")} · {recorded("period")} · {recorded("reference")} '
                         f'· Version {recorded("version")} · Status: {recorded("status")}', styles['Normal'])]
    for key, label in [('saved_on', 'Saved On (UTC)'), ('endorsed_at', 'Endorsed On (UTC)'),
                       ('endorsement_reference', 'Endorsement reference'),
                       ('receipt_reference', 'Receipt reference'), ('receipt_at', 'Receipt date')]:
        if frozen.get(key):
            content.append(Paragraph(f'{label}: {recorded(key)}', styles['Normal']))
    deadline = frozen.get('deadline')
    if deadline:
        label = deadline.get('label') if isinstance(deadline, dict) else deadline
        content.append(Paragraph(f'Reporting deadline: {escape(display(label))}', styles['Normal']))
    content.extend([Paragraph('Reported results', styles['Heading2']),
                    report_table([['Overall activity count', 'Number of Actual Volunteers',
                                   'Beneficiaries Reached', 'Recorded Present'],
                                  [frozen.get(key) for key in ('overall_count', 'reported_volunteers',
                                   'beneficiary_encounters', 'attendance_verified')]], [170, 220, 190, 180]),
                    Paragraph('Individuals may be counted across multiple activities. '
                              'Attendance is evidence of presence, not impact, satisfaction or service hours.',
                              styles['Normal'])])
    results = list(_result_rows(frozen))
    if results:
        section('Expected and actual results', [RESULT_HEADERS, *results], [130, 315, 315])
    categories = frozen.get('category_totals') or []
    if categories:
        section('Indicator categories', [['Indicator code', 'Category', 'Activities'],
                *[[row['code'], row['label'], row['count']] for row in categories]], [115, 550, 95])
        content.append(Paragraph('One activity may contribute to several indicator categories. '
                                 'Use the overall count for the number of activities.', styles['Normal']))
    if frozen.get('campus_comparison'):
        section('Campus Comparison', [['Campus', 'Activities'],
                *[[r['campus'], r['activity_count']] for r in frozen['campus_comparison']]], [595, 165])
    forms = list(_form_rows(frozen))
    if forms:
        section('Form decisions', [FORM_HEADERS, *forms], [160, 105, 305, 190])
    sources = list(_sources(frozen))
    if sources:
        section('Source reports', [SOURCE_HEADERS, *sources], [100, 72, 122, 58, 204, 72, 132])
    if frozen.get('scope') == 'consolidated' and (sources or categories or frozen.get('campus_comparison')):
        content.append(PageBreak())
    appendix = [['Campus', 'Activity and reference', 'Start (PHT)', 'Category and codes',
                 'Conducted', 'Participated', 'Recorded present', 'Beneficiary encounters']]
    for row in frozen.get('activities') or []:
        appendix.append([row.get('campus') or frozen.get('campus'),
                         display(row.get('title')) + '\n' + display(row.get('reference')),
                         display(row.get('start')).replace('T', ' ', 1),
                         display(row.get('category')) + '\n' + ', '.join(row.get('categories') or []),
                         row.get('conducted'), row.get('participated'), row.get('recorded_present'),
                         row.get('beneficiary_encounters')])
    section('Activity appendix', appendix, [85, 171, 89, 113, 70, 76, 73, 83])
    if len(appendix) == 1:
        content.append(Paragraph('No activity details in this saved version.', styles['Normal']))
    if frozen.get('evidence_index'):
        section('Means of Verification', [['Activity Reference', 'Form', 'Document', 'Version'],
                *[[row.get('activity'), FORM_LABELS.get(row.get('kind'), row.get('kind')),
                   row.get('document'), row.get('version')] for row in frozen['evidence_index']]],
                [165, 165, 355, 75])
    if frozen.get('exclusions'):
        section('Exclusions', [['Activity ID', 'Reason'],
                *[[r.get('activity_id'), r.get('reason')] for r in frozen['exclusions']]], [120, 640])
    output = io.BytesIO()
    build_pdf(SimpleDocTemplate(output, pagesize=landscape(A4), title=display(frozen.get('title')),
                                topMargin=32, bottomMargin=45, leftMargin=30, rightMargin=30), content)
    output.seek(0)
    return output


def _chunks(value):
    # Keep narrative rows within Excel's print height even for multiline answers.
    text = '' if value is None else str(value)
    limit = 360
    while len(text) > limit or text.count('\n') > 12:
        block = ''.join(text.splitlines(keepends=True)[:12])[:limit]
        if len(block) == limit and not block[-1].isspace() and not text[limit].isspace():
            boundary = max(block.rfind(' '), block.rfind('\n'))
            if boundary >= 0:
                block = block[:boundary + 1]
        yield block
        text = text[len(block):]
    yield text


def export_xlsx(frozen):
    from itertools import zip_longest
    from openpyxl import Workbook
    book = Workbook()
    summary = book.active
    summary.title = 'Summary'
    summary.append(['PSU Volunteer Hub', 'Saved report version'])
    labels = {'saved_on': 'Saved on (UTC)', 'endorsed_at': 'Endorsed on (UTC)',
              'attendance_verified': 'Recorded present', 'beneficiary_encounters': 'Beneficiaries reached',
              'overall_count': 'Overall activity count', 'conducted_count': 'Activities conducted',
              'participated_count': 'Activities participated in'}
    for key in ('campus', 'period', 'reference', 'version', 'title', 'status',
                'saved_on', 'endorsed_at', 'calculation_version', 'reported_volunteers', 'attendance_verified',
                'overall_count', 'beneficiary_encounters', 'distinct_person_supported',
                'receipt_reference', 'receipt_at', 'endorsement_reference', 'conducted_count',
                'participated_count', 'evidence_complete'):
        summary.append([labels.get(key, key.replace('_', ' ').capitalize()), frozen.get(key)])
    deadline = frozen.get('deadline')
    summary.append(['Reporting deadline', deadline.get('label') if isinstance(deadline, dict) else deadline])
    summary.append(['Counting basis', 'Individuals may be counted across multiple activities.'])
    summary.append(['Indicator totals', 'An activity can contribute to several categories.'])
    summary.append(['Missing values', 'Blank entries have no recorded value in this version.'])
    summary_headers = {1, summary.max_row + 2}
    summary.append([])
    summary.append(['Indicator code', 'Label', 'Activities'])
    for entry in frozen.get('category_totals', []):
        summary.append([entry['code'], entry['label'], entry['count']])
    summary_headers.add(summary.max_row + 2)
    summary.append([])
    summary.append(['Excluded activity', 'Reason'])
    for row in frozen.get('exclusions', []):
        summary.append([row['activity_id'], row['reason']])
    activities = book.create_sheet('Activities')
    activities.append(['Activity', 'Reference', 'Start (PHT)', 'Category', 'Conducted', 'Participated',
                       'Beneficiary encounters', 'Distinct person supported', 'Campus',
                       'Indicator Codes', 'Recorded Present'])
    for row in frozen.get('activities') or []:
        start = row.get('start')
        if isinstance(start, str) and 'T' in start:
            try:
                parsed = datetime.fromisoformat(start)
                if parsed.tzinfo is None:
                    start = parsed
            except ValueError:
                pass
        activities.append([row.get('title'), row.get('reference'), start, row.get('category'),
                           row.get('conducted'), row.get('participated'), row.get('beneficiary_encounters'),
                           row.get('distinct_person_supported'), row.get('campus', frozen.get('campus')),
                           ', '.join(row.get('categories') or []), row.get('recorded_present')])
    index = book.create_sheet('Means of Verification' if frozen.get('scope') == 'consolidated'
                              else 'Evidence Index')
    index.append(['Activity reference', 'Form', 'Document', 'Version'])
    for row in frozen.get('evidence_index', []):
        index.append([row.get('activity'), FORM_LABELS.get(row.get('kind'), row.get('kind')),
                      row.get('document'), row.get('version')])
    if frozen.get('scope') == 'consolidated':
        comparison = book.create_sheet('Campus Comparison')
        comparison.append(['Campus', 'Activities'])
        for row in frozen.get('campus_comparison', []):
            comparison.append([row['campus'], row['activity_count']])
        indicators = book.create_sheet('Categories')
        indicators.append(['Indicator Code', 'Category', 'Activities'])
        for row in frozen.get('category_totals', []):
            indicators.append([row['code'], row['label'], row['count']])
        exclusions = book.create_sheet('Exclusions')
        exclusions.append(['Activity', 'Reason'])
        for row in frozen.get('exclusions', []):
            exclusions.append([row['activity_id'], row['reason']])
    results = list(_result_rows(frozen))
    if results:
        sheet = book.create_sheet('Reported results')
        sheet.append(RESULT_HEADERS)
        for label, expected, actual in results:
            for part, pair in enumerate(zip_longest(_chunks(expected), _chunks(actual))):
                sheet.append([label + (' (continued)' if part else ''), *pair])
    forms = list(_form_rows(frozen))
    if forms:
        sheet = book.create_sheet('Form decisions')
        sheet.append(FORM_HEADERS)
        for form, decision, reason, name in forms:
            for part, block in enumerate(_chunks(reason)):
                sheet.append([form + (' (continued)' if part else ''), decision, block, name])
    sources = list(_sources(frozen))
    if sources:
        sheet = book.create_sheet('Source reports')
        sheet.append(SOURCE_HEADERS)
        for source in sources:
            sheet.append(source)
    from app.services.report_layout import format_workbook
    format_workbook(book, f"{frozen.get('reference')} v{frozen.get('version')} - {frozen.get('period')}",
                    sections={'Summary': summary_headers})
    output = io.BytesIO()
    book.save(output)
    output.seek(0)
    return output


def export_consolidation_csv(frozen):
    """Export one row per activity from the selected saved package."""
    from app.reports import csv_safe
    columns = ('package_reference', 'package_version', 'campus', 'period',
               'activity_reference', 'activity_title',
               'activity_start', 'category', 'indicator_codes', 'conducted',
               'participated', 'recorded_present', 'beneficiary_encounters',
               'distinct_person_supported', 'package_status', 'saved_on_utc',
               'endorsed_on_utc', 'evidence_forms')
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(columns)
    for activity in frozen.get('activities') or []:
        writer.writerow(map(csv_safe, (frozen.get('reference'), frozen.get('version'),
                         activity.get('campus') or 'Unassigned', frozen.get('period'),
                         activity.get('reference'), activity.get('title'),
                         activity.get('start'), activity.get('category'),
                         ', '.join(activity.get('categories') or []),
                         activity.get('conducted'), activity.get('participated'),
                         activity.get('recorded_present'),
                         activity.get('beneficiary_encounters'),
                         activity.get('distinct_person_supported'), frozen.get('status'),
                         frozen.get('saved_on'), frozen.get('endorsed_at'),
                         ', '.join(FORM_LABELS[k] for k in FORM_KINDS
                                   if k in (activity.get('evidence_versions') or {})))))
    return io.BytesIO(output.getvalue().encode('utf-8-sig'))


def record_export(report, fmt, actor_id=None):
    db.session.add(ReportExport(report_id=report.id, format=fmt,
                                 actor_id=actor_id or current_user.id))
    db.session.commit()


def export_package(frozen):
    """Bundle only the public reporting outputs of this exact saved version."""
    from io import BytesIO
    from zipfile import ZipFile, ZIP_DEFLATED

    stream = BytesIO()
    with ZipFile(stream, 'w', compression=ZIP_DEFLATED) as archive:
        for name, export in (('summary.pdf', export_pdf), ('report.xlsx', export_xlsx),
                             ('activities.csv', export_consolidation_csv)):
            archive.writestr(name, export(frozen).getvalue())
    stream.seek(0)
    return stream


def draft_revision(report):
    """Compare edits within one draft version, including activity classifications."""
    import hashlib
    import json
    values = [report.id, report.version, report.form_statuses, report.expected, report.actual,
              report.exclusions, report.beneficiary_basis, report.activity_ids,
              [(row.id, row.activity_id, row.category, row.conducted, row.participated,
                row.category_codes, row.beneficiary_encounters, row.distinct_person_supported)
               for row in sorted(report.items, key=lambda row: row.id)]]
    reviewed = sorted((row.id, source) for row in report.items
                      if (source := (row.evidence_versions or {}).get('reviewed_terminal')))
    if reviewed:
        values.append(reviewed)
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest()


def recovery_rows(report, owner_id=None):
    from app.models.workspace import FormDraft
    rows = FormDraft.query.filter_by(key=f'report-recovery:{report.id}', campus_id=report.campus_id)
    return rows.filter_by(user_id=owner_id) if owner_id is not None else rows


def recovery_state(report, owner_id, revision):
    row = recovery_rows(report, owner_id).first()
    if row and row.payload.get('revision') == revision:
        return row.payload
    return None


def reporting_years(selected, current, campus_id=None):
    """Include adjacent cycles and years with activity or report records."""
    years = {selected, selected - 1, selected + 1, current - 1, current, current + 1}
    for model, column in ((HubReport, HubReport.year), (Event, db.extract('year', Event.date))):
        query = db.session.query(column).select_from(model)
        if campus_id:
            query = query.filter(model.campus_id == campus_id)
        years.update(value for value, in query.distinct() if value is not None)
    return sorted((int(year) for year in years if 2000 <= year <= 9998), reverse=True)
