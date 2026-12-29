"""Phase C public states, workspace state wiring and responsive structure checks."""
import io
import re
from datetime import datetime, timedelta

import pytest
from flask import g

from app import create_app
from app.models import db
from app.models.event import Campus
from app.models.user import User
from app.models.simple_hub import CallMemorandum, DepartmentProposal, ProposalCall


@pytest.fixture
def app(tmp_path):
    instance = create_app('testing')
    instance.config['PRIVATE_UPLOAD_FOLDER'] = str(tmp_path)
    instance.config['SERVER_NAME'] = 'localhost'
    with instance.app_context():
        db.create_all()
        campuses = Campus.query.order_by(Campus.id).limit(2).all()
        users = {}
        for key, role in (('director', 'director'), ('coordinator', 'coordinator')):
            user = User(name=key, email=f'{key}@test.com', role=role,
                        campus_id=campuses[0].id, sex='male')
            user.set_password('a-strong-password')
            db.session.add(user)
            db.session.flush()
            users[key] = user.id
        memo = CallMemorandum(reference='MEM-PC', title='2026 call', year=2026,
            target_campuses=[campuses[0].id],
            document={'path': 'memo.pdf', 'name': 'memo.pdf'}, status='released')
        db.session.add(memo)
        db.session.flush()
        call = ProposalCall(reference='CALL-PC', memorandum_id=memo.id, year=2026,
            campus_id=campuses[0].id, opens_at=datetime.utcnow() - timedelta(days=1),
            deadline_at=datetime.utcnow() + timedelta(days=3),
            public_token='phase-c-token', is_open=True, campus_commitment=8)
        db.session.add(call)
        db.session.commit()
        instance.extra = dict(users=users, call_id=call.id, token=call.public_token)
        yield instance


def login(client, app, key):
    g.pop('_login_user', None)
    user = db.session.get(User, app.extra['users'][key])
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
        session['auth_version'] = user.auth_version
    return client


def test_public_form_has_states_and_fixed_context(app):
    client = app.test_client()
    body = client.get(f"/public/proposals/{app.extra['token']}").get_data(as_text=True)
    assert 'data-submit-state' in body and 'aria-live="polite"' in body
    assert 'autocomplete="email"' in body and 'spellcheck="false"' in body
    assert 'Campus:' in body and 'Planning year: 2026' in body
    assert '<input name="campus"' not in body and '<input name="year"' not in body


def test_public_validation_failure_and_receipt(app):
    client = app.test_client()
    url = f"/public/proposals/{app.extra['token']}"
    failed = client.post(url, data={'department_name': '', 'proponent': '',
                                    'contact': '', 'email': 'nope'})
    text = failed.get_data(as_text=True)
    assert failed.status_code == 200
    assert 'Submission not saved' in text and 'role="alert"' in text
    good = client.post(url, data={
        'title': 'Outreach', 'planning_alignment': 'Extension Agenda',
        'department_name': 'Office A', 'proponent': 'Juan', 'contact': '123',
        'email': 'a@psu.edu',
        'proposal': (io.BytesIO(b'%PDF-1.4 sample'), 'proposal.pdf')},
        content_type='multipart/form-data')
    body = good.get_data(as_text=True)
    assert good.status_code == 200
    assert 'Submission Received' in body and 'Saved.' in body
    receipt = DepartmentProposal.query.first()
    status = client.get(f"/public/proposals/status/{receipt.receipt_token}").get_data(as_text=True)
    assert 'Current state:' in status and 'Version 1' in status


def test_closed_state_names_next_action(app):
    call = db.session.get(ProposalCall, app.extra['call_id'])
    call.is_open = False
    db.session.commit()
    response = app.test_client().get(f"/public/proposals/{app.extra['token']}")
    body = response.get_data(as_text=True)
    assert 'Submission Unavailable' in body, (response.status_code, body[:400])
    assert 'contact your campus Coordinator' in body
    assert 'Planning year 2026' in body


@pytest.mark.parametrize('path,token', [
    ('/workspaces/annual', '/workspaces/annual?tab=submissions&year=2026&call_id=1'),
    ('/workspaces/activities', '/workspaces/activities?tab=documents&year=2026'),
    ('/workspaces/reports', '/workspaces/reports?tab=analytics&year=2026&campus_id=1'),
])
def test_workspace_tabs_preserve_filters(app, path, token):
    client = login(app.test_client(), app, 'coordinator')
    body = client.get(token).get_data(as_text=True)
    assert body.count('aria-current="page"') >= 1
    assert 'year=2026' in body
    from tests.html_helpers import parse_html
    root_id = {'/workspaces/annual': 'proposals-root', '/workspaces/activities': 'activities-root',
               '/workspaces/reports': 'analytics-root'}[path]
    attrs = parse_html(body).one('div', id=root_id).attrs
    assert attrs.get('data-year', attrs.get('data-default-year')) == '2026'
    assert attrs['data-role'] == 'coordinator'
    if path == '/workspaces/annual':
        assert attrs['data-initial-tab'] == 'submissions'
    assert not re.search(r'<dialog(?!\s+class="session-idle")', body)


def test_one_contextual_panel_and_no_dialogs(app):
    client = login(app.test_client(), app, 'director')
    for path in ('/workspaces/home', '/workspaces/annual', '/workspaces/activities',
                 '/workspaces/reports'):
        body = client.get(path).get_data(as_text=True)
        assert body.count('class="panel workspace-context"') <= 1
        assert not re.search(r'<dialog(?!\s+class="session-idle")', body)
