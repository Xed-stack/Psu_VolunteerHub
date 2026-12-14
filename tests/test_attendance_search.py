from datetime import timedelta
import json

from app.services.activity_workflow import local_now
from urllib.parse import parse_qs, urlsplit

from app.models import db
from app.models.event import Attendance, Event, ExternalParticipant, Registration
from tests.test_app import app, client, _create_user, _login_as


def test_attendance_search_filters_pages_and_save(app, client):
    coordinator = _create_user(app, email='roster-coordinator@test.com',
                               role='coordinator', campus_id=1)
    volunteer = _create_user(app, email='roster-student@test.com',
                             name='Campus Needle', campus_id=1)
    _login_as(client, coordinator)
    with app.app_context():
        activity = Event.query.filter_by(title='Youth Coding Mentor').one()
        activity.date = local_now() - timedelta(minutes=10)
        activity.end_date = activity.date + timedelta(hours=2)
        activity.lifecycle_status = 'approved'
        event_id = activity.id
        for index in range(16):
            person = ExternalParticipant(id_number=f'ROSTER-{index:02}',
                                         name=f'Roster Person {index:02}',
                                         email=f'roster-{index}@example.com')
            db.session.add(person)
            db.session.flush()
            registration = Registration(event_id=event_id,
                external_participant_id=person.id, status='confirmed')
            db.session.add(registration)
            db.session.flush()
            if index == 15:
                target_id = registration.id
                db.session.add(Attendance(registration_id=registration.id,
                    event_id=event_id, status='absent'))
        db.session.add(Registration(event_id=event_id, user_id=volunteer, status='confirmed'))
        db.session.commit()

    path = f'/attendance?event_id={event_id}'
    def page(**filters):
        query = dict(year=local_now().year, record=event_id, detail='attendance', roster='all', **filters)
        return client.get('/api/v1/workspaces/activities', query_string=query).json['selected']['detail_data']

    first = page()
    assert len(first['registrations']) == 5 and first['pages'] == 4 and first['total'] == 17
    last = page(roster_q='Roster', detail_page=4)
    assert len(last['registrations']) == 2 and last['roster_q'] == 'Roster'
    for query in ('Person 15', 'roster-15@example.com', 'ROSTER-15'):
        found = page(roster_q=query, attendance_status='absent')
        assert found['total'] == 1 and found['registrations'][0]['name'] == 'Roster Person 15'
    assert page(roster_q='Campus Needle')['total'] == 1
    unmarked = page(attendance_status='unmarked')
    assert unmarked['total'] == 16
    assert all(row['id'] != target_id for row in unmarked['registrations'])
    assert page(roster_q='%')['total'] == 0
    response = client.post(path + '&volunteer_search=ROSTER-15&attendance_status=absent',
        data={'event_id': event_id, 'roster': 'all',
              'attendance_changes': json.dumps([[target_id, 'present', 'absent']])},
        headers={'Accept': 'application/json'})
    assert response.status_code == 200
    query = parse_qs(urlsplit(response.json['redirect_url']).query)
    assert query['roster_q'] == ['ROSTER-15']
    assert query['attendance_status'] == ['absent']
    with app.app_context():
        assert db.session.get(Registration, target_id).attendance_record.status == 'present'
        assert Attendance.query.filter_by(event_id=event_id).count() == 1
