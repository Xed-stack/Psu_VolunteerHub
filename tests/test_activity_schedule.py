from datetime import datetime, timedelta

import pytest

from app.models import db
from app.models.event import Event
from tests.test_consolidated_reports import app, login, make_event


def test_signed_out_activity_api_returns_login_url(app):
    response = app.test_client().get('/api/v1/workspaces/activities', headers={'Accept': 'application/json'})
    assert response.status_code == 401
    assert response.json['sign_in_url'] == '/auth/login'
    assert response.headers['Cache-Control'] == 'no-store'


@pytest.mark.parametrize('role', ['director', 'coordinator_a'])
def test_schedule_filters_and_completion(app, role, monkeypatch):
    now = datetime(2026, 11, 11, 16, 59)
    monkeypatch.setattr('app.routes.api_v1_activities.local_now', lambda: now)
    active = make_event(app, 'Workshop')
    cancelled = make_event(app, 'Cancelled', attendance=False, evidence=False)
    cancelled.lifecycle_status = 'cancelled'
    cancelled.end_date = now - timedelta(hours=1)
    cancelled.category = 'Education'
    incomplete = make_event(app, 'Missing end', attendance=False, evidence=False)
    incomplete.end_date = None
    db.session.commit()
    client = login(app.test_client(), app, role)
    url = '/api/v1/workspaces/activities?year=2026&tab='
    assert not client.get(url + 'past').json['items']
    data = client.get(url + 'ongoing&category=Environment').json
    assert data['categories'] == ['Education', 'Environment']
    assert [row['id'] for row in data['items']] == [active.id]
    assert data['schedule_transition_ms'] == 60001
    rows = {row['id']: row for row in client.get(url + 'all').json['items']}
    assert rows[cancelled.id]['readiness']['schedule'] == 'cancelled'
    assert rows[incomplete.id]['readiness']['schedule'] == 'unknown'
    assert rows[incomplete.id]['readiness']['needs_action']
    now = active.end_date
    data = client.get(url + f'past&record={active.id}&detail=results').json
    assert [row['id'] for row in data['items']] == [active.id]
    assert data['selected']['readiness']['ready']
    assert data['schedule_transition_ms'] is None
    assert not client.get(url + 'ongoing').json['items']


@pytest.mark.parametrize('role', ['director', 'coordinator_a'])
def test_older_activities_remain_reachable_within_scope(app, role):
    oldest = make_event(app, 'Oldest')
    db.session.add_all(Event(title=f'Activity {index}', description='Workshop',
                             date=oldest.date, end_date=oldest.end_date, category='Environment',
                             lifecycle_status='approved', campus_id=oldest.campus_id)
                       for index in range(250))
    db.session.commit()
    client = login(app.test_client(), app, role)
    url = f'/api/v1/workspaces/activities?year=2026&campus={oldest.campus_id}&batch=2'
    data = client.get(url).json
    assert data['batch'] == 2 and data['offset'] == 250 and data['total'] == 251
    assert [row['id'] for row in data['items']] == [oldest.id]
    empty = client.get(url + '&category=Education').json
    assert empty['batch'] == 1 and empty['offset'] == 0 and empty['total'] == 0
