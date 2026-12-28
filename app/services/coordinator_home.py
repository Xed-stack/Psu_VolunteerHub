"""Campus-scoped next actions and reporting sources for Coordinator Home."""
from datetime import timedelta

from flask import url_for
from sqlalchemy import func

from app.models.event import Event, Registration

from app.models.simple_hub import (
    DepartmentProposal, HubActivityLink, HubReport, ProposalCall,
    ProposalMasterlist,
)
from app.services import hub_reports, hub_tracking
from app.services.activity_workflow import attendance_open, attendance_start, local_now


def attendance_reminders(campus_id, now):
    """Current attendance work, independent of historical reporting filters."""
    reminders = []
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    pending = (Event.query.join(Registration, Registration.event_id == Event.id)
               .filter(Event.campus_id == campus_id, Event.lifecycle_status == 'approved',
                       Event.end_date >= today, Event.end_date > Event.date,
                       Event.date <= now + timedelta(minutes=90),
                       Registration.status != 'cancelled', ~Registration.attendance_record.has())
               .with_entities(Event, func.count(Registration.id))
               .group_by(Event.id).order_by(Event.end_date, Event.id))
    for event, count in pending:
        when = ('Closes at midnight on ' + event.end_date.strftime('%b %d')
                if attendance_open(event, now) else 'Opens ' + attendance_start(event).strftime('%b %d at %I:%M %p'))
        reminders.append(dict(id=event.id, created_at=event.date, active=attendance_open(event, now), title=event.title, missing=count, when=when,
            url=url_for('workspaces.activities', year=event.date.year, record=event.id,
                        detail='attendance', view='react')))
    return reminders


def overview(campus_id, year, quarter):
    now = local_now()
    ready = hub_reports.eligible_activities(campus_id, year, quarter or None, now=now)
    incomplete = hub_reports.incomplete_activities(campus_id, year, quarter or None, now=now)
    reports = hub_reports.current_reports(HubReport.query.filter_by(
        campus_id=campus_id).order_by(HubReport.created_at.desc(), HubReport.id.desc()).all())
    selected_reports = [r for r in reports if r.year == year and
                        (not quarter or r.quarter == quarter)]
    quarterly = [r for r in reports if r.year == year and r.scope == 'quarterly']
    endorsed = [r for r in quarterly if r.status in ('endorsed', 'submitted')]
    queue = []

    def activity_url(event, detail):
        return url_for('workspaces.activities', year=event.date.year,
                       tab='all', record=event.id, detail=detail)

    upcoming = Event.query.filter(Event.campus_id == campus_id,
        Event.lifecycle_status == 'approved', Event.date > now,
        func.extract('year', Event.date) == year)
    if quarter:
        upcoming = upcoming.filter(func.extract('month', Event.date).between(quarter * 3 - 2, quarter * 3))
    event = upcoming.order_by(Event.date, Event.id).first()
    next_activity = dict(title=event.title, date=event.date,
                         url=activity_url(event, 'participants')) if event else None

    def add(record, title, task, status, label, url, note=''):
        queue.append(dict(reference=record.reference, title=title, task=task,
                          created_at=record.created_at,
                          status=status, label=label, url=url, note=note))

    reminders = attendance_reminders(campus_id, now)
    for reminder in reminders:
        queue.append(dict(reference=hub_tracking.reference_for_activity(reminder['id']),
            created_at=reminder['created_at'],
            title=reminder['title'], task=f"Attendance reminder · {reminder['missing']} unmarked",
            status='Attendance open' if reminder['active'] else 'Opening soon',
            label='Record attendance' if reminder['active'] else 'View roster',
            url=reminder['url'], note=reminder['when'] + ' (Philippine time)'))
    pending_ids = {entry['id'] for entry in reminders}
    from app.models.simple_hub import ActivityEvidenceDecision
    decisions = ActivityEvidenceDecision.query.add_entity(Event).join(Event, Event.id == ActivityEvidenceDecision.activity_id).filter(
        Event.campus_id == campus_id, Event.lifecycle_status == 'approved',
        func.extract('year', Event.date) == year, ActivityEvidenceDecision.document.isnot(None))
    for decision, event in decisions:
        doc = decision.document or {}
        if not hub_reports.correction_gaps([decision]):
            continue
        if quarter and (event.date.month - 1) // 3 + 1 != quarter:
            continue
        replace = bool(doc.get('correction_requested_at'))
        queue.append(dict(reference=hub_tracking.reference_for_activity(event.id), title=event.title,
            created_at=decision.created_at,
            task=hub_reports.FORM_LABELS.get(decision.kind, decision.kind),
            status='Correction requested' if replace else 'Replacement uploaded',
            label='Replace file' if replace else 'Review replacement',
            url=url_for('workspaces.activities', year=year, record=event.id,
                        detail='documents', evidence=decision.kind, view='react'),
            note=doc.get('correction_reason') or doc.get('name')))
        pending_ids.add(event.id)
    for row in incomplete:
        event = row['event']
        if event.id in pending_ids:
            continue
        attendance_missing = bool(hub_reports.attendance_gaps(event.id, now))
        queue.append(dict(reference=hub_tracking.reference_for_activity(event.id),
            created_at=event.end_date,
            title=event.title, task='Review locked attendance gap' if attendance_missing else 'Complete activity evidence',
            status='Ended incomplete', label='View attendance gap' if attendance_missing else 'Complete evidence',
            url=activity_url(event, 'attendance' if attendance_missing else 'documents'),
            note='; '.join(row['reasons'][:3]) +
                 (f"; {len(row['reasons']) - 3} more gaps" if len(row['reasons']) > 3 else '')))

    activity_links = HubActivityLink.query.filter_by(campus_id=campus_id).all()
    for link in activity_links:
        event = link.event
        if (event and event.date.year == year and event.lifecycle_status == 'draft'
                and (not quarter or (event.date.month - 1) // 3 + 1 == quarter)):
            add(link, event.title, 'Review activity details and publication requirements',
                'Activity draft', 'Review activity', activity_url(event, 'summary'))

    proposals = DepartmentProposal.query.join(ProposalCall).filter(
        DepartmentProposal.campus_id == campus_id, hub_tracking.call_cycle() == year).all()
    replaced = {p.replaces_id for p in proposals if p.replaces_id}
    masters = ProposalMasterlist.query.join(ProposalCall).filter(
        ProposalMasterlist.campus_id == campus_id, hub_tracking.call_cycle() == year).all()
    replaced_masters = {m.replaces_id for m in masters if m.replaces_id}
    current_masters = [m for m in masters if m.id not in replaced_masters]
    included = {item.proposal_id for m in current_masters for item in m.items}
    linked = {row.proposal_id for row in activity_links}
    from app.services.hub_activity import posting_drafts, posting_key
    drafts = posting_drafts()
    for m in current_masters:
        if m.status in ('draft', 'returned'):
            add(m, 'Campus proposal masterlist', 'Respond to the Director and revise the masterlist' if m.status == 'returned'
                else 'Review proposals and prepare the masterlist',
                'Returned by Director' if m.status == 'returned' else 'Draft',
                'Fix masterlist' if m.status == 'returned' else 'Prepare masterlist',
                url_for('workspaces.annual', year=year, tab='masterlist', record=m.id),
                m.return_note or f'{year} annual cycle')
    for p in proposals:
        if p.id in replaced:
            continue
        if p.status == 'submitted':
            add(p, p.title or p.department_name, 'View the proposal PDF, then accept or return it',
                'Coordinator review', 'Review proposal',
                url_for('workspaces.annual', year=year, tab='submissions', record=p.id), f'{year} annual cycle')
        elif p.status == 'accepted' and p.id not in included:
            add(p, p.title or p.department_name, 'Include the accepted proposal in a campus masterlist',
                'Accepted', 'Prepare masterlist', url_for('workspaces.annual', year=year, tab='masterlist'),
                f'{year} annual cycle')
        elif p.status == 'confirmed' and p.id not in linked:
            add(p, p.title or p.department_name, 'Prepare the confirmed activity for posting',
                'Confirmed', 'Resume saved form' if posting_key(p) in drafts else 'Prepare Activity',
                url_for('workspaces.activities', year=year, compose=p.id, view='react'),
                f'{year} annual cycle')
    for report in selected_reports:
        if report.status in ('draft', 'returned'):
            returned = report.status == 'returned'
            revised = bool(report.replaces_id)
            add(report, report.title,
                'Create a private revised draft' if returned else 'Review activities, evidence and results before endorsement',
                'Returned for correction' if returned else 'Correction draft' if revised else 'Draft',
                'Start correction' if returned else 'Open correction draft' if revised else 'Review report',
                url_for('workspaces.reports', year=year, quarter=report.quarter or 0, record=report.id),
                report.return_reason or 'Readiness is checked in the report workspace.')
            if returned:
                queue[-1]['revise_url'] = url_for('hub_reports.revise', report_id=report.id)

    existing_quarters = {report.quarter for report in quarterly}
    for period in range(1, 5):
        if period in existing_quarters:
            continue
        count = sum((event.date.month - 1) // 3 + 1 == period for event in ready)
        if count:
            queue.append(dict(reference=f'Q{period} {year}', title='Quarterly accomplishment report',
                created_at=max(event.end_date for event in ready if (event.date.month - 1) // 3 + 1 == period),
                task='Create a private draft', status='Ready to draft',
                note=f'{count} eligible ' + ('activity' if count == 1 else 'activities'),
                label=f'Create Q{period} draft', quarter=period,
                create_url=url_for('hub_reports.quarterly_new')))
    sources = []
    for event in ready:
        included_in = [r for r in selected_reports if any(
            item.activity_id == event.id for item in r.items)
            and event.id not in hub_reports.excluded_ids(r)]
        sources.append(dict(title=event.title, reference=hub_tracking.reference_for_activity(event.id),
            url=activity_url(event, 'documents'), reports=included_in))
    priority = {'Attendance open': 0, 'Correction requested': 1, 'Returned by Director': 1,
                'Returned for correction': 1, 'Correction draft': 1, 'Replacement uploaded': 1,
                'Opening soon': 2, 'Coordinator review': 3}
    queue.sort(key=lambda item: priority.get(item['status'], 4))
    return dict(next_activity=next_activity, queue=queue, sources=sources, incomplete=incomplete,
                endorsed_quarters=len({r.quarter for r in endorsed}),
                historical=[r for r in endorsed if quarter and r.quarter != quarter],
                has_endorsed=any(r.status in ('endorsed', 'submitted') for r in selected_reports),
                activity_url=activity_url)
