"""Focused checks for Step 2: proposal-driven activity drafts and publication."""
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path

import pytest
from flask import g

from app import create_app
from app.models import db
from app.models.event import ActivityCategory, Campus, Event
from app.models.user import User
from app.models.workspace import FormDraft
from app.models.simple_hub import (CallMemorandum, ProposalCall, DepartmentProposal,
                                   ProposalMasterlist, HubActivityLink, WorkflowAction)
from app.services import hub_tracking as tracking


@pytest.fixture
def app(tmp_path):
    instance = create_app('testing')
    instance.config['PRIVATE_UPLOAD_FOLDER'] = str(tmp_path)
    instance.config['SERVER_NAME'] = 'localhost'
    with instance.app_context():
        db.create_all()
        campuses = Campus.query.order_by(Campus.id).limit(2).all()
        if not ActivityCategory.query.filter_by(name='General').first():
            db.session.add(ActivityCategory(name='General'))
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
        memo = CallMemorandum(reference='MEM-2026-0001', title='Test call',
            target_campuses=[campuses[0].id], document={'path': 'approved.pdf', 'name': 'Call.pdf'},
            status='released')
        call = ProposalCall(reference='CALL-2026-0001', memorandum_id=memo.id,
            campus_id=campuses[0].id, opens_at=datetime.utcnow() - timedelta(days=1),
            deadline_at=datetime.utcnow() + timedelta(days=5),
            public_token='test-token', is_open=True)
        db.session.add_all([memo, call])
        db.session.commit()
        folder = Path(instance.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'approved.pdf').write_bytes(b'%PDF-1.4 sample')
        instance.extra = dict(users=users, campus_a=campuses[0].id,
                              campus_b=campuses[1].id, call_id=call.id)
        yield instance


def login(client, app, key):
    g.pop('_login_user', None)
    if key is None:
        return client
    user = db.session.get(User, app.extra['users'][key])
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
        session['auth_version'] = user.auth_version
    return client


def make_confirmed(app, status='confirmed', name='Office A'):
    proposal = DepartmentProposal(reference=f'DP-{name}-0001', version=1, status=status,
        call_id=app.extra['call_id'], campus_id=app.extra['campus_a'], department_name=name,
        proponent='Juan', contact='123', email='a@psu.edu', receipt_token=f'r-{name}',
        document={'path': 'approved.pdf', 'name': 'Approved proposal.pdf'})
    db.session.add(proposal)
    db.session.flush()
    tracking.record_action(proposal.reference, 1, status, 'Test setup', actor_label=name)
    db.session.commit()
    return proposal


def make_link(app, proposal, status='draft', title='Approved outreach'):
    event = Event(title=title, description='Activity from approved proposal.',
                  date=datetime.utcnow() + timedelta(days=3),
                  end_date=datetime.utcnow() + timedelta(days=4),
                  slots=10, category='General', campus_id=proposal.campus_id,
                  lifecycle_status=status)
    db.session.add(event)
    db.session.flush()
    link = HubActivityLink(reference=f'ACT-{proposal.reference}-{event.id}', event_id=event.id,
        proposal_id=proposal.id, proposal_version=proposal.version,
        campus_id=proposal.campus_id)
    db.session.add(link)
    db.session.flush()
    tracking.record_action(link.reference, 1, 'activity_draft', 'Created activity draft',
                           actor_id=app.extra['users']['coordinator_a'])
    db.session.commit()
    return link


def test_activity_start_gating_and_prefill(app):
    client = login(app.test_client(), app, 'coordinator_a')
    pending = make_confirmed(app, status='submitted', name='Pending')
    bad = client.post('/hub/activities/new', data={'proposal_id': str(pending.id)})
    assert bad.status_code == 400
    approved = make_confirmed(app, name='Approved')
    good = client.post('/hub/activities/new', data={'proposal_id': str(approved.id)})
    assert good.status_code == 302
    draft = FormDraft.query.filter_by(user_id=app.extra['users']['coordinator_a'],
                                      key=f'activity:new:{approved.id}:1').first()
    assert draft.payload['_hub_proposal_id'] == approved.id
    assert draft.payload['_hub_proposal_version'] == 1
    assert draft.payload['conducting_department'] == ['Approved']
    assert draft.payload['title'] == ['Approved proposal']
    assert draft.payload['_proposal'] == approved.document


def test_independent_preparation_drafts(app):
    from io import BytesIO
    from PIL import Image
    from urllib.parse import urlsplit

    client = login(app.test_client(), app, 'coordinator_a')
    first = make_confirmed(app)
    second = make_confirmed(app, name='Office B')
    uploads = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'draft-uploads'
    headers = {'Accept': 'application/json'}
    for proposal in (first, second):
        cover = BytesIO()
        Image.new('RGB', (2, 2)).save(cover, format='PNG')
        cover.seek(0)
        query = f'year={tracking.cycle_for(proposal.call)}&compose={proposal.id}'
        snapshot = client.get('/api/v1/workspaces/activities?' + query).json['start']['form']['posting_snapshot']
        response = client.post('/hub/activities/new', headers=headers, data={
            'posting_snapshot': snapshot,
            'proposal_id': proposal.id, 'proposal_version': 1, 'save_draft': 'yes',
            'title': proposal.department_name, 'cover_image': (cover, f'{proposal.id}.png')})
        assert response.status_code == 200, response.data
    rows = client.get('/api/v1/drafts').json['drafts']
    assert len(rows) == 2
    for row in rows:
        query = urlsplit(row['resume_url']).query
        start = client.get(f'/api/v1/workspaces/activities?{query}').json['start']
        assert set(start['saved_ids']) == {first.id, second.id}
        assert start['form']['values']['title'] == [row['title']]
        assert start['form']['cover'] == f"{start['form']['proposal_id']}.png"
    assert len(list(uploads.iterdir())) == 2
    assert client.delete(rows[0]['discard_url']).status_code == 204
    survivor = FormDraft.query.one()
    assert survivor.payload['title'] == [rows[1]['title']]
    assert list(uploads.iterdir()) == [uploads / survivor.payload['_files']['cover_image']['path']]
    assert (uploads.parent / 'proposals' / 'approved.pdf').exists()


def test_legacy_preparation_revision(app):
    client = login(app.test_client(), app, 'coordinator_a')
    proposal = make_confirmed(app)
    proposal.title = 'Approved activity title'
    legacy = FormDraft(user_id=app.extra['users']['coordinator_a'], campus_id=proposal.campus_id,
                       key='activity:new', payload={'_hub_proposal_id': proposal.id,
                       '_hub_proposal_version': 1, 'title': ['Saved work']})
    db.session.add(legacy)
    db.session.commit()
    url = f'/api/v1/workspaces/activities?year={tracking.cycle_for(proposal.call)}&compose={proposal.id}'
    compose = client.get(url).json['start']['form']
    assert compose['values']['title'] == ['Saved work']
    assert compose['approved_values']['title'] == [proposal.title]
    assert legacy.key == 'activity:new'
    client.post('/hub/activities/new', data={'proposal_id': proposal.id})
    assert legacy.key == f'activity:new:{proposal.id}:1'
    proposal.version = 2
    db.session.commit()
    assert client.get(url + '&revision=1').status_code == 409
    assert client.get(url).json['start']['saved_ids'] == []
    assert client.post('/hub/activities/new', data={'proposal_id': proposal.id, 'proposal_version': 1}).status_code == 409
    assert client.post('/hub/activities/new', data={'proposal_id': proposal.id, 'proposal_version': 2}).status_code == 302
    assert FormDraft.query.count() == 2
    assert legacy.payload['title'] == ['Saved work']


def test_documents_for_ended_activity_with_external_participant(app):
    from app.models.event import ExternalParticipant, Registration

    link = make_link(app, make_confirmed(app), status='approved')
    link.event.date = datetime.utcnow() - timedelta(days=2)
    link.event.end_date = None
    db.session.commit()
    path = f'/api/v1/workspaces/activities?year={link.event.date.year}&record={link.event_id}&detail=documents'
    coordinator = login(app.test_client(), app, 'coordinator_a')
    assert coordinator.get(path).json['selected']['detail_data']['roster'] == []
    guest = ExternalParticipant(name='Guest', id_number='PRIVATE-EXTERNAL-REFERENCE')
    db.session.add(Registration(event_id=link.event_id, external_participant=guest, status='confirmed'))
    db.session.commit()
    for role in ('coordinator_a', 'director'):
        viewer = login(app.test_client(), app, role)
        response = viewer.get(path)
        assert guest.id_number not in response.text
        details = response.json['selected']['detail_data']
        assert details['documents_locked'] and details['roster'][0]['name'] == 'Guest'
        assert [row['kind'] for row in details['evidence_decisions']
                if row['status'] == 'required'] == ['post_evaluation', 'terminal_report', 'client_survey']


def test_multiple_activities_per_proposal(app):
    proposal = make_confirmed(app)
    first = make_link(app, proposal, title='First session')
    second = make_link(app, proposal, title='Second session')
    assert first.proposal_id == second.proposal_id
    links = HubActivityLink.query.filter_by(proposal_id=proposal.id).all()
    assert len(links) == 2
    client = login(app.test_client(), app, 'coordinator_a')
    assert client.post(f'/hub/activities/{first.id}/publish').status_code == 302
    assert first.event.lifecycle_status == 'approved'
    assert second.event.lifecycle_status == 'draft'
    assert client.post(f'/hub/activities/{second.id}/publish').status_code == 409
    assert client.post('/hub/activities/new', data={'proposal_id': proposal.id}).status_code == 409
    api = f'/api/v1/workspaces/activities?year={tracking.cycle_for(proposal.call)}'
    assert not client.get(api).json['start']['proposals']
    detail = client.get('/api/v1/workspaces/activities', query_string={
        'year': second.event.date.year, 'record': second.event_id})
    assert detail.status_code == 200
    record = detail.json['selected']
    assert not record['workflow']['publish_url']
    assert 'already posted' in record['workflow']['publish_blockers'][0]
    assert client.get(api + f'&compose={proposal.id}').status_code == 404
    assert second.event.lifecycle_status == 'draft'


def test_publication_visibility_on_volunteer_surfaces(app):
    proposal = make_confirmed(app)
    link = make_link(app, proposal)
    volunteer = login(app.test_client(), app, 'volunteer')
    listing = volunteer.get('/opportunities')
    assert listing.status_code == 200
    assert b'Approved outreach' not in listing.data
    assert volunteer.get(f'/opportunities/{link.event_id}').status_code == 404
    coordinator = login(app.test_client(), app, 'coordinator_a')
    assert coordinator.get(f'/hub/activities/{link.id}', follow_redirects=True).status_code == 200
    assert coordinator.post(f'/hub/activities/{link.id}/publish').status_code == 302
    volunteer = login(volunteer, app, 'volunteer')
    assert volunteer.get(f'/opportunities/{link.event_id}').status_code == 200
    listing = volunteer.get('/opportunities')
    assert b'Approved outreach' in listing.data


def test_role_and_campus_authorization(app):
    proposal = make_confirmed(app)
    link = make_link(app, proposal)
    outsider = login(app.test_client(), app, 'coordinator_b')
    assert outsider.get(f'/hub/activities/{link.id}').status_code == 403
    assert outsider.post(f'/hub/activities/{link.id}/publish').status_code == 403
    volunteer = login(app.test_client(), app, 'volunteer')
    assert volunteer.get('/hub/activities').status_code == 403
    director = login(app.test_client(), app, 'director')
    assert director.get(f'/hub/activities/{link.id}').status_code == 403


def test_publication_gating_on_stale_or_unapproved_proposal(app):
    proposal = make_confirmed(app)
    link = make_link(app, proposal)
    client = login(app.test_client(), app, 'coordinator_a')
    assert client.get(f'/hub/activities/{link.id}', follow_redirects=True).status_code == 200
    proposal.status = 'returned'
    db.session.commit()
    response = client.post(f'/hub/activities/{link.id}/publish')
    assert response.status_code == 409
    assert link.event.lifecycle_status == 'draft'
    proposal.status = 'confirmed'
    link.proposal_version = 2
    db.session.commit()
    assert client.post(f'/hub/activities/{link.id}/publish').status_code == 409


def test_external_agency_requirement_and_tracking(app):
    proposal = make_confirmed(app)
    link = make_link(app, proposal)
    client = login(app.test_client(), app, 'coordinator_a')
    result = client.post(f'/hub/activities/{link.id}/external', data={
        'is_external_agency': '1', 'presidential_approval_reference': 'PA-2026-01',
        'presidential_approval_date': '2026-11-20',
        'endorsement_reference': 'END-01',
        'report_deadline_note': 'Report due within five working days after the activity.'})
    assert result.status_code == 302
    assert link.is_external_agency is True
    assert link.presidential_approval_reference == 'PA-2026-01'
    assert link.report_deadline_days == 5
    assert link.report_deadline_note
    bad = client.post(f'/hub/activities/{link.id}/external', data={
        'presidential_approval_date': 'not-a-date'})
    assert bad.status_code == 400
    client.post(f'/hub/activities/{link.id}/publish')
    state = tracking.tracking_state(link)
    assert state['stage'] == 'Published'
    assert state['responsible'] == 'coordinator'
    actions = WorkflowAction.query.filter_by(reference=link.reference).all()
    assert len(actions) >= 3
    assert any(row.action == 'Published activity for volunteers' for row in actions)


def test_saved_cover_survives_invalid_replacement_and_database_rollback(app, monkeypatch):
    from PIL import Image
    from sqlalchemy.exc import SQLAlchemyError

    client = login(app.test_client(), app, 'coordinator_a')
    proposal = make_confirmed(app)
    url = f'/api/v1/workspaces/activities?year={tracking.cycle_for(proposal.call)}&compose={proposal.id}'
    folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'draft-uploads'

    def save(content, name):
        form = client.get(url).json['start']['form']
        return client.post(form['action'], headers={'Accept': 'application/json'}, data=dict(
            proposal_id=proposal.id, proposal_version=proposal.version, save_draft='yes',
            posting_snapshot=form['posting_snapshot'], cover_image=(BytesIO(content), name)))

    image = Image.new('RGB', (24, 24), 'green')
    original = BytesIO()
    image.save(original, 'JPEG')

    def fail_commit():
        raise SQLAlchemyError('Interrupted save')

    with monkeypatch.context() as patch:
        patch.setattr(db.session, 'commit', fail_commit)
        failed = save(original.getvalue(), 'original.jpg')
    assert failed.status_code == 400 and 'posting' in failed.json['errors']
    assert not list(folder.iterdir()) and FormDraft.query.count() == 0
    assert save(original.getvalue(), 'original.jpg').status_code == 200
    path, = folder.iterdir()
    for data, name in [(original.getvalue(), 'wrong.png'), (b'x' * (5 * 1024 * 1024 + 1), 'large.jpg')]:
        response = save(data, name)
        assert response.status_code == 400 and response.json['errors']['cover_image']
        assert path.read_bytes() == original.getvalue()
    replacement = BytesIO()
    image.save(replacement, 'WEBP')

    with monkeypatch.context() as patch:
        patch.setattr(db.session, 'commit', fail_commit)
        assert save(replacement.getvalue(), 'replacement.webp').status_code == 400
    assert list(folder.iterdir()) == [path]
    assert path.read_bytes() == original.getvalue()
    assert client.get(url).json['start']['form']['cover'] == 'original.jpg'
    assert save(replacement.getvalue(), 'replacement.webp').status_code == 200
    new_path, = folder.iterdir()
    assert new_path != path and new_path.read_bytes() == replacement.getvalue()


def test_resume_incomplete_posting_publish_and_register(app):
    from app.models.event import Registration
    from tests.html_helpers import review_version

    proposal = make_confirmed(app)
    coordinator = login(app.test_client(), app, 'coordinator_a')
    url = f'/api/v1/workspaces/activities?year={tracking.cycle_for(proposal.call)}&compose={proposal.id}'
    headers = {'Accept': 'application/json'}
    form = coordinator.get(url).json['start']['form']
    fields = dict(proposal_id=proposal.id, proposal_version=proposal.version,
                  posting_snapshot=form['posting_snapshot'], title='Campus training')
    result = coordinator.post(form['action'], headers=headers, data=dict(fields, save_draft='yes'))
    assert result.status_code == 200 and 'redirect_url' in result.json
    assert HubActivityLink.query.count() == 0
    resumed = coordinator.get(url).json['start']['form']
    assert resumed['values']['title'] == ['Campus training']
    assert 'conducting_department' not in resumed['values']
    start = (datetime.utcnow() + timedelta(days=10)).replace(second=0, microsecond=0)
    fields.update(posting_snapshot=resumed['posting_snapshot'], date=start.isoformat(timespec='minutes'),
        end_date=(start+timedelta(hours=2)).isoformat(timespec='minutes'), location='Hall A',
        category=resumed['categories'][0], description='Community training', slots=15,
        participant_type='Volunteer', cancellation_days=2, proposal_reviewed='yes',
        sdg_ids=[goal['id'] for goal in resumed['sdgs'][:1]], capture_confirmed=resumed['capture_checks'])
    fields['pr.partnership_status'] = 'none'
    reviewed = coordinator.post(form['action'], headers=headers, data=fields)
    assert reviewed.status_code == 200, reviewed.json
    link = HubActivityLink.query.one()
    assert link.event.lifecycle_status == 'draft'
    assert link.unit == proposal.department_name
    assert coordinator.post(f'/hub/activities/{link.id}/publish').status_code == 302
    volunteer = login(app.test_client(), app, 'volunteer')
    join = f'/opportunities/register/{link.event_id}'
    assert volunteer.post(join, data=dict(accept_agreement='yes',
        review_version=review_version(volunteer, join))).status_code == 302
    assert Registration.query.filter_by(event_id=link.event_id, user_id=app.extra['users']['volunteer']).one().status == 'confirmed'


def test_posting_snapshot_rejects_stale_save_and_allows_correction(app):
    client = login(app.test_client(), app, 'coordinator_a')
    proposal = make_confirmed(app)
    url = f'/api/v1/workspaces/activities?year={tracking.cycle_for(proposal.call)}&compose={proposal.id}'
    def form():
        return client.get(url).json['start']['form']

    def post(**fields):
        return client.post('/hub/activities/new', headers={'Accept': 'application/json'},
                           data=dict(proposal_id=proposal.id, proposal_version=1, **fields))

    initial = form()['posting_snapshot']
    invalid = post(posting_snapshot=initial, title='Missing dates')
    assert invalid.status_code == 400
    snapshot = invalid.json['posting_snapshot']
    assert snapshot != initial
    assert post(posting_snapshot=snapshot, save_draft='yes', title='Current').status_code == 200
    for stale in (initial, snapshot, ''):
        assert post(posting_snapshot=stale, save_draft='yes', title='Old').status_code == 409
    assert form()['values']['title'] == ['Current']


def test_same_revision_lists_all_sessions_with_correct_year_and_status(app):
    from app.models.simple_hub import ProposalMasterlistItem
    client = login(app.test_client(), app, 'coordinator_a')
    proposal = make_confirmed(app)
    proposal.call.year = 2026
    batch = ProposalMasterlist(reference='ML-MULTI', call_id=proposal.call_id,
                               campus_id=proposal.campus_id, status='confirmed')
    db.session.add(batch)
    db.session.flush()
    db.session.add(ProposalMasterlistItem(masterlist_id=batch.id, proposal_id=proposal.id, proposal_version=1))
    db.session.commit()
    base = '/api/v1/workspaces/activities?year=2026'
    snapshot = client.get(base + f'&compose={proposal.id}').json['start']['form']['posting_snapshot']
    first = make_link(app, proposal, title='Opening session')
    second = make_link(app, proposal, status='approved', title='Follow-up')
    for index, link in enumerate([first, second]):
        link.event.date = datetime(2027 + index, 5, 1, 9)
        link.event.end_date = link.event.date + timedelta(hours=2)
    db.session.commit()
    retry = client.post('/hub/activities/new', headers={'Accept': 'application/json'},
                        data=dict(proposal_id=proposal.id, proposal_version=1, posting_snapshot=snapshot,
                                  proposal_reviewed='yes'))
    assert retry.status_code == 409 and HubActivityLink.query.count() == 2
    assert client.get(base + f'&compose={proposal.id}').status_code == 404
    assert not client.get(base).json['start']['proposals']
    root = '/api/v1/workspaces/proposals?year=2026&tab='
    detail = client.get(root + f'submissions&record={proposal.id}').json['selected']
    item = client.get(root + f'masterlist&record={batch.id}').json['selected']['items'][0]
    assert item['activities'] == detail['activities']
    assert not item['compose_url'] and not detail['compose_url']
    assert [row['label'] for row in item['activities']] == ['Resume draft', 'View published activity']
    for row, link in zip(item['activities'], [first, second]):
        assert f'year={link.event.date.year}' in row['url']
        assert client.get('/api/v1' + row['url']).json['selected']['id'] == link.event_id
