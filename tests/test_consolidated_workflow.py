"""Focused Phase A checks for the consolidated proposal, approval and activity rules."""
import io
import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from flask import g

from app import create_app
from app.models import db
from app.models.event import Campus, Event, Milestone
from app.models.notification import Notification
from app.models.user import User
from app.models.simple_hub import (ApprovalDocument, ApprovalRecord, CallMemorandum,
                                   DepartmentProposal, ProposalCall, ProposalMasterlist,
                                   ProposalMasterlistItem)
from app.services import hub_activity, hub_calendar
from app.services.hub_reports import working_days_after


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
                                     ('coordinator_b', 'coordinator', campuses[1].id)):
            user = User(name=key, email=f'{key}@test.com', role=role,
                        campus_id=campus_id, sex='male')
            user.set_password('a-strong-password')
            db.session.add(user)
            db.session.flush()
            users[key] = user.id
        memo = CallMemorandum(reference='MEM-2026-0001', title='2026 annual call',
            year=2026, target_campuses=[campuses[0].id, campuses[1].id],
            document={'path': 'memo.pdf', 'name': 'Call.pdf'}, status='released',
            university_target=10, priority_summary='Existing priorities')
        db.session.add(memo)
        db.session.flush()
        call = ProposalCall(reference='CALL-2026-0001', memorandum_id=memo.id,
            campus_id=campuses[0].id, year=2026,
            opens_at=datetime.utcnow() - timedelta(days=1),
            deadline_at=datetime.utcnow() + timedelta(days=10),
            public_token='consolidated-token', is_open=True)
        db.session.add(call)
        db.session.commit()
        folder = Path(instance.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'memo.pdf').write_bytes(b'%PDF-1.4 sample')
        instance.extra = dict(users=users, campus_a=campuses[0].id,
                              campus_b=campuses[1].id, memo_id=memo.id, call_id=call.id)
        yield instance


def login(client, app, key):
    g.pop('_login_user', None)
    user = db.session.get(User, app.extra['users'][key])
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
        session['auth_version'] = user.auth_version
    return client


def pdf(name='evidence.pdf'):
    return (io.BytesIO(b'%PDF-1.4 sample'), name)


def future_deadline():
    year = datetime.utcnow().year
    candidate = date(year, 12, 20)
    return candidate if candidate > date.today() else date.today() + timedelta(days=5)


def make_proposal(app, status='submitted', version=1, receipt=None, **fields):
    values = dict(reference=f'DP-{receipt or version}-{status}', version=version, status=status,
        call_id=app.extra['call_id'], campus_id=app.extra['campus_a'],
        department_name='Extension Office', proponent='Juan', contact='123',
        email='office@psu.edu', document={'path': 'memo.pdf', 'name': 'Proposal.pdf'},
        receipt_token=receipt or f'receipt-{version}-{status}',
        submitted_at=datetime.utcnow() - timedelta(days=1),
        planning_alignment='Annual call priority one')
    values.update(fields)
    proposal = DepartmentProposal(**values)
    db.session.add(proposal)
    db.session.flush()
    db.session.commit()
    return proposal


def make_masterlist(app, proposals, status='draft'):
    masterlist = ProposalMasterlist(reference=f'ML-{len(proposals)}-{status}',
        call_id=app.extra['call_id'], campus_id=app.extra['campus_a'], status=status)
    db.session.add(masterlist)
    db.session.flush()
    for proposal in proposals:
        db.session.add(ProposalMasterlistItem(masterlist_id=masterlist.id,
            proposal_id=proposal.id, proposal_version=proposal.version))
    db.session.commit()
    return masterlist


def make_event(app, proposal, start=None, end=None, status='draft', title='Activity from proposal'):
    event = Event(title=title, description='Carried from a confirmed proposal.',
        date=start or datetime.utcnow() + timedelta(days=3),
        end_date=end or datetime.utcnow() + timedelta(days=4),
        slots=10, category='General', campus_id=proposal.campus_id,
        lifecycle_status=status, created_by_id=app.extra['users']['coordinator_a'])
    db.session.add(event)
    db.session.flush()
    db.session.commit()
    return event


def test_annual_call_edit_is_in_place_and_comparison_is_display_only(app):
    memo = db.session.get(CallMemorandum, app.extra['memo_id'])
    director = login(app.test_client(), app, 'director')
    assert director.get('/hub/calls/new').status_code == 302
    assert director.post('/hub/calls/new', data={
        'title': 'Duplicate', 'year': '2026', 'campuses': str(app.extra['campus_a']),
        'document': pdf('duplicate.pdf')}, content_type='multipart/form-data').status_code == 409
    saved = director.post(f'/hub/calls/{memo.id}/edit', data={
        'title': '2026 annual call', 'year': '2026', 'campuses': str(app.extra['campus_a']),
        'planning_reference_title': 'Extension Agenda', 'planning_reference_id': 'EA-2026-01',
        'priority_summary': 'Health and volunteerism', 'university_target': '10',
        'planning_reference_document': pdf('agenda.pdf')}, content_type='multipart/form-data')
    assert saved.status_code == 302
    assert memo.planning_reference_id == 'EA-2026-01'
    assert memo.planning_verified is True
    assert memo.priority_summary == 'Existing priorities'
    assert CallMemorandum.query.filter_by(year=2026).count() == 1

    coordinator = login(app.test_client(), app, 'coordinator_a')
    assert coordinator.post(f'/hub/calls/{memo.id}/target',
                            data={'university_target': '99'}).status_code == 403
    committed = coordinator.post(f'/hub/calls/{memo.id}/commitment',
                                 data={'campus_commitment': '12', 'received_memorandum': '1'})
    assert committed.status_code == 302
    call = db.session.get(ProposalCall, app.extra['call_id'])
    assert call.campus_commitment == 12 and call.received_memorandum is True
    assert call.commitment_submitted_at is not None
    assert memo.university_target == 10
    selected = annual_call_record(coordinator, memo)
    assert selected['planning_verified'] and selected['university_target'] == 10
    assert [row['commitment'] for row in selected['periods']] == [12]
    assert selected['periods'][0]['commitment'] - selected['university_target'] == 2


def annual_call_record(client, memo):
    page = client.get(f'/hub/calls/{memo.id}', follow_redirects=True)
    assert page.status_code == 200 and page.request.path == '/workspaces/annual'
    assert page.request.args['tab'] == 'call' and page.request.args['record'] == str(memo.id)
    data = client.get('/api/v1/workspaces/proposals', query_string=page.request.args)
    assert data.status_code == 200 and data.json['selected']['id'] == memo.id
    return data.json['selected']


def test_unconfigured_reference_and_missing_commitment_are_explicit(app):
    memo = db.session.get(CallMemorandum, app.extra['memo_id'])
    db.session.add(ProposalCall(reference='CALL-2026-0002', memorandum_id=memo.id,
        campus_id=app.extra['campus_b'], public_token='second-token'))
    db.session.commit()
    coordinator = login(app.test_client(), app, 'coordinator_a')
    selected = annual_call_record(coordinator, memo)
    assert not selected['planning_verified'] and not selected['planning_reference_identifier']
    assert memo.planning_verified is False
    assert len(selected['periods']) == 1
    assert selected['periods'][0]['campus'] == db.session.get(Campus, app.extra['campus_a']).name
    assert selected['periods'][0]['commitment'] is None
    assert db.session.get(ProposalCall, app.extra['call_id']).campus_commitment is None


def test_proposal_return_reject_and_findings(app):
    proposal = make_proposal(app, receipt='return-case', uncatalogued=True)
    client = login(app.test_client(), app, 'coordinator_a')
    missing_choice = client.post(f'/hub/proposals/{proposal.id}/return', data={
        'note': 'Fix the budget', 'return_deadline': future_deadline().isoformat()})
    assert missing_choice.status_code == 400
    returned = client.post(f'/hub/proposals/{proposal.id}/return', data={
        'note': 'Fix the budget; no new pdf is needed.',
        'needs_new_pdf': 'no', 'return_deadline': future_deadline().isoformat(),
        'finding_campus_owned': 'yes', 'finding_complete': 'no',
        'finding_aligned': 'yes', 'finding_notes': 'Budget incomplete'})
    assert returned.status_code == 302
    assert proposal.status == 'returned'
    assert proposal.requires_new_pdf is False
    assert proposal.return_deadline.date() == future_deadline()
    assert proposal.review_findings['complete'] is False
    assert proposal.uncatalogued is True and proposal.unit_verified is False
    selected = client.get(f'/api/v1/workspaces/proposals?tab=submissions&record={proposal.id}&year=2026').json['selected']
    assert selected['findings']['complete'] is False and not selected['unit_verified']
    assert client.post(f'/hub/proposals/{proposal.id}/accept').status_code == 400
    accepted = client.post(f'/hub/proposals/{proposal.id}/accept', data={
        'finding_campus_owned': 'yes', 'finding_complete': 'yes', 'finding_aligned': 'yes'})
    assert accepted.status_code == 302 and proposal.status == 'accepted'
    rejected = make_proposal(app, receipt='reject-case')
    assert client.post(f'/hub/proposals/{rejected.id}/reject',
                       data={'reason': 'Outside the annual call scope'}).status_code == 302
    assert rejected.status == 'rejected' and rejected.rejection_reason


def test_accept_and_include_requires_current_draft_and_complete_findings(app):
    proposal = make_proposal(app)
    client = login(app.test_client(), app, 'coordinator_a')
    path = f'/api/v1/workspaces/proposals?tab=submissions&year=2026&record={proposal.id}'
    action = client.get(path).json['selected']['accept_into']['url']
    headers = {'Accept': 'application/json'}
    findings = dict(finding_campus_owned='yes', finding_complete='yes', finding_aligned='yes')
    assert client.post(action, headers=headers).status_code == 400
    draft = make_masterlist(app, [])
    assert client.post(action, data=findings, headers=headers).status_code == 409
    assert proposal.status == 'submitted' and not proposal.review_findings
    assert not draft.items
    target = client.get(path).json['selected']['accept_into']
    assert draft.reference in target['draft']
    result = client.post(target['url'], data=findings, headers=headers)
    assert result.json['masterlist_id'] == draft.id
    assert proposal.status == 'accepted' and draft.status == 'draft'
    assert [(item.proposal_id, item.proposal_version) for item in draft.items] == [(proposal.id, proposal.version)]
    assert client.post(target['url'], data=findings, headers=headers).status_code == 409
    make_masterlist(app, [make_proposal(app, status='accepted', receipt='other')])
    pending = make_proposal(app, receipt='pending')
    assert client.get(f'/api/v1/workspaces/proposals?tab=submissions&year=2026&record={pending.id}').json['selected']['accept_into'] is None


def test_masterlist_selection_uses_current_revision_only(app):
    old = make_proposal(app, status='accepted', version=1, receipt='same-office')
    current = make_proposal(app, status='accepted', version=2, receipt='same-office')
    client = login(app.test_client(), app, 'coordinator_a')
    result = client.post('/hub/masterlists', data={
        'call_id': str(app.extra['call_id']),
        'proposal_id': [str(old.id), str(current.id)]})
    assert result.status_code == 409
    assert ProposalMasterlist.query.count() == 0
    options = client.get('/api/v1/workspaces/proposals?tab=masterlist&year=2026').json['masterlist_options']
    assert [option['id'] for option in options] == [current.id]
    result = client.post('/hub/masterlists', data={
        'call_id': str(app.extra['call_id']), 'proposal_id': str(current.id)})
    assert result.status_code == 302
    masterlist = ProposalMasterlist.query.first()
    assert len(masterlist.items) == 1
    assert masterlist.items[0].proposal_id == current.id
    assert masterlist.items[0].proposal_version == 2
    assert not client.get('/api/v1/workspaces/proposals?tab=masterlist&year=2026').json['masterlist_options']


def _endorsed_batch(app, count=2):
    proposals = [make_proposal(app, status='accepted', receipt=f'batch-{index}')
                 for index in range(count)]
    client = login(app.test_client(), app, 'coordinator_a')
    client.post('/hub/masterlists', data={'call_id': str(app.extra['call_id']),
        'proposal_id': [str(row.id) for row in proposals]})
    masterlist = ProposalMasterlist.query.first()
    assert client.post(f'/hub/masterlists/{masterlist.id}/endorse').status_code == 302
    return masterlist, proposals


def masterlist_record(client, masterlist):
    page = client.get(f'/hub/masterlists/{masterlist.id}', follow_redirects=True)
    assert page.status_code == 200 and page.request.args['tab'] == 'masterlist'
    data = client.get('/api/v1/workspaces/proposals', query_string=page.request.args)
    assert data.status_code == 200 and data.json['selected']['id'] == masterlist.id
    return data.json['selected']


def test_strict_coverage_batch_document_and_confirmation_notification(app):
    masterlist, proposals = _endorsed_batch(app)
    director = login(app.test_client(), app, 'director')
    assert director.post(f'/hub/masterlists/{masterlist.id}/confirm',
                         data={'confirmation_reference': 'CONF-1'}).status_code == 409
    shared = director.post(f'/hub/masterlists/{masterlist.id}/approval-document', data={
        'document_reference': 'APP-BATCH-2026',
        'shared_document': pdf('batch.pdf')}, content_type='multipart/form-data')
    assert shared.status_code == 302
    batch = ApprovalDocument.query.first()
    for proposal in proposals:
        saved = director.post(f'/hub/masterlists/{masterlist.id}/approval', data={
            'proposal_id': str(proposal.id), 'approving_authority': 'University approval office',
            'approval_identifier': f'APP-{proposal.id}', 'decision_date': '2026-11-20',
            'covered_revision': str(proposal.version), 'batch_document_id': str(batch.id)})
        assert saved.status_code == 302
    records = ApprovalRecord.query.filter_by(masterlist_id=masterlist.id).all()
    assert len(records) == 2 and all(row.batch_document_id == batch.id for row in records)
    selected = masterlist_record(director, masterlist)
    assert selected['coverage'] == {'covered': 2, 'total': 2}
    assert selected['masterlist_actions']['confirm'] == f'/hub/masterlists/{masterlist.id}/confirm'
    confirmed = director.post(f'/hub/masterlists/{masterlist.id}/confirm',
                              data={'confirmation_reference': 'CONF-1'})
    assert confirmed.status_code == 302
    assert masterlist.status == 'confirmed'
    from app.models.simple_hub import WorkflowAction
    assert masterlist_record(director, masterlist)['masterlist_actions']['confirm'] is None
    assert WorkflowAction.query.filter_by(reference=masterlist.reference, stage='confirmed').count() == 1
    assert all(row.status == 'confirmed' for row in proposals)
    assert Notification.query.filter_by(title='Institutional approval confirmed').count() >= 1


def test_wrong_revision_is_not_coverage_and_return_creates_new_batch_revision(app):
    masterlist, proposals = _endorsed_batch(app, count=1)
    director = login(app.test_client(), app, 'director')
    wrong = director.post(f'/hub/masterlists/{masterlist.id}/approval', data={
        'proposal_id': str(proposals[0].id), 'approving_authority': 'University approval office',
        'approval_identifier': 'APP-1', 'decision_date': '2026-11-20',
        'covered_revision': '2', 'supporting_document': pdf('approval.pdf')},
        content_type='multipart/form-data')
    assert wrong.status_code == 400
    selected = masterlist_record(director, masterlist)
    assert selected['coverage'] == {'covered': 0, 'total': 1}
    assert selected['masterlist_actions']['confirm'] is None
    returned = director.post(f'/hub/masterlists/{masterlist.id}/return',
                             data={'note': 'Attach the shared authorization document'})
    assert returned.status_code == 302
    revisions = ProposalMasterlist.query.filter_by(reference=masterlist.reference).order_by(
        ProposalMasterlist.version).all()
    assert [row.version for row in revisions] == [1, 2]
    assert revisions[1].replaces_id == masterlist.id
    assert Notification.query.filter_by(title='Masterlist returned by the Director').count() >= 1
    coordinator = login(app.test_client(), app, 'coordinator_a')
    assert coordinator.post(f'/hub/masterlists/{masterlist.id}/revise').status_code == 302
    assert ProposalMasterlist.query.filter_by(reference=masterlist.reference).count() == 2


def test_activity_prefill_clearance_calendar_and_publication_gate(app, tmp_path):
    proposal = make_proposal(app, status='confirmed', receipt='activity-case',
                             college='College of Arts', department='Extension Office')
    event = make_event(app, proposal)
    with app.test_request_context('/'):
        g._login_user = db.session.get(User, app.extra['users']['coordinator_a'])
        link = hub_activity.create_link(event, {}, proposal)
    assert link.campus and link.unit == 'Extension Office'
    assert link.annual_cycle == 2026
    assert link.planning_alignment == 'Annual call priority one'

    client = login(app.test_client(), app, 'coordinator_a')
    saved = client.post(f'/hub/activities/{link.id}/external', data={
        'is_external_agency': '1', 'participant_clearance': 'CLEAR-1\nCLEAR-2',
        'presidential_approval_reference': 'PA-2026-01',
        'presidential_approval_date': '2026-11-20', 'endorsement_reference': 'END-01',
        'report_deadline_note': 'Within five working days'})
    assert saved.status_code == 302
    assert link.participant_clearance == ['CLEAR-1', 'CLEAR-2']
    assert link.report_due_date is None
    redirect = client.get(f'/hub/activities/{link.id}')
    assert redirect.status_code == 302 and f'record={event.id}' in redirect.location
    assert not hub_calendar.is_configured() and link.report_due_date is None

    calendar_file = tmp_path / 'calendar.json'
    calendar_file.write_text(json.dumps([(event.end_date.date() + timedelta(days=1)).isoformat()]),
                             encoding='utf-8')
    hub_calendar.configure(str(calendar_file), 'UNIVERSITY-CAL-2026')
    assert client.post(f'/hub/activities/{link.id}/external', data={
        'is_external_agency': '1', 'participant_clearance': 'CLEAR-1'}).status_code == 302
    assert link.calendar_reference == 'UNIVERSITY-CAL-2026'
    assert link.report_due_date == working_days_after(event.end_date.date(), 5,
                                                      hub_calendar.holidays())
    proposal.status = 'returned'
    db.session.commit()
    assert client.post(f'/hub/activities/{link.id}/publish').status_code == 409
    assert event.lifecycle_status == 'draft'


def test_ended_but_incomplete_queue_is_derived(app, monkeypatch):
    from app.models.simple_hub import ActivityEvidenceDecision
    now = datetime(2026, 11, 12, 12)
    monkeypatch.setattr('app.routes.hub_reports.local_now', lambda: now)
    monkeypatch.setattr('app.services.hub_reports.local_now', lambda: now)
    proposal = make_proposal(app, status='confirmed', receipt='queue-case')
    start = now - timedelta(days=2)
    ended = make_event(app, proposal, start=start,
        end=start + timedelta(hours=1), status='approved', title='Ended outreach')
    client = login(app.test_client(), app, 'coordinator_a')
    assert client.get('/hub/activities').location.endswith('/workspaces/activities')
    url = '/hub/reports/incomplete'
    page = client.get(url).get_data(as_text=True)
    assert 'Ended outreach' in page and 'No supporting evidence file recorded' in page
    folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
    folder.mkdir(exist_ok=True)
    (folder / 'evidence.pdf').write_bytes(b'%PDF-1.4')
    upload = Milestone(event_id=ended.id, filename='evidence.pdf',
                       upload_path='milestones/evidence.pdf', category='terminal_report')
    db.session.add(upload)
    db.session.commit()
    assert 'Terminal report applicability not recorded' in client.get(url).get_data(as_text=True)
    decision = ActivityEvidenceDecision(activity_id=ended.id, kind='terminal_report',
        status='required', document={'milestone_id': upload.id})
    db.session.add(decision)
    db.session.commit()
    assert 'verify the uploaded file' in client.get(url).get_data(as_text=True)
    decision.document = dict(decision.document, verified_at=now.isoformat())
    db.session.commit()
    page = client.get(url).get_data(as_text=True)
    assert 'Nothing Incomplete' in page and 'Ended outreach' not in page


def test_owned_templates_parse(app):
    names = ('hub/calls.html', 'hub/call_form.html', 'hub/call_detail.html',
             'hub/call_open.html', 'hub/proposals.html', 'hub/proposal_review.html',
             'hub/masterlists.html', 'hub/masterlist_detail.html', 'hub/activities.html',
             'hub/activity_start.html', 'hub/activity_review.html')
    for name in names:
        assert app.jinja_env.get_template(name) is not None
