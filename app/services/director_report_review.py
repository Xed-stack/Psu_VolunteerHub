"""Director review presentation. Frozen figures never fall back to live totals."""
from flask import url_for

from app.models import db
from app.models.event import Attendance, Campus, Event, Registration
from app.models.simple_hub import ConsolidatedReport, HubReport
from app.services import hub_reports, hub_tracking


def queue(year, quarter, campus_id=None):
    query = HubReport.query.filter_by(year=year, status='endorsed')
    if quarter:
        query = query.filter_by(quarter=quarter)
    if campus_id:
        query = query.filter_by(campus_id=campus_id)
    # Package membership is recorded separately; opening a review does not mark it reviewed.
    from app.services import consolidation_workspace
    packages = [pack for pack in ConsolidatedReport.query.filter_by(status='endorsed').all()
                if not consolidation_workspace.historical(pack)]
    included = {report_id for pack in packages for report_id in pack.selected_report_ids or []}
    source_keys = {(source.get('reference'), source.get('version')) for pack in packages
                   for source in (pack.frozen or {}).get('sources') or []}
    rows = hub_reports.current_reports(query.order_by(HubReport.id).all())
    return [dict(id=row.id, reference=row.reference, version=row.version,
                 campus=row.frozen.get('campus') or 'Campus not recorded', quarter=row.quarter)
            for row in rows if row.frozen and row.id not in included
            and (row.reference, row.version) not in source_keys]


def _decision(entry):
    labels = {'report_endorsed': 'Campus version endorsed by Coordinator',
              'report_returned': 'Returned for correction by Director',
              'report_superseded': 'Replaced by a revised version',
              'report_submitted': 'Onward submission recorded'}
    return dict(id=entry.id, version=entry.version, action=entry.stage,
                label=labels.get(entry.stage, entry.action),
                actor=entry.actor_label, reason=entry.reason,
                note=entry.action, recorded_at=entry.created_at.isoformat() if entry.created_at else None)


def _revision_changes(report):
    if not report.replaces_id:
        return None
    old = HubReport.query.filter_by(id=report.replaces_id, reference=report.reference,
                                   campus_id=report.campus_id).first()
    if not old or not old.frozen or not report.frozen:
        return None

    def fields(snapshot):
        for section in ('expected', 'actual'):
            for key, value in (snapshot.get(section) or {}).items():
                yield f"{section.title()} · {key.replace('_', ' ')}", value
        for key, form in (snapshot.get('form_statuses') or {}).items():
            label = hub_reports.FORM_LABELS.get(key, key)
            yield f'Form · {label}', [form.get('status'), form.get('reason'), (form.get('document') or {}).get('name')]
        for entry in snapshot.get('exclusions') or []:
            yield f"Excluded activity {entry.get('activity_id')}", entry.get('reason')
        for entry in snapshot.get('activities') or []:
            label = entry.get('reference') or str(entry.get('activity_id'))
            for key in ('title', 'start', 'category', 'categories', 'conducted', 'participated',
                        'beneficiary_encounters', 'recorded_present', 'distinct_person_supported'):
                yield f"{label} · {key.replace('_', ' ')}", entry.get(key)
            for kind, file in (entry.get('evidence_versions') or {}).items():
                yield f"{label} · {hub_reports.FORM_LABELS.get(kind, kind)}", [file.get('name'), file.get('version')]

    def show(value):
        if isinstance(value, list):
            return ' · '.join(str(item) for item in value if item is not None and item != '') or 'None'
        if isinstance(value, bool):
            return 'Yes' if value else 'No'
        return 'None' if value is None or value == '' else str(value)

    before, after = dict(fields(old.frozen)), dict(fields(report.frozen))
    return dict(version=old.version, rows=[
        dict(label=key, before=show(before.get(key)), after=show(after.get(key)))
        for key in sorted(before.keys() | after.keys()) if before.get(key) != after.get(key)])


def describe(report, can_return=False):
    saved = report.frozen or {}
    findings, checks, activities = [], [], []
    # Only saved deficiencies are findings on the frozen version. Live gaps are context.
    if saved.get('evidence_complete') is False:
        findings.append(dict(label='This version recorded incomplete activity evidence at endorsement.',
                             remark='Complete the missing activity evidence and resubmit the report.',
                             href='#review-evidence', link_label='Inspect frozen evidence'))
    forms = saved.get('form_statuses') or {}
    for kind, value in forms.items():
        if not isinstance(value, dict):
            continue
        label = hub_reports.FORM_LABELS.get(kind, kind.replace('_', ' ').capitalize())
        if value.get('status') == 'required' and not value.get('document'):
            findings.append(dict(label=f'{label}: required document was not recorded in this frozen version.',
                                 remark=f'Attach the required {label} document.',
                                 href='#review-report-forms', link_label='Inspect frozen report forms'))
        elif value.get('status') == 'not_applicable' and not (value.get('reason') or '').strip():
            findings.append(dict(label=f'{label}: no Not applicable reason was saved.',
                                 remark=f'Explain why {label} is not applicable.',
                                 href='#review-report-forms', link_label='Inspect frozen report forms'))
    if saved.get('evidence_complete') is True:
        checks.append(dict(label='Applicable activity evidence was recorded as complete at endorsement.',
                           href='#review-evidence', link_label='Inspect frozen evidence'))
    if not saved:
        findings.append(dict(label='No frozen report snapshot is available.', href='#review-results',
                             link_label='View saved results'))
    for item in saved.get('activities') or []:
        activity_id = item.get('activity_id')
        event = db.session.get(Event, activity_id) if activity_id else None
        live_allowed = event is not None and event.campus_id == report.campus_id
        current = None
        if live_allowed:
            current = dict(
                roster=Registration.query.filter_by(event_id=activity_id).filter(Registration.status != 'cancelled').count(),
                present=Attendance.query.filter_by(event_id=activity_id, status='present').count(),
                unrecorded=len(hub_reports.attendance_gaps(activity_id)),
                evidence_gaps=[_human_gap(gap) for gap in hub_reports.evidence_gaps(activity_id)])
        evidence = item.get('evidence_versions') or {}
        evidence_rows = [dict(kind=kind, label=hub_reports.FORM_LABELS.get(kind, kind.replace('_', ' ').capitalize()),
                              name=value.get('name'), version=value.get('version'))
                         for kind, value in evidence.items() if isinstance(value, dict)]
        activities.append(dict(id=activity_id, reference=item.get('reference'), title=item.get('title'),
            unit=item.get('unit'), recorded_present=item.get('recorded_present'),
            beneficiary_encounters=item.get('beneficiary_encounters'), evidence=evidence_rows,
            current=current,
            activity_url=(url_for('workspaces.activities', year=event.date.year, record=activity_id,
                                  detail='documents', view='react') if live_allowed else None),
            attendance_url=(url_for('workspaces.activities', year=event.date.year, record=activity_id,
                                    detail='attendance', view='react') if live_allowed else None)))
    if activities:
        checks.append(dict(label=f'{len(activities)} activity references are preserved in this frozen version.',
                           href='#review-evidence', link_label='View frozen activity references'))
    try:
        hub_reports.validate_consolidation_sources([report])
        source_error = None
    except ValueError as exc:
        source_error = str(exc)
    entries = hub_tracking.timeline(report.reference)
    history = [_decision(entry) for entry in reversed(entries)
               if entry.stage in ('report_endorsed', 'report_returned', 'report_superseded', 'report_submitted')]
    returned = next((row for row in history if row['version'] == report.version and row['action'] == 'report_returned'), None)
    campus = db.session.get(Campus, report.campus_id)
    deadline = saved.get('deadline') or {}
    return dict(id=report.id, reference=report.reference, version=report.version,
        title=saved.get('title') or report.title, campus=saved.get('campus') or (campus.name if campus else 'Not recorded'),
        year=report.year, quarter=report.quarter, scope=report.scope, status=report.status,
        endorsed_on=report.endorsed_at.isoformat() if report.endorsed_at else saved.get('endorsed_at'),
        endorsed_by=next((row['actor'] for row in history if row['version'] == report.version and row['action'] == 'report_endorsed'), None),
        deadline=dict(label=deadline.get('label'), reference=deadline.get('reference')),
        findings=findings, checks=checks, history=history, activities=activities,
        revision=_revision_changes(report),
        can_consolidate=not source_error and not findings,
        consolidation_note=source_error,
        return_url=url_for('hub_reports.return_report', report_id=report.id) if can_return and report.status == 'endorsed' else None,
        return_reason=report.return_reason, decision=returned,
        forms=[dict(kind=kind, label=hub_reports.FORM_LABELS.get(kind, kind),
                    status=value.get('status'), reason=value.get('reason'), uploaded=bool(value.get('document')))
               for kind, value in forms.items() if isinstance(value, dict)],
        results={key: saved.get(key) for key in ('overall_count', 'conducted_count', 'attendance_verified',
                                                'beneficiary_encounters', 'partner_agencies')},
        actual=saved.get('actual') or {}, expected=saved.get('expected') or {},
        export_urls=dict(pdf=url_for('hub_reports.export', report_id=report.id, format='pdf'),
                         xlsx=url_for('hub_reports.export', report_id=report.id, format='xlsx'))
                    if report.status in ('endorsed', 'submitted', 'superseded') else {})


def _human_gap(gap):
    for kind, label in hub_reports.FORM_LABELS.items():
        gap = gap.replace(kind, label)
    return gap
