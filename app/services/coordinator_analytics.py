"""Authorized records behind Coordinator analytics; live and frozen sources stay separate."""
from datetime import datetime
from flask import url_for
from app.models import db
from app.models.event import Attendance, Event, Registration
from app.services import hub_reports, hub_tracking
from app.services import hub_analytics
from app.services.activity_workflow import local_now


def records(filters, campus, proposals, ended, attendance_total):
    def activity(row, note, measured, section='documents'):
        return dict(reference=hub_tracking.reference_for_activity(row.id), title=row.title,
                    period=f'{row.date.year} Q{(row.date.month - 1) // 3 + 1}',
                    status=note, value=measured,
                    url=url_for('workspaces.activities', year=row.date.year, record=row.id,
                                detail=section, view='react'))

    versions = sorted(hub_analytics._current_reports(filters, campus),
                      key=lambda row: (row.endorsed_at or datetime.min, row.id), reverse=True)
    frozen = []
    seen = set()
    for report in versions:
        saved = report.frozen or {}
        if not saved:
            continue
        contribution = saved.get('attendance_verified') if len(versions) == 1 else 0
        if len(versions) > 1:
            for item in saved.get('activities') or []:
                identity = str(item.get('activity_id') or item.get('reference'))
                if identity in seen:
                    continue
                seen.add(identity)
                number = hub_analytics._numeric(item.get('recorded_present'))
                if number is None:
                    contribution = None
                elif contribution is not None:
                    contribution += number
        frozen.append(dict(reference=report.reference, title=report.title,
            version=report.version, period=f'{report.year} Q{report.quarter}' if report.quarter else str(report.year),
            status=report.status.title(), value=saved.get('attendance_verified'),
            contribution=contribution if attendance_total is not None else None,
            url=url_for('workspaces.reports', tab='reports', year=report.year,
                        quarter=report.quarter or 0, record=report.id, view='react')))

    decided = []
    confirmed = []
    for proposal in proposals:
        row = dict(reference=proposal.reference, title=proposal.title,
            period=f'{filters["year"]} annual proposal cycle', status=proposal.status.title(),
            version=proposal.version, value=None,
            url=url_for('workspaces.annual', tab='submissions', year=filters['year'], record=proposal.id))
        if proposal.decided_at and proposal.submitted_at:
            decided.append(dict(row, value=(proposal.decided_at - proposal.submitted_at).days))
        confirmed.append(row)

    evidence = []
    for event in ended:
        gaps = hub_reports.attendance_gaps(event.id) + hub_reports.evidence_gaps(event.id)
        description = '; '.join(str(gap) for gap in gaps)
        for kind, label in hub_reports.FORM_LABELS.items():
            description = description.replace(kind, label)
        evidence.append(activity(event, description if gaps else 'Applicable attendance and evidence requirements satisfied',
                                 'Incomplete' if gaps else 'Report ready',
                                 'attendance' if hub_reports.attendance_gaps(event.id) else 'documents'))

    query = Event.query.filter_by(campus_id=campus).filter(
        Event.date >= datetime.combine(filters['start'], datetime.min.time()),
        Event.date <= datetime.combine(filters['end'], datetime.max.time()))
    if filters.get('category'):
        query = query.filter_by(category=filters['category'])
    context = []
    for event in query.order_by(Event.date.desc(), Event.id.desc()).all():
        present = db.session.query(Attendance.id).join(Registration,
            Attendance.registration_id == Registration.id).filter(
                Attendance.event_id == event.id, Attendance.status == 'present',
                Registration.status != 'cancelled').count()
        state = event.lifecycle_status.replace('_', ' ').title()
        if event.lifecycle_status == 'approved':
            if event.end_date and event.end_date <= local_now():
                state = 'Ended · Incomplete' if hub_reports.attendance_gaps(event.id) or hub_reports.evidence_gaps(event.id) else 'Report ready'
            else:
                state = 'Published · Upcoming' if event.date > local_now() else 'Published · Ongoing'
        context.append(activity(event, state, present, 'attendance'))
    return dict(attendance=dict(reports=frozen, live=context),
                processing=dict(records=decided), confirmed=dict(records=confirmed),
                completeness=dict(records=evidence))
