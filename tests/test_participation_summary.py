from datetime import datetime

import pytest

from app.models import db
from app.models.event import Attendance, ExternalParticipant, Registration
from tests.test_consolidated_reports import app, login, make_event


def participation_case(app):
    activity = make_event(app, 'Service workshop')
    for index, (status, mark) in enumerate([
        ('confirmed', 'absent'), ('confirmed', 'excused'), ('confirmed', None),
        ('pending', None), ('completed', 'present'), ('cancelled', 'present'),
    ]):
        row = Registration(event_id=activity.id, status=status,
                           external_participant=ExternalParticipant(
                               id_number=f'EX-{index}', name=f'Guest {index}'))
        db.session.add(row)
        db.session.flush()
        if mark:
            db.session.add(Attendance(event_id=activity.id, registration_id=row.id, status=mark))
    db.session.commit()
    return activity


@pytest.mark.parametrize('role', ['director', 'coordinator_a'])
def test_participation_summary(app, monkeypatch, role):
    activity = participation_case(app)
    now = datetime(2026, 11, 11, 17, 1)
    monkeypatch.setattr('app.routes.api_v1_activities.local_now', lambda: now)
    client = login(app.test_client(), app, role)
    path = f'/api/v1/workspaces/activities?year=2026&record={activity.id}&detail='
    for detail in ('participants', 'attendance'):
        response = client.get(path + detail + '&roster=all&roster_view=interactive')
        data = response.json['selected']['detail_data']
        assert data['summary']['registered'] == 6
        assert data['summary']['present'] == 2
        if role == 'director':
            assert data['aggregate_only'] and not data['registrations']
            assert data['total'] == 6 and data['pages'] == 1 and not data['submit_url']
            assert 'Guest ' not in response.text
        if detail == 'attendance':
            assert data['attendance_counts'] == dict(unmarked=2, present=2, absent=1, excused=1)
            if role == 'coordinator_a':
                assert sum(row['certificate_eligible'] for row in data['registrations']) == 2
        assert data['summary']['certificate_eligible'] == 2
    activity.lifecycle_status = 'cancelled'
    db.session.commit()
    cancelled = client.get(path + 'participants').json['selected']['detail_data']
    assert cancelled['summary']['certificate_eligible'] == 0


def test_eligibility_follows_saved_participation(app, monkeypatch):
    activity = make_event(app)
    Registration.query.filter_by(event_id=activity.id).one().status = 'confirmed'
    db.session.commit()
    now = datetime(2026, 11, 11, 16, 59)
    monkeypatch.setattr('app.routes.api_v1_activities.local_now', lambda: now)
    client = login(app.test_client(), app, 'coordinator_a')
    path = f'/api/v1/workspaces/activities?year=2026&record={activity.id}&detail=participants'
    def eligible():
        data = client.get(path).json['selected']['detail_data']
        assert data['summary']['certificate_eligible'] == int(data['registrations'][0]['certificate_eligible'])
        return data['registrations'][0]['certificate_eligible']
    assert not eligible()
    now = activity.end_date
    assert eligible()
    Attendance.query.filter_by(event_id=activity.id).one().status = 'absent'
    db.session.commit()
    assert not eligible()
    assert login(app.test_client(), app, 'coordinator_b').get(path).status_code == 404
