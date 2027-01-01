"""Shared helper functions for the consolidated Simple Hub tests."""

import io
from datetime import datetime, timedelta
from pathlib import Path

from flask import g

from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.user import User
from app.models.workspace import FormDraft
from app.models.simple_hub import (ActivityEvidenceDecision, DepartmentProposal, HubActivityLink, HubReport,
                                   ProposalCall, ProposalMasterlist)
from app.routes import hub_public
from app.services import hub_reports as reports
from app.services import hub_tracking as tracking
from app.services.activity_workflow import local_now

YEAR = local_now().year


def ended_activity_period(monkeypatch):
    """Allow one full activity day and the midnight attendance cutoff in the reporting year."""
    now = max(local_now(), datetime(YEAR, 1, 3))
    for module in ('app.routes.api_v1_reports', 'app.routes.api_v1_activities',
                   'app.routes.hub_reports', 'app.services.hub_reports',
                   'app.services.activity_workflow', 'app.services.attendance_state'):
        monkeypatch.setattr(module + '.local_now', lambda: now)
    start = max(datetime(YEAR, 1, 1), now - timedelta(days=20))
    return start, start + timedelta(days=1)


def pdf(name='document.pdf'):
    return (io.BytesIO(b'%PDF-1.4 consolidated e2e'), name)


def login(client, app, key=None):
    g.pop('_login_user', None)
    if key is None:
        return client
    user = db.session.get(User, app.extra['users'][key])
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
        session['auth_version'] = user.auth_version
    return client


def anon(app):
    g.pop('_login_user', None)
    hub_public._ATTEMPTS.clear()
    return app.test_client()


def data_for(title='Community outreach', unit_name='New Extension Unit', **extra):
    data = dict(department_name=unit_name, proponent='Juan Dela Cruz', contact='09171234567',
                email='unit@psu.edu', title=title,
                planning_alignment='Supports Extension Agenda priority one',
                proposal=pdf('proposal.pdf'))
    data.update(extra)
    return data


def make_activity(app, proposal, title, start=None, end=None, status='draft'):
    start = start or datetime.utcnow() + timedelta(days=7)
    end = end or start + timedelta(days=1)
    event = Event(title=title, description='Created from a confirmed proposal.', date=start,
                  end_date=end, slots=10, category='Health', campus_id=proposal.campus_id,
                  lifecycle_status=status, created_by_id=app.extra['users']['coordinator_l'])
    db.session.add(event)
    db.session.flush()
    link = HubActivityLink(reference=f'ACT-{proposal.id}-{event.id}', event_id=event.id,
                           proposal_id=proposal.id, proposal_version=proposal.version,
                           campus_id=proposal.campus_id,
                           campus=db.session.get(Campus, proposal.campus_id).name,
                           unit=proposal.department_name, annual_cycle=YEAR,
                           planning_alignment=proposal.planning_alignment)
    db.session.add(link)
    db.session.flush()
    tracking.record_action(link.reference, 1, 'activity_draft', 'Created activity draft',
                           actor_id=app.extra['users']['coordinator_l'])
    db.session.commit()
    return link


def complete_event(app, event, evidence=True, attendance=True, coordinator='coordinator_l'):
    if attendance:
        existing = Registration.query.filter_by(
            event_id=event.id, user_id=app.extra['users']['volunteer']).first()
        if existing is None:
            registration = Registration(event_id=event.id,
                                        user_id=app.extra['users']['volunteer'], status='completed')
            db.session.add(registration)
            db.session.flush()
        else:
            existing.status = 'completed'
            registration = existing
        db.session.add(Attendance(registration_id=registration.id, event_id=event.id,
                                  user_id=app.extra['users']['volunteer'], status='present'))
    if evidence:
        folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
        folder.mkdir(exist_ok=True)
        path = folder / f'terminal-{event.id}.pdf'
        path.write_bytes(pdf()[0].getvalue())
        milestone = Milestone(event_id=event.id, filename='evidence.pdf',
                              upload_path=f'milestones/{path.name}', category='terminal_report',
                              uploaded_by_id=app.extra['users'][coordinator])
        db.session.add(milestone)
        db.session.flush()
        db.session.add(ActivityEvidenceDecision(
            activity_id=event.id, kind='terminal_report', status='required',
            document={'name': milestone.filename, 'milestone_id': milestone.id,
                      'verified_at': local_now().isoformat()},
            decided_by_id=app.extra['users'][coordinator]))
    db.session.commit()
