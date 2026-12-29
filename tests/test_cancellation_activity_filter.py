from app.models import db
from app.models.event import Event, Registration, ExternalParticipant, CancellationRequest
from tests.test_app import app, client, _create_user, _login_as


def test_cancellation_activity_filter_preserves_scope_and_review(app, client):
    uid = _create_user(app, role='coordinator', campus_id=1)
    _login_as(client, uid)
    with app.app_context():
        activities = Event.query.filter_by(campus_id=1).order_by(Event.id).all()
        selected, other, empty = [item.id for item in activities[:3]]
        outside = Event.query.filter_by(campus_id=2).first().id
        for index, event_id in enumerate([selected] * 26 + [other, outside]):
            person = ExternalParticipant(id_number=f'CANCEL-{index}', name=f'Cancel Person {index}')
            db.session.add(person)
            db.session.flush()
            registration = Registration(event_id=event_id, external_participant_id=person.id,
                                        status='confirmed')
            db.session.add(registration)
            db.session.flush()
            cancellation = CancellationRequest(registration_id=registration.id,
                                               reason='Academic Conflict')
            db.session.add(cancellation)
            db.session.flush()
            if index == 0:
                request_id = cancellation.id
        db.session.commit()
    path = '/coordinator/cancellation-requests'
    for value in (selected, other, outside, empty, 'invalid'):
        response = client.get(path, query_string={'event_id': value}, follow_redirects=True)
        assert response.status_code == 200 and response.request.path == '/workspace/activities'
        assert 'Cancel Person' not in response.text
    with app.app_context():
        before = [(row.id, row.status) for row in CancellationRequest.query.order_by(CancellationRequest.id)]
    response = client.post(path, query_string={'event_id': selected},
                           data={'request_id': request_id, 'decision': 'approved'})
    assert response.status_code == 302 and response.location == '/workspace/activities'
    with app.app_context():
        assert [(row.id, row.status) for row in CancellationRequest.query.order_by(CancellationRequest.id)] == before
