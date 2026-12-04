"""Focused checks for Step 3: evidence, reports, frozen exports and OVPREI."""
from datetime import date, datetime
from pathlib import Path

import pytest
from flask import g

from app import create_app
from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.user import User
from app.models.simple_hub import (EvidenceTemplate, HubActivityLink, HubReport,
                                   HubReportItem, ReportExport, DepartmentProposal,
                                   ProposalCall, CallMemorandum, ActivityEvidenceDecision)
from app.services import hub_reports as reports
from app.services import hub_tracking as tracking


@pytest.fixture
def app(tmp_path):
    instance = create_app('testing')
    instance.config['PRIVATE_UPLOAD_FOLDER'] = str(tmp_path)
    instance.config['SERVER_NAME'] = 'localhost'
    with instance.app_context():
        db.create_all()
        campuses = Campus.query.order_by(Campus.id).limit(2).all()
        users = {}
        for key, role, campus_id in (('director', 'director', campuses[0].id),
                                     ('coordinator_a', 'coordinator', campuses[0].id),
                                     ('coordinator_b', 'coordinator', campuses[1].id),
                                     ('volunteer', 'volunteer', campuses[0].id)):
            user = User(name=key, email=f'{key}@test.com', role=role,
                        campus_id=campus_id, sex='male')
            user.set_password('a-strong-password')
            db.session.add(user)
            db.session.flush()
            users[key] = user.id
        folder = Path(instance.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'evidence.pdf').write_bytes(b'%PDF-1.4 sample')
        db.session.commit()
        instance.extra = dict(users=users, campus_a=campuses[0].id, campus_b=campuses[1].id)
        yield instance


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


def make_event(app, title='Quarter activity', campus_id=None):
    event = Event(title=title, description='Completed activity.',
                  date=datetime(2026, 11, 10, 9, 0), end_date=datetime(2026, 11, 11, 17, 0),
                  slots=10, category='Environment',
                  campus_id=campus_id or app.extra['campus_a'], lifecycle_status='approved')
    db.session.add(event)
    db.session.flush()
    db.session.add(Milestone(event_id=event.id, filename='evidence.pdf',
                             upload_path='proposals/evidence.pdf', category='terminal_report',
                             uploaded_by_id=app.extra['users']['coordinator_a']))
    db.session.add(ActivityEvidenceDecision(activity_id=event.id, kind='terminal_report',
        status='required', reason='Completed activity report',
        document={'name': 'evidence.pdf', 'path': 'proposals/evidence.pdf'}))
    registration = Registration(event_id=event.id,
                                user_id=app.extra['users']['volunteer'], status='completed')
    db.session.add(registration)
    db.session.flush()
    db.session.add(Attendance(registration_id=registration.id, event_id=event.id,
                              user_id=app.extra['users']['volunteer'], status='present'))
    db.session.commit()
    return event


def make_report(app, status='draft', events=None, version=1, source=None):
    events = events or [make_event(app)]
    report = HubReport(reference=f'QR-TEST-{version}', version=version, campus_id=app.extra['campus_a'],
        year=2026, quarter=4, scope='quarterly', title='Quarterly report', status=status,
        activity_ids=[event.id for event in events], replaces_id=source.id if source else None,
        expected={'beneficiaries': '120', 'beneficiary_groups': 'Residents',
                  'volunteers': '20', 'services': 'Health outreach', 'outcomes': 'Improved access'},
        actual={'beneficiaries': '135', 'beneficiary_groups': 'Residents',
                'reported_volunteers': '18', 'services': 'Health outreach',
                'outcomes': '135 people served'})
    db.session.add(report)
    db.session.flush()
    for event in events:
        db.session.add(HubReportItem(report_id=report.id, activity_id=event.id,
            category=event.category, conducted=True, participated=False,
            evidence_versions={'terminal_report': {'name': 'evidence.pdf', 'version': 1}}))
    tracking.record_action(report.reference, version, 'report_draft', 'Test setup',
                           actor_id=app.extra['users']['coordinator_a'])
    db.session.commit()
    return report


def test_form_requirement_logic(app):
    with app.app_context():
        assert set(reports.FORM_KINDS) == {'proposal', 'post_evaluation', 'impact_analysis',
                                           'terminal_report', 'client_survey'}
        valid = {'terminal_report': {'status': 'required',
                                     'document': {'name': 'report.pdf', 'path': 'x'}},
                 'client_survey': {'status': 'not_applicable', 'reason': 'No clients surveyed.'}}
        assert reports.validate_form_statuses(valid) == valid
        with pytest.raises(ValueError):
            reports.validate_form_statuses({'proposal': {'status': 'required'}})
        with pytest.raises(ValueError):
            reports.validate_form_statuses({'proposal': {'status': 'not_applicable'}})
        with pytest.raises(ValueError):
            reports.validate_form_statuses({'unknown': {'status': 'required',
                                                        'document': {'name': 'x', 'path': 'y'}}})


def test_photo_only_activity_needs_terminal_decision_or_reasoned_na(app):
    with app.app_context():
        event = make_event(app, 'Photo only')
        Milestone.query.filter_by(event_id=event.id).one().category = 'photo'
        decision = ActivityEvidenceDecision.query.filter_by(
            activity_id=event.id, kind='terminal_report').one()
        db.session.delete(decision)
        db.session.commit()
        assert 'Terminal report applicability not recorded' in reports.evidence_gaps(event.id)
        assert event.id not in {row.id for row in reports.eligible_activities(
            event.campus_id, 2026, 4)}
        db.session.add(ActivityEvidenceDecision(activity_id=event.id,
            kind='terminal_report', status='not_applicable', reason='Photo record is the authorized evidence.'))
        db.session.commit()
        assert reports.evidence_gaps(event.id) == []
        assert event.id in {row.id for row in reports.eligible_activities(
            event.campus_id, 2026, 4)}


def test_expected_actual_separation_and_attendance_distinction(app):
    with app.app_context():
        report = make_report(app)
        frozen = reports.build_frozen(report)
        assert frozen['expected']['beneficiaries'] == '120'
        assert frozen['actual']['reported_volunteers'] == '18'
        assert frozen['reported_volunteers'] == '18'
        assert frozen['attendance_verified'] == 1
        assert 'impact' not in str(frozen['expected']).lower()
        assert 'satisfaction' not in str(frozen['attendance_verified'])


def test_project_report_and_quarter_assignment(app):
    with app.app_context():
        assert reports.quarter_for(date(2026, 11, 26)) == 4
        assert reports.quarter_for(date(2026, 1, 5)) == 1
        first = make_event(app, 'First linked activity')
        second = make_event(app, 'Second linked activity')
        eligible = reports.eligible_activities(app.extra['campus_a'], 2026, 4)
        assert {event.id for event in eligible} >= {first.id, second.id}
        client = login(app.test_client(), app, 'coordinator_a')
        result = client.post('/hub/reports/project/new', data={
            'title': 'Outreach project', 'year': '2026',
            'activity_id': [str(first.id), str(second.id)]})
        assert result.status_code == 302
        report = HubReport.query.filter_by(scope='project').first()
        assert report is not None and len(report.items) == 2


def test_five_working_day_requirement(app):
    with app.app_context():
        # Friday 2026-11-20 plus five weekdays is Friday 2026-11-27.
        assert reports.working_days_after(date(2026, 11, 20), 5) == date(2026, 11, 27)
        memo = CallMemorandum(reference='MEM-X', title='Call', target_campuses=[],
                              document={'name': 'memo.pdf', 'path': 'x'}, status='released')
        call = ProposalCall(reference='CALL-X', campus_id=app.extra['campus_a'],
                            memorandum_id=None, public_token='x', is_open=True)
        db.session.add_all([memo, call])
        db.session.flush()
        proposal = DepartmentProposal(reference='DP-X', call_id=call.id,
            campus_id=app.extra['campus_a'], department_name='Office', proponent='P',
            contact='c', email='a@b.c', receipt_token='r',
            document={'name': 'p.pdf', 'path': 'x'})
        db.session.add(proposal)
        db.session.flush()
        event = Event(title='External engagement', description='With agency',
                      date=datetime(2026, 11, 19, 9, 0), end_date=datetime(2026, 11, 20, 17, 0),
                      slots=10, category='Community', campus_id=app.extra['campus_a'],
                      lifecycle_status='approved')
        db.session.add(event)
        db.session.flush()
        link = HubActivityLink(reference='ACT-X', event_id=event.id, proposal_id=proposal.id,
            proposal_version=1, campus_id=app.extra['campus_a'], is_external_agency=True)
        db.session.add(link)
        db.session.commit()
        client = login(app.test_client(), app, 'coordinator_a')
        response = client.post(f'/hub/activities/{link.id}/external', data={
            'is_external_agency': '1', 'report_deadline_note': 'Five working days after end.'})
        assert response.status_code == 302
        # No university calendar file is supplied, so no due date may be invented.
        assert link.report_due_date is None
        assert not link.presidential_approval_reference


def test_endorsement_freeze_return_revision_and_privacy(app):
    with app.app_context():
        report = make_report(app)
        director = login(app.test_client(), app, 'director')
        assert director.get(f'/hub/reports/{report.id}').status_code == 403
        assert director.get(f'/hub/reports/{report.id}/export/pdf').status_code == 403
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.post(f'/hub/reports/{report.id}/endorse').status_code == 302
        assert report.status == 'endorsed'
        frozen_totals = dict(report.frozen['totals'])
        director = login(director, app, 'director')
        assert director.get(f'/hub/reports/{report.id}', follow_redirects=True).status_code == 200
        item = report.items[0]
        item.category = 'Changed after endorsement'
        db.session.commit()
        assert report.frozen['totals'] == frozen_totals
        assert 'Changed after endorsement' not in str(report.frozen)
        assert director.post(f'/hub/reports/{report.id}/return',
                             data={'note': 'Attach the survey summary'}).status_code == 302
        coordinator = login(coordinator, app, 'coordinator_a')
        assert coordinator.post(f'/hub/reports/{report.id}/revise').status_code == 302
        versions = HubReport.query.filter_by(reference=report.reference).order_by(
            HubReport.version).all()
        assert [row.version for row in versions] == [1, 2]
        assert versions[1].replaces_id == report.id
        assert report.status == 'returned'


def test_endorsement_rechecks_required_documents_and_freezes_endorsed_identity(app):
    with app.app_context():
        report = make_report(app)
        report.form_statuses = {'terminal_report': {'status': 'required', 'reason': 'Campus report'}}
        db.session.commit()
        coordinator = login(app.test_client(), app, 'coordinator_a')
        rejected = coordinator.post(f'/hub/reports/{report.id}/endorse')
        assert rejected.status_code == 409
        assert report.status == 'draft' and not report.frozen

        report.form_statuses = {'terminal_report': {'status': 'required', 'reason': 'Campus report',
            'document': {'name': 'evidence.pdf', 'path': 'evidence.pdf'}}}
        db.session.commit()
        assert coordinator.post(f'/hub/reports/{report.id}/endorse').status_code == 302
        assert report.status == report.frozen['status'] == 'endorsed'
        assert report.frozen['endorsed_at'] == report.endorsed_at.isoformat()
        assert report.frozen['beneficiary_encounters'] is None


def test_quarterly_endorsement_requires_core_results(app):
    with app.app_context():
        report = make_report(app)
        report.actual = {'beneficiaries': '135'}
        db.session.commit()
        coordinator = login(app.test_client(), app, 'coordinator_a')
        response = coordinator.post(f'/hub/reports/{report.id}/endorse')
        assert response.status_code == 409
        assert b'actual results' in response.data.lower()
        assert report.status == 'draft' and not report.frozen


def test_frozen_beneficiary_total_stays_unknown_until_all_items_have_counts(app):
    with app.app_context():
        report = make_report(app, events=[make_event(app, 'First'), make_event(app, 'Second')])
        report.items[0].beneficiary_encounters = 3
        report.items[1].beneficiary_encounters = None
        assert reports.build_frozen(report)['beneficiary_encounters'] is None
        report.items[1].beneficiary_encounters = 0
        assert reports.build_frozen(report)['beneficiary_encounters'] == 3


def test_not_applicable_volunteer_count_is_not_a_consolidated_number(app):
    with app.app_context():
        report = make_report(app, status='endorsed')
        report.actual = {**report.actual, 'reported_volunteers': 'N/A'}
        report.frozen = reports.build_frozen(report)
        db.session.commit()
        package = reports.build_consolidation([report], 2026, 4)
        assert package.frozen['reported_volunteers'] is None


def test_director_exports_frozen_version_and_ovprei(app):
    with app.app_context():
        report = make_report(app, status='endorsed')
        report.frozen = reports.build_frozen(report)
        db.session.commit()
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.get(f'/hub/reports/{report.id}/export/pdf').status_code == 403
        director = login(app.test_client(), app, 'director')
        pdf = director.get(f'/hub/reports/{report.id}/export/pdf')
        xlsx = director.get(f'/hub/reports/{report.id}/export/xlsx')
        assert pdf.status_code == 200 and pdf.mimetype == 'application/pdf'
        assert xlsx.status_code == 200 and xlsx.mimetype.endswith('spreadsheetml.sheet')
        assert ReportExport.query.filter_by(report_id=report.id).count() == 2
        response = director.post(f'/hub/reports/{report.id}/ovprei', data={
            'submission_reference': 'OVPREI-2026-01', 'submitted_at': '2026-11-26'})
        assert response.status_code == 302
        assert report.ovprei_reference == 'OVPREI-2026-01'
        assert report.status == 'submitted'
        assert any(row.action == 'Recorded onward submission to OVPREI'
                   for row in tracking.timeline(report.reference))


def test_unendorsed_evidence_hidden_from_director(app):
    with app.app_context():
        report = make_report(app)
        report.form_statuses = {'terminal_report': {'status': 'required',
            'reason': '', 'document': {'name': 'evidence.pdf', 'path': 'evidence.pdf'}}}
        db.session.commit()
        from app.services import hub_documents as docs
        token = docs.make_token('report_form', report, key='terminal_report')
        director = login(app.test_client(), app, 'director')
        assert director.get(f'/hub/documents/view/{token}').status_code == 403
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.get(f'/hub/documents/view/{token}').status_code == 200
