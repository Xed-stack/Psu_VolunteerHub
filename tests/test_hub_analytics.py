"""Step 4 analytics and complete-journey verification checks."""
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from flask import g

from app import create_app
from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.user import User
from app.models.simple_hub import (CallMemorandum, ProposalCall, DepartmentProposal,
                                   HubActivityLink, HubReport, HubReportItem)
from app.services import hub_analytics, hub_documents as docs, hub_reports as reports, hub_tracking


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
        (folder / 'proposal.pdf').write_bytes(b'%PDF-1.4 sample')
        (folder / 'proposal.docx').write_bytes(b'PK\x03\x04 sample')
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


def make_data(app, campus_id=None):
    campus_id = campus_id or app.extra['campus_a']
    suffix = str(campus_id)
    memo = CallMemorandum(reference='MEM-' + suffix, title='Call', target_campuses=[campus_id],
                          document={'name': 'call.pdf', 'path': 'proposal.pdf'}, status='released')
    call = ProposalCall(reference='CALL-' + suffix, campus_id=campus_id, year=2026,
                        public_token='x-' + suffix, is_open=True,
                        opens_at=datetime.utcnow() - timedelta(days=5),
                        deadline_at=datetime.utcnow() + timedelta(days=5))
    db.session.add_all([memo, call])
    db.session.flush()
    proposal = DepartmentProposal(reference='DP-' + suffix, version=1, call_id=call.id,
        campus_id=campus_id, department_name='Office', proponent='P', contact='c',
        email='a@b.c', receipt_token='r-' + suffix, status='confirmed',
        submitted_at=datetime.utcnow() - timedelta(days=2),
        decided_at=datetime.utcnow() - timedelta(days=1),
        document={'name': 'proposal.pdf', 'path': 'proposal.pdf'})
    db.session.add(proposal)
    event = Event(title='Completed outreach', description='Activity.',
                  date=datetime(2026, 11, 10, 9, 0), end_date=datetime(2026, 11, 11, 17, 0),
                  slots=10, category='Environment', campus_id=campus_id,
                  lifecycle_status='approved')
    db.session.add(event)
    db.session.flush()
    db.session.add(Milestone(event_id=event.id, filename='evidence.pdf',
                             upload_path='proposals/proposal.pdf', category='terminal_report'))
    registration = Registration(event_id=event.id, user_id=app.extra['users']['volunteer'],
                                status='completed')
    db.session.add(registration)
    db.session.flush()
    db.session.add(Attendance(registration_id=registration.id, event_id=event.id,
                              user_id=app.extra['users']['volunteer'], status='present'))
    link = HubActivityLink(reference='ACT-' + suffix, event_id=event.id, proposal_id=proposal.id,
                           proposal_version=1, campus_id=campus_id)
    db.session.add(link)
    report = HubReport(reference='QR-' + suffix, version=1, campus_id=campus_id, year=2026, quarter=4,
                       scope='quarterly', title='Quarterly report', status='endorsed',
                       activity_ids=[event.id], expected={'beneficiaries': '100'},
                       actual={'reported_volunteers': '12'})
    db.session.add(report)
    db.session.flush()
    db.session.add(HubReportItem(report_id=report.id, activity_id=event.id,
                                 category='Environment', conducted=True,
                                 evidence_versions={'terminal_report': {'name': 'evidence.pdf'}}))
    db.session.commit()
    report.frozen = reports.build_frozen(report)
    db.session.commit()
    return proposal, event, report


def test_filter_validation_and_live_totals(app):
    with app.app_context():
        make_data(app)
        filters = hub_analytics.parse_filters({'year': '2026', 'quarter': '4',
                                               'campus_id': str(app.extra['campus_a'])})
        assert filters['quarter'] == 4 and filters['campus_id'] == app.extra['campus_a']
        assert filters['start'] == date(2026, 10, 1)
        invalid = hub_analytics.parse_filters({'year': 'bad', 'quarter': '9',
                                               'campus_id': '99999'})
        assert invalid['quarter'] == 0 and invalid['campus_id'] is None
        live = hub_analytics.live_metrics(filters, app.extra['campus_a'])
        assert live['proposals'][1]['value'] == 1
        assert live['activities'][0]['value'] >= 1
        assert live['activities'][3]['value'] == 1
        assert all(metric['url'] for group in (live['proposals'], live['activities'])
                   for metric in group)


def test_analytics_page_authorization_and_two_campus_scope(app):
    with app.app_context():
        make_data(app, app.extra['campus_a'])
        make_data(app, app.extra['campus_b'])
        coordinator = login(app.test_client(), app, 'coordinator_a')
        page = coordinator.get('/hub/analytics?year=2026&quarter=4')
        assert page.status_code == 302 and 'tab=analytics' in page.location
        assert coordinator.get(page.location).status_code == 200
        api = '/api/v1/workspaces/analytics?year=2026&quarter=4'
        for role, campus in [('coordinator_a', 'campus_a'), ('coordinator_b', 'campus_b')]:
            client = login(app.test_client(), app, role)
            payload = client.get(api + f'&campus_id={app.extra["campus_a"]}').json
            assert payload['campus_id'] == app.extra[campus]
            assert payload['funnel']['stages'][0]['count'] == 1
            assert payload['endorsed']['activities'] == 1
            assert payload['live'] and all(row['url'] for row in payload['live'])
        volunteer = login(app.test_client(), app, 'volunteer')
        assert volunteer.get('/hub/analytics').status_code == 403
        assert volunteer.get(api).status_code == 403
        director = login(app.test_client(), app, 'director')
        assert director.get(api).json['funnel']['stages'][0]['count'] == 2
        scoped = director.get(api + f'&campus_id={app.extra["campus_b"]}').json
        assert scoped['campus_id'] == app.extra['campus_b']
        assert scoped['funnel']['stages'][0]['count'] == 1


def test_document_preview_download_parity_and_fallback(app):
    with app.app_context():
        proposal, _, _ = make_data(app)
        token = docs.make_token('proposal', proposal)
        client = login(app.test_client(), app, 'coordinator_a')
        assert client.get(f'/hub/documents/view/{token}').status_code == 200
        inline = client.get(f'/hub/documents/file/{token}')
        download = client.get(f'/hub/documents/file/{token}/download')
        assert inline.headers['Content-Disposition'].startswith('inline;')
        assert download.headers['Content-Disposition'].startswith('attachment;')
        proposal.document = {'name': 'proposal.docx', 'path': 'proposal.docx'}
        db.session.commit()
        fallback = client.get(f'/hub/documents/view/{token}')
        assert fallback.status_code == 200
        assert 'Download to View' in fallback.get_data(as_text=True)
        assert client.get(f'/hub/documents/file/{token}').headers[
            'Content-Disposition'].startswith('attachment;')
        assert 'proposal.pdf' not in token and 'proposals/' not in token


def test_frozen_totals_survive_live_changes(app):
    with app.app_context():
        _, event, report = make_data(app)
        item = report.items[0]
        item.category = 'Changed after endorsement'
        event.title = 'Changed live title'
        db.session.commit()
        live_snapshot = reports.build_frozen(report)
        assert report.frozen['totals'] == {'Environment': 1}
        assert live_snapshot['totals'] == {'Changed after endorsement': 1}
        assert 'Changed after endorsement' not in str(report.frozen)
        director = login(app.test_client(), app, 'director')
        pdf = director.get(f'/hub/reports/{report.id}/export/pdf')
        xlsx = director.get(f'/hub/reports/{report.id}/export/xlsx')
        assert pdf.status_code == 200 and xlsx.status_code == 200
        assert pdf.data.startswith(b'%PDF') and xlsx.data.startswith(b'PK')
        assert 'Changed after endorsement' not in str(report.frozen['totals'])
