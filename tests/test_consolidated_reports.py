"""Focused Phase A checks for public submission and consolidated reports.

Uses only freshly created in-memory SQLite databases. No configured, preview,
production or throwaway on-disk database is opened here.
"""
import io
import csv
import itertools
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from flask import g

from app import create_app
from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.user import User
from app.models.simple_hub import (ActivityEvidenceDecision, CallMemorandum, ConsolidatedReport, DepartmentProposal,
                                   HubActivityLink, HubReport, HubReportItem, ImplementingUnit,
                                   OvpreiReceipt, ProposalCall, UniversityCalendar)
from app.services import hub_reports as reports
from app.services import hub_tracking as tracking
from app.services import hub_categories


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


def anon(app, ip='10.1.1.1'):
    """Clear shared login cache and submit limiter so cases stay independent."""
    from app.routes import hub_public
    g.pop('_login_user', None)
    hub_public._ATTEMPTS.clear()
    return app.test_client()


def pdf(name='proposal.pdf'):
    return (io.BytesIO(b'%PDF-1.4 sample'), name)


def test_consolidation_onward_workflow_is_closed_and_history_is_readable(app):
    with app.app_context():
        package = ConsolidatedReport(reference='CR-WORKFLOW', version=1, year=2026,
            quarter=4, status='draft', selected_report_ids=[],
            frozen={'overall_count': 3, 'sources': [], 'activities': [],
                    'onward_submission': {'reference': 'OLD-SUB', 'date': '2026-11-01'},
                    'package_receipt': {'reference': 'OLD-RECEIPT', 'date': '2026-11-02'}})
        db.session.add(package)
        db.session.commit()
        client = login(app.test_client(), app, 'director')
        url = f'/hub/reports/consolidation/{package.id}/workflow'
        submission = dict(action='submission', submission_reference='TX-2026-01', submitted_at='2026-12-01')
        assert client.post(url, data=submission).status_code == 410
        package.status = 'endorsed'
        db.session.commit()
        assert client.post(url, data=dict(action='receipt', receipt_reference='R-1', received_at='2026-12-02')).status_code == 410
        assert client.post(url, data={'action': 'review'}).status_code == 410
        db.session.refresh(package)
        assert package.frozen['package_receipt']['reference'] == 'OLD-RECEIPT'
        payload = client.get(f'/api/v1/workspaces/reports?year=2026&quarter=4&consolidation_id={package.id}').get_json()['selected_consolidation']
        assert payload['frozen']['onward_submission']['reference'] == 'OLD-SUB'
        assert payload['workflow_url'] is None
        assert payload['csv_url']
        client = login(app.test_client(), app, 'coordinator_a')
        assert client.post(url, data=submission).status_code == 403
        assert client.get(payload['csv_url']).status_code == 403


def test_consolidation_csv_uses_selected_frozen_activities(app):
    with app.app_context():
        package = ConsolidatedReport(reference='CR-CSV', version=2, year=2026,
            quarter=4, status='endorsed', selected_report_ids=[], frozen={
                'reference': 'CR-CSV', 'version': 2, 'period': '2026 Q4', 'activities': [
                    {'campus': 'Campus A', 'reference': 'A-1', 'title': 'Outreach',
                     'start': '2026-10-01T09:00:00', 'category': 'Service',
                     'categories': ['69-1'], 'conducted': True, 'participated': True,
                     'recorded_present': 12, 'beneficiary_encounters': 25},
                    {'campus': 'Campus B', 'reference': 'B-2', 'title': '=SUM(1,1)',
                     'start': '2026-11-02T09:00:00', 'category': 'Training',
                     'categories': [], 'conducted': True, 'participated': False,
                     'recorded_present': 4, 'beneficiary_encounters': 9}]})
        db.session.add(package)
        db.session.commit()
        director = login(app.test_client(), app, 'director')
        response = director.get(f'/hub/reports/consolidation/{package.id}/export/csv')
        assert response.status_code == 200
        rows = list(csv.DictReader(io.StringIO(response.data.decode('utf-8-sig'))))
        assert len(rows) == 2
        assert [(row['campus'], row['activity_reference'], row['period']) for row in rows] == [
            ('Campus A', 'A-1', '2026 Q4'), ('Campus B', 'B-2', '2026 Q4')]
        assert rows[0]['recorded_present'] == '12'
        assert rows[0]['package_reference'] == 'CR-CSV' and rows[0]['package_version'] == '2'
        assert rows[1]['activity_title'] == "'=SUM(1,1)"


def make_call(app, campus_id=None):
    memo = CallMemorandum(reference='MEM-CON-0001', title='Extension Agenda call',
                          target_campuses=[], document={'name': 'memo.pdf', 'path': 'x'},
                          status='released', year=2026)
    call = ProposalCall(reference='CALL-CON-0001', memorandum_id=memo.id,
                        campus_id=campus_id or app.extra['campus_a'],
                        opens_at=datetime.utcnow() - timedelta(days=1),
                        deadline_at=datetime.utcnow() + timedelta(days=2),
                        public_token='consolidated-token', is_open=True, year=2026)
    db.session.add_all([memo, call])
    db.session.flush()
    return call


def test_quarterly_draft_can_include_only_ready_campus_activities(app):
    with app.app_context():
        report = make_report(app)
        original_id = report.activity_ids[0]
        report.exclusions = [{'activity_id': original_id, 'reason': 'Outside the reported scope'}]
        ready = make_event(app, title='Later completed activity')
        terminal = ActivityEvidenceDecision.query.filter_by(
            activity_id=ready.id, kind='terminal_report').one()
        terminal.document = dict(terminal.document, name='latest-terminal.pdf', version=2)
        other = make_event(app, campus_id=app.extra['campus_b'])
        incomplete = make_event(app, title='Evidence pending', evidence=False)
        db.session.commit()
        client = login(app.test_client(), app, 'coordinator_a')
        url = f'/hub/reports/{report.id}/include-activities'
        assert client.post(url, data={'activity_id': [other.id]}).status_code == 409
        assert client.post(url, data={'activity_id': [incomplete.id]}).status_code == 409
        assert client.post(url, data={'activity_id': [ready.id]}).status_code == 302
        assert client.post(url, data={'activity_id': [ready.id]}).status_code == 302
        assert HubReportItem.query.filter_by(report_id=report.id, activity_id=ready.id).count() == 1
        added = HubReportItem.query.filter_by(report_id=report.id, activity_id=ready.id).one()
        assert added.evidence_versions['terminal_report']['name'] == 'latest-terminal.pdf'
        assert added.evidence_versions['terminal_report']['version'] == 2
        assert report.exclusions == [{'activity_id': original_id, 'reason': 'Outside the reported scope'}]
        assert report.actual['reported_volunteers'] == '18'
        payload = client.get(f'/api/v1/workspaces/reports?year=2026&quarter=1&record={report.id}').get_json()
        assert payload['quarter'] == 1 and payload['selected']['quarter'] == 4
        assert payload['selected']['item_count'] == 1
        assert all(item['id'] != ready.id for item in payload['selected']['eligible_activities'])
        report.status = 'endorsed'
        db.session.commit()
        assert client.post(url, data={'activity_id': [ready.id]}).status_code == 409
        client = login(app.test_client(), app, 'coordinator_b')
        assert client.post(url, data={'activity_id': [ready.id]}).status_code == 403


@pytest.mark.parametrize('activation', [None, '2026-11-12T00:00:00+08:00'])
def test_home_readiness_matches_report_checks(app, activation):
    app.config['ATTENDANCE_DEFAULTS_EFFECTIVE_FROM'] = activation
    now = datetime(2026, 11, 14)
    campus = app.extra['campus_a']
    complete = make_event(app)
    unmarked = make_event(app, attendance=False)
    missing = make_event(app, evidence=False)
    unverified = make_event(app)
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=unverified.id).one()
    decision.document = dict(decision.document, verified_at=None)
    make_event(app, campus_id=app.extra['campus_b'])
    db.session.commit()

    ready, incomplete = reports.activity_readiness(campus, 2026, 4, now)
    assert ready == reports.eligible_activities(campus, 2026, 4, now)
    assert ready == ([complete] if activation else [complete, unmarked])
    assert [row['event'] for row in incomplete] == (
        [unmarked, missing, unverified] if activation else [missing, unverified])
    for row in incomplete:
        event_id = row['event'].id
        attendance = reports.attendance_gaps(event_id, now)
        assert row['attendance_missing'] == bool(attendance)
        assert row['reasons'] == attendance + reports.evidence_gaps(event_id)
        assert row['reference'] == tracking.reference_for_activity(event_id)


def make_event(app, title='Activity', campus_id=None, attendance=True, evidence=True):
    event = Event(title=title, description='Completed activity',
                  date=datetime(2026, 11, 10, 9, 0), end_date=datetime(2026, 11, 11, 17, 0),
                  slots=10, category='Environment',
                  campus_id=campus_id or app.extra['campus_a'], lifecycle_status='approved')
    db.session.add(event)
    db.session.flush()
    if evidence:
        folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
        folder.mkdir(exist_ok=True)
        (folder / 'evidence.pdf').write_bytes(b'%PDF-1.4 sample')
        milestone = Milestone(event_id=event.id, filename='evidence.pdf',
                              upload_path='milestones/evidence.pdf', category='terminal_report',
                              uploaded_by_id=app.extra['users']['coordinator_a'])
        db.session.add(milestone)
        db.session.flush()
        db.session.add(ActivityEvidenceDecision(activity_id=event.id,
            kind='terminal_report', status='required',
            document={'name': milestone.filename, 'milestone_id': milestone.id, 'verified_at': datetime.utcnow().isoformat()}))
    registration = Registration(event_id=event.id,
                                user_id=app.extra['users']['volunteer'], status='completed')
    db.session.add(registration)
    db.session.flush()
    if attendance:
        db.session.add(Attendance(registration_id=registration.id, event_id=event.id,
                                  user_id=app.extra['users']['volunteer'], status='present'))
    db.session.commit()
    return event


_REPORT_SEQ = itertools.count(1)


def make_report(app, status='draft', events=None, campus_id=None, version=1, source=None):
    events = events or [make_event(app)]
    campus_id = campus_id or app.extra['campus_a']
    report = HubReport(reference=f'QR-CON-{next(_REPORT_SEQ):04d}-v{version}', version=version,
                       campus_id=campus_id, year=2026, quarter=4, scope='quarterly',
                       title='Quarterly report', status=status,
                       activity_ids=[event.id for event in events],
                       replaces_id=source.id if source else None,
                       expected={'beneficiaries': '120', 'beneficiary_groups': 'Residents',
                                 'volunteers': '20', 'services': 'Outreach', 'outcomes': 'Improved access'},
                       actual={'beneficiaries': '135', 'beneficiary_groups': 'Residents',
                               'reported_volunteers': '18', 'services': 'Outreach',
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
    if status == 'endorsed':
        report.frozen = reports.build_frozen(report)
        db.session.commit()
    return report


def _base_data(title='Community health project'):
    return dict(department_name='Office A', proponent='Juan', contact='123',
                email='a@psu.edu', title=title,
                planning_alignment='Supports lifelong learning', proposal=pdf())


def test_public_form_captures_planning_and_ignores_scope_overrides(app):
    with app.app_context():
        call = make_call(app)
        client = anon(app, '10.1.1.2')
        page = client.get(f'/public/proposals/{call.public_token}')
        assert page.status_code == 200
        text = page.get_data(as_text=True)
        assert 'name="unit_id"' in text and 'name="proposal"' in text
        assert 'name="campus_id"' not in text and 'name="year"' not in text
        data = _base_data()
        data.update(raw_unit_name='New Unit', college='College of Arts',
                    campus_id=str(app.extra['campus_b']), year='2099')
        result = client.post(f'/public/proposals/{call.public_token}', data=data,
                             content_type='multipart/form-data')
        assert result.status_code == 200
        assert 'Submission Received' in result.get_data(as_text=True)
        proposal = DepartmentProposal.query.filter_by(call_id=call.id).first()
        assert proposal.title == 'Community health project'
        assert proposal.planning_alignment == 'Supports lifelong learning'
        assert proposal.campus_id == app.extra['campus_a']
        assert proposal.raw_unit_name == 'New Unit'
        assert proposal.uncatalogued is True and proposal.unit_verified is False
        assert ImplementingUnit.query.count() == 0


def test_public_catalogued_unit_stays_unverified(app):
    with app.app_context():
        call = make_call(app)
        unit = ImplementingUnit(campus_id=app.extra['campus_a'], kind='college',
                                name='College of Arts', is_verified=True)
        db.session.add(unit)
        db.session.commit()
        data = _base_data()
        data.update(unit_id=str(unit.id), raw_unit_name='Should be ignored')
        client = anon(app, '10.1.1.3')
        result = client.post(f'/public/proposals/{call.public_token}', data=data,
                             content_type='multipart/form-data')
        assert result.status_code == 200
        proposal = DepartmentProposal.query.filter_by(call_id=call.id).first()
        assert proposal.unit_id == unit.id
        assert proposal.uncatalogued is False and proposal.unit_verified is False
        assert proposal.raw_unit_name is None
        assert ImplementingUnit.query.count() == 1


def test_public_revision_closed_and_receipt_states(app, monkeypatch):
    now = datetime(2026, 12, 10, 12)
    monkeypatch.setattr('app.routes.simple_hub.local_now', lambda: now)
    monkeypatch.setattr('app.services.activity_workflow.local_now', lambda: now)
    with app.app_context():
        call = make_call(app)
        client = anon(app, '10.1.1.4')
        client.post(f'/public/proposals/{call.public_token}', data=_base_data(),
                    content_type='multipart/form-data')
        proposal = DepartmentProposal.query.filter_by(call_id=call.id).first()
        status_url = f'/public/proposals/status/{proposal.receipt_token}'
        assert client.get(status_url).status_code == 200
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.post(f'/hub/proposals/{proposal.id}/return', data={
            'note': 'Revise the budget page; no new PDF is required',
            'needs_new_pdf': 'no', 'return_deadline': '2026-12-20'}).status_code == 302
        client = anon(app, '10.1.1.5')
        page = client.get(status_url)
        assert 'Submit a Revision' in page.get_data(as_text=True)
        revised = client.post(status_url + '/revise', data=_base_data('Revised title'),
                              content_type='multipart/form-data')
        assert revised.status_code == 302
        versions = DepartmentProposal.query.filter_by(
            receipt_token=proposal.receipt_token).order_by(DepartmentProposal.version).all()
        assert [row.version for row in versions] == [1, 2]
        assert versions[1].title == 'Revised title'
        call.is_open = False
        db.session.commit()
        assert client.get(status_url + '/revise').status_code == 410
        assert 'Submission Unavailable' in client.get(status_url + '/revise').get_data(as_text=True)


def test_report_evidence_applicability_requires_reason_and_no_scores(app):
    with app.app_context():
        report = make_report(app)
        client = login(app.test_client(), app, 'coordinator_a')
        url = f'/hub/reports/{report.id}/forms'
        bad = client.post(url, data={'forms.terminal_report.status': 'required',
                                     'forms.terminal_report.document': pdf()},
                          content_type='multipart/form-data')
        assert bad.status_code == 400
        scored = client.post(url, data={'forms.terminal_report.status': '0.75',
                                        'forms.terminal_report.reason': 'Score',
                                        'forms.terminal_report.document': pdf()},
                             content_type='multipart/form-data')
        assert scored.status_code == 400
        good = client.post(url, data={'forms.terminal_report.status': 'required',
                                      'forms.terminal_report.reason': 'Submitted for this activity',
                                      'forms.terminal_report.document': pdf()},
                           content_type='multipart/form-data')
        assert good.status_code == 302
        assert report.form_statuses['terminal_report']['reason'] == 'Submitted for this activity'
        not_applicable = client.post(url, data={
            'forms.client_survey.status': 'not_applicable',
            'forms.client_survey.reason': 'No clients were surveyed'},
            content_type='multipart/form-data')
        assert not_applicable.status_code == 302
        assert report.form_statuses['client_survey']['status'] == 'not_applicable'


def test_category_codes_separate_totals_single_overall_count(app):
    with app.app_context():
        first = make_event(app, 'First')
        second = make_event(app, 'Second')
        report = make_report(app, events=[first, second])
        client = login(app.test_client(), app, 'coordinator_a')
        for item in report.items:
            codes = ['69-1', '82-2'] if item.activity_id == first.id else ['69-1']
            data = {'item.%d.codes' % item.id: codes,
                    'item.%d.beneficiary_encounters' % item.id: '12' if item.id == report.items[0].id else '8',
                    'beneficiary_basis': 'Coordinator count'}
            if item.id == report.items[0].id:
                data['item.%d.distinct_person' % item.id] = '1'
            assert client.post(f'/hub/reports/{report.id}/items/{item.id}', data=data).status_code == 302
        assert {entry['code'] for entry in report.items[0].category_codes} == {'69-1', '82-2'}
        assert all(entry['group'] in ('69', '82') for entry in report.items[0].category_codes)
        frozen = reports.build_frozen(report)
        totals = {entry['code']: entry['count'] for entry in frozen['category_totals']}
        assert totals == {'69-1': 2, '82-2': 1}
        assert frozen['overall_count'] == 2
        assert frozen['beneficiary_encounters'] == 20
        assert frozen['distinct_person_supported'] is True
        assert frozen['attendance_verified'] == 2
        assert set(hub_categories.codes_for(first.id)) == {'69-1', '82-2'}
        assert set(hub_categories.codes_for(second.id)) == {'69-1'}


def test_exclusions_with_reason_excluded_from_totals(app):
    with app.app_context():
        first = make_event(app, 'Kept')
        second = make_event(app, 'Excluded')
        report = make_report(app, events=[first, second])
        client = login(app.test_client(), app, 'coordinator_a')
        result = client.post(f'/hub/reports/{report.id}/exclusions', data={
            'exclusion.activity_id': str(second.id),
            f'exclusion.reason.{second.id}': 'Activity belongs to another cycle'})
        assert result.status_code == 302
        assert report.exclusions[0]['reason'] == 'Activity belongs to another cycle'
        frozen = reports.build_frozen(report)
        assert frozen['overall_count'] == 1
        assert {row['activity_id'] for row in frozen['activities']} == {first.id}
        bad = client.post(f'/hub/reports/{report.id}/exclusions', data={
            'exclusion.activity_id': str(second.id)})
        assert bad.status_code == 400


def test_supersede_on_correction_and_exclude_from_current_totals(app):
    with app.app_context():
        report = make_report(app)
        report.form_statuses = {kind: dict(status='not_applicable', reason='Filed with activity')
                                for kind in reports.FORM_KINDS}
        db.session.commit()
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.post(f'/hub/reports/{report.id}/endorse').status_code == 302
        director = login(app.test_client(), app, 'director')
        assert director.post(f'/hub/reports/{report.id}/return',
                             data={'note': 'Add the survey summary'}).status_code == 302
        coordinator = login(coordinator, app, 'coordinator_a')
        assert coordinator.post(f'/hub/reports/{report.id}/revise').status_code == 302
        versions = HubReport.query.filter_by(reference=report.reference).order_by(
            HubReport.version).all()
        assert [row.version for row in versions] == [1, 2]
        assert versions[1].supersedes_id == report.id
        assert versions[0].status == 'returned'
        coordinator = login(coordinator, app, 'coordinator_a')
        assert coordinator.post(f'/hub/reports/{versions[1].id}/endorse').status_code == 302
        assert versions[0].status == 'superseded'
        current = reports.current_reports(versions)
        assert [row.id for row in current] == [versions[1].id]


def test_consolidation_only_current_endorsed_versions(app):
    with app.app_context():
        first = make_report(app, status='endorsed', campus_id=app.extra['campus_a'])
        second = make_report(app, status='endorsed', campus_id=app.extra['campus_b'])
        draft = make_report(app, status='draft', campus_id=app.extra['campus_a'])
        director = login(app.test_client(), app, 'director')
        bad = director.post('/hub/reports/consolidate', data={
            'year': '2026', 'report_id': [str(first.id), str(draft.id)]})
        assert bad.status_code == 400
        assert ConsolidatedReport.query.count() == 0
        good = director.post('/hub/reports/consolidate', data={
            'year': '2026', 'report_id': [str(first.id), str(second.id)]})
        assert good.status_code == 302
        consolidation = ConsolidatedReport.query.first()
        assert set(consolidation.selected_report_ids) == {first.id, second.id}
        assert consolidation.frozen['overall_count'] == 2
        assert consolidation.frozen['scope'] == 'consolidated'
        assert consolidation.status == 'draft' and consolidation.frozen['endorsed_at'] is None
        assert first.consolidated is True and second.consolidated is True
        detail = director.get(f'/hub/reports/consolidation/{consolidation.id}')
        assert detail.status_code == 302
        assert 'consolidation_id=' + str(consolidation.id) in detail.location
        assert director.get(
            f'/hub/reports/consolidation/{consolidation.id}/export/pdf').status_code == 200
        endorsement = f'/hub/reports/consolidation/{consolidation.id}/endorse'
        assert director.post(endorsement).status_code == 302
        db.session.refresh(consolidation)
        assert consolidation.status == 'endorsed' and consolidation.frozen['endorsed_at']
        assert consolidation.frozen['overall_count'] == 2
        assert director.post(endorsement).status_code == 409


def test_ovprei_submission_and_receipt_are_closed(app):
    with app.app_context():
        report = make_report(app, status='endorsed')
        director = login(app.test_client(), app, 'director')
        assert director.post(f'/hub/reports/{report.id}/ovprei', data={
            'submission_reference': 'OVPREI-2026-01',
            'submitted_at': '2026-11-26'}).status_code == 410
        assert report.status == 'endorsed'
        assert OvpreiReceipt.query.count() == 0
        assert director.post(f'/hub/reports/{report.id}/receipt', data={
            'receipt_reference': 'RECEIPT-2026-01',
            'received_at': '2026-11-27'}).status_code == 410
        assert OvpreiReceipt.query.count() == 0


def test_annual_report_reuses_underlying_records(app):
    with app.app_context():
        event = make_event(app, 'Reused activity')
        source = make_report(app, status='endorsed', events=[event])
        source.items[0].category_codes = [dict(group='69', code='69-2', label='Lifelong learning')]
        source.frozen = reports.build_frozen(source)
        source.items[0].category = 'Changed after endorsement'
        db.session.commit()
        coordinator = login(app.test_client(), app, 'coordinator_a')
        result = coordinator.post('/hub/reports/annual/new', data={
            'title': '2026 annual report', 'year': '2026',
            'source_report_id': str(source.id)})
        assert result.status_code == 302
        annual = HubReport.query.filter_by(scope='annual').first()
        assert annual is not None
        assert annual.activity_ids == source.activity_ids
        assert annual.items[0].category == source.frozen['activities'][0]['category']
        assert [entry['code'] for entry in annual.items[0].category_codes] == ['69-2']
        assert annual.items[0].evidence_versions == source.items[0].evidence_versions


def test_unconfigured_deadlines_and_calendar(app):
    with app.app_context():
        report = make_report(app, status='endorsed')
        state = reports.deadline_state(report)
        assert state['configured'] is False
        assert state['label'] == 'Reporting deadline not configured'
        event = Event(title='Agency activity', description='With agency',
                      date=datetime(2026, 11, 19, 9, 0), end_date=datetime(2026, 11, 20, 17, 0),
                      slots=10, category='Community', campus_id=app.extra['campus_a'],
                      lifecycle_status='approved')
        db.session.add(event)
        db.session.flush()
        call = make_call(app)
        proposal = DepartmentProposal(reference='DP-CAL-1', call_id=call.id,
            campus_id=app.extra['campus_a'], department_name='Office', proponent='P',
            contact='C', email='a@b.c', receipt_token='cal-receipt',
            document={'name': 'p.pdf', 'path': 'x'})
        db.session.add(proposal)
        db.session.flush()
        link = HubActivityLink(reference='ACT-CAL-1', event_id=event.id,
            proposal_id=proposal.id, proposal_version=1,
            campus_id=app.extra['campus_a'], is_external_agency=True)
        db.session.add(link)
        db.session.commit()
        assert reports.record_report_deadline(link) is None
        assert link.report_due_date is None
        db.session.add(UniversityCalendar(reference='UNIVERSITY-CAL-2026',
            holidays=['2026-11-26'], is_configured=True))
        db.session.commit()
        # Friday 20 Nov plus five weekdays, skipping the supplied 26 Nov holiday.
        assert reports.record_report_deadline(link) == datetime(2026, 11, 30).date()
        assert link.report_due_date == datetime(2026, 11, 30).date()


def test_unendorsed_private_frozen_export_has_no_paths_or_binaries(app):
    with app.app_context():
        report = make_report(app)
        report.form_statuses = {'terminal_report': {'status': 'required', 'reason': 'Needed',
            'document': {'name': 'evidence.pdf', 'path': 'proposals/evidence.pdf'}}}
        report.form_statuses.update({kind: dict(status='not_applicable', reason='Filed with activity')
                                     for kind in reports.FORM_KINDS if kind != 'terminal_report'})
        db.session.commit()
        director = login(app.test_client(), app, 'director')
        assert director.get(f'/hub/reports/{report.id}').status_code == 403
        assert director.get(f'/hub/reports/{report.id}/export/pdf').status_code == 403
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.post(f'/hub/reports/{report.id}/endorse').status_code == 302
        item = report.items[0]
        item.category = 'Changed after endorsement'
        db.session.commit()
        frozen = report.frozen
        assert 'Changed after endorsement' not in str(frozen)
        assert frozen['documents_excluded'] is True and frozen['rosters_excluded'] is True
        assert all('path' not in value for value in frozen['activities'][0]['evidence_versions'].values())
        director = login(director, app, 'director')
        pdf_response = director.get(f'/hub/reports/{report.id}/export/pdf')
        assert pdf_response.status_code == 200
        assert b'proposals/evidence.pdf' not in pdf_response.get_data()


def test_incomplete_queue_separates_attendance_and_evidence_reasons(app, monkeypatch):
    monkeypatch.setattr('app.routes.hub_reports.local_now', lambda: datetime(2026, 11, 12))
    with app.app_context():
        missing_attendance = make_event(app, 'Missing attendance', attendance=False)
        missing_evidence = make_event(app, 'Missing evidence', evidence=False)
        make_event(app, 'Complete activity')
        rows = reports.incomplete_activities(app.extra['campus_a'], 2026, 4, now=missing_attendance.end_date)
        by_title = {row['event'].title: row['reasons'] for row in rows}
        assert any('Attendance not recorded' in reason
                   for reason in by_title['Missing attendance'])
        assert 'No supporting evidence file recorded' in by_title['Missing evidence']
        assert 'Complete activity' not in by_title
        coordinator = login(app.test_client(), app, 'coordinator_a')
        page = coordinator.get('/hub/reports/incomplete')
        assert page.status_code == 200
        assert 'Missing attendance' not in page.get_data(as_text=True)
        assert 'Missing evidence' in page.get_data(as_text=True)


def test_annual_rejects_partial_or_flagged_selection_and_conflicting_retry(app):
    client = login(app.test_client(), app, 'coordinator_a')
    first = make_report(app, status='endorsed')
    second = make_report(app, status='endorsed')

    def create(*ids):
        return client.post('/hub/reports/annual/new', headers={'Accept': 'application/json'},
                           data=dict(year=2026, title='Annual', source_report_id=list(ids)))

    for bad in ('bad', first.id):
        assert create(first.id, bad).status_code == 400
    second.frozen = dict(second.frozen, evidence_complete=False)
    db.session.commit()
    assert create(first.id, second.id).status_code == 400
    assert not HubReport.query.filter_by(scope='annual').first()
    assert create(first.id).status_code == 200
    second.frozen = dict(second.frozen, evidence_complete=True)
    db.session.commit()
    assert create(first.id, second.id).status_code == 409
    assert HubReport.query.filter_by(scope='annual').one().activity_ids == first.activity_ids


def test_annual_correction_requires_current_quarterly_coverage(app):
    from app.services.hub_analytics import endorsed_metrics

    source = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'coordinator_a')
    path = '/hub/reports/'
    headers = {'Accept': 'application/json'}
    assert client.post(path + 'annual/new', headers=headers, data=dict(
        title='Annual', year=2026, source_report_id=source.id)).status_code == 200
    annual = HubReport.query.filter_by(scope='annual').one()
    assert client.post(f'{path}{annual.id}/endorse', headers=headers).status_code == 200
    with app.test_request_context('/'):
        metrics = endorsed_metrics(dict(year=2026, quarter=None, campus_id=source.campus_id))
        assert metrics['reported_volunteers'] == 18
    director = login(app.test_client(), app, 'director')
    for report in (annual, source):
        assert director.post(f'{path}{report.id}/return', headers=headers,
                             data={'note': 'Correct totals'}).status_code == 200
    client = login(client, app, 'coordinator_a')
    assert client.post(f'{path}{annual.id}/revise', headers=headers).status_code == 200
    revision = HubReport.query.filter_by(replaces_id=annual.id).one()
    assert client.post(f'{path}{revision.id}/endorse', headers=headers).status_code == 409
    assert revision.status == 'draft' and annual.status == 'returned'


def test_history_separates_same_named_units_and_rejects_invalid_campus(app):
    from app.models.event import HistoricalActivity

    for i, key in enumerate(('campus_a', 'campus_b')):
        db.session.add(HistoricalActivity(source_key=f'history-{i}', source_document='Annual',
            source_page=1, source_row=i+1, unit_name='Engineering', campus_id=app.extra[key],
            title='Service', volunteer_count=20+i, year_conducted=2025))
    db.session.commit()
    client = login(app.test_client(), app, 'director')
    for url in ('/workspace/reports/historical/export/csv', '/reports/campus.csv'):
        response = client.get(url + '?start_year=2025&end_year=2025')
        assert response.status_code == 200
        assert b'Lingayen / Engineering' in response.data and b'Urdaneta / Engineering' in response.data
        for invalid in ('bad', '0', '999999', '1&campus_id=2'):
            assert client.get(url + '?campus_id=' + invalid).status_code == 400


def test_live_annual_metrics_separate_december_and_january(app):
    from app.services import hub_analytics

    for key in ('campus_a', 'campus_b'):
        for day in (datetime(2024, 12, 31, 9), datetime(2025, 1, 1, 9)):
            event = make_event(app, campus_id=app.extra[key])
            event.date = day
            event.end_date = day.replace(hour=15)
    db.session.commit()
    with app.test_request_context('/'):
        for year in (2024, 2025):
            filters = hub_analytics.parse_filters(dict(year=str(year), quarter='0'))
            for campus, count in ((None, 2), (app.extra['campus_a'], 1)):
                live = hub_analytics.live_metrics(filters, campus, include_views=False)
                assert [row['value'] for row in live['activities'][:4]] == [count] * 4


def test_january_exports_use_december_goal_year(app, monkeypatch):
    from tests.test_aop_commitments import values

    client = login(app.test_client(), app, 'director')
    for year in (2024, 2025):
        data = dict(values(), year=year, title=f'Goal {year}', action='publish',
                    start_date=f'{year}-01-01', end_date=f'{year}-12-31')
        assert client.post('/annual-goals/proposals/new', data=data).status_code == 302
    monkeypatch.setattr('app.routes.workspace.local_now', lambda: datetime(2025, 1, 5))
    for query in ('period=last_month', 'period=custom&year=2025&start_date=2024-12-01&end_date=2024-12-31'):
        result = client.get('/workspace/reports/export/csv?report=aop&' + query)
        assert result.status_code == 200
        assert 'psu-aop-2024.csv' in result.headers['Content-Disposition']
        assert b'Goal 2024' in result.data and b'Goal 2025' not in result.data
