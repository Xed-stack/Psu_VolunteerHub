from datetime import timedelta

from tests.test_consolidated_reports import app, login, make_event
from app.models import db
from app.models.event import Attendance
from app.services.activity_workflow import local_now


def test_readiness_requires_publication_end_time_and_all_gaps(app):
    event = make_event(app)
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/api/v1/workspaces/activities?year={event.date.year}&record={event.id}&detail=results'
    selected = client.get(url).json['selected']
    ready = selected['readiness']
    assert ready['ready'] and ready['section'] == 'results'
    handoff = selected['workflow']['report_preparation_url']
    assert 'year=2026' in handoff and 'quarter=4' in handoff
    assert client.get(handoff).status_code == 200
    attendance = Attendance.query.filter_by(event_id=event.id).one()
    attendance.status = 'absent'
    db.session.commit()
    assert client.get(url).json['selected']['readiness']['ready']  # Zero present is not an attendance gap.
    event.end_date = None
    db.session.commit()
    assert not client.get(url).json['selected']['readiness']['ready']
    assert client.get(url).json['selected']['workflow']['report_preparation_url'] is None
    event.date = local_now() + timedelta(days=2)
    event.end_date = event.date + timedelta(days=1)
    event.lifecycle_status = 'draft'
    db.session.commit()
    url = f'/api/v1/workspaces/activities?year={event.date.year}&record={event.id}&detail=results'
    response = client.get(url)
    assert not response.json['selected']['readiness']['ready']
    assert response.json['selected']['readiness']['action'] == 'Review & publish'


def test_cancelled_activity_has_no_delivery_actions_and_is_not_ready(app):
    event = make_event(app)
    event.lifecycle_status = 'cancelled'
    event.cancellation_reason = 'Weather advisory'
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    payload = client.get(f'/api/v1/workspaces/activities?year=2026&record={event.id}&detail=documents').json
    selected = payload['selected']
    assert selected['readiness']['cancelled'] and not selected['readiness']['ready']
    assert selected['readiness']['gaps'] == 0
    assert selected['readiness']['action'] == 'View cancellation'
    assert selected['readiness']['cancellation_reason'] == 'Weather advisory'
    assert selected['workflow']['report_preparation_url'] is None
    assert selected['detail_data']['upload_url'] is None
    assert selected['detail_data']['announcement_url'] is None
    other = login(app.test_client(), app, 'coordinator_b')
    assert other.get(f'/api/v1/workspaces/activities?year=2026&record={event.id}').status_code == 404


def test_missing_attendance_and_evidence_have_distinct_destinations(app, monkeypatch):
    monkeypatch.setitem(app.config, 'ATTENDANCE_DEFAULTS_EFFECTIVE_FROM', '2026-12-01T00:00:00+08:00')
    event = make_event(app, attendance=False, evidence=False)
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/api/v1/workspaces/activities?year=2026&record={event.id}'
    assert client.get(url).json['selected']['readiness']['section'] == 'attendance'
    from app.models.event import Registration
    registration = Registration.query.filter_by(event_id=event.id).one()
    db.session.add(Attendance(registration_id=registration.id, event_id=event.id,
        user_id=registration.user_id, status='absent'))
    db.session.commit()
    readiness = client.get(url).json['selected']['readiness']
    assert not readiness['ready'] and readiness['section'] == 'documents'


def test_attendance_json_save_preserves_existing_window_rules(app, monkeypatch):
    from app.models.event import Registration
    from datetime import datetime
    now = datetime(2026, 11, 22, 17)
    for module in ('app.routes.coordinator', 'app.services.activity_workflow', 'app.routes.api_v1_activities'):
        monkeypatch.setattr(module + '.local_now', lambda: now)
    event = make_event(app, attendance=False)
    event.date = now - timedelta(hours=1)
    event.end_date = now + timedelta(hours=1)
    db.session.commit()
    registration = Registration.query.filter_by(event_id=event.id).one()
    client = login(app.test_client(), app, 'coordinator_a')
    with app.test_request_context():
        from flask import url_for
        endpoint = url_for('coordinator.attendance')
    data = {'event_id': event.id, 'registration_id': registration.id, 'status': 'absent'}
    response = client.post(endpoint, data=data, headers={'Accept': 'application/json'})
    assert response.status_code == 200 and 'redirect_url' in response.json
    assert not client.get(f'/api/v1/workspaces/activities?year=2026&record={event.id}').json['selected']['readiness']['ready']
    data['original_status'] = 'absent'
    now = datetime(2026, 11, 22, 23, 59, 59)
    assert client.post(endpoint, data=data, headers={'Accept': 'application/json'}).status_code == 200
    now += timedelta(seconds=1)
    response = client.post(endpoint, data=data, headers={'Accept': 'application/json'})
    assert response.status_code == 409 and 'midnight' in response.json['error']


def test_edit_snapshot_keeps_real_values_and_existing_permission_rules(app):
    from app.models.event import Registration
    event = make_event(app)
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/api/v1/workspaces/activities?year=2026&record={event.id}&detail=summary'
    edit = client.get(url).json['selected']['workflow']['edit']
    assert edit['date'] == event.date.isoformat()
    assert edit['end_date'] == event.end_date.isoformat()
    assert edit['readonly_reason']
    assert edit['registrations'] == Registration.query.filter_by(event_id=event.id).count()
    assert client.post(edit['action'], data={}, headers={'Accept': 'application/json'}).status_code == 409
    next_year = max(local_now().year, event.date.year) + 1
    event.date = event.date.replace(year=next_year, month=1, day=2)
    event.end_date = event.date + timedelta(hours=2)
    db.session.commit()
    assert client.get(url).status_code == 404
    url = f'/api/v1/workspaces/activities?year={event.date.year}&record={event.id}&detail=summary'
    assert client.get(url).json['selected']['workflow']['edit']['readonly_reason'] is None
    event.lifecycle_status = 'cancelled'
    db.session.commit()
    frozen = client.get(url).json['selected']['workflow']['edit']
    assert 'Cancelled' in frozen['readonly_reason']
    assert client.post(frozen['action'], data={}, headers={'Accept': 'application/json'}).status_code == 409
    other = login(app.test_client(), app, 'coordinator_b')
    assert other.get(url).status_code == 404


def test_report_handoff_distinguishes_draft_and_frozen_membership(app):
    from tests.test_consolidated_reports import make_report
    from app.services.hub_reports import build_frozen

    included = make_event(app)
    late = make_event(app)
    report = make_report(app, events=[included])
    client = login(app.test_client(), app, 'coordinator_a')

    def readiness(event):
        url = f'/api/v1/workspaces/activities?year=2026&record={event.id}&detail=results'
        return client.get(url).json['selected']['readiness']

    assert readiness(included)['report_label'] == 'Open draft'
    assert readiness(late)['report_label'] == 'Add to draft'
    report.status = 'endorsed'
    report.frozen = build_frozen(report)
    db.session.commit()
    assert 'included in the frozen' in readiness(included)['report_note']
    assert 'outside the frozen' in readiness(late)['report_note']
    assert readiness(late)['report_label'] == 'View frozen report'


def test_edit_counts_occupied_slots_and_rejects_stale_venue(app):
    from app.models.event import ExternalParticipant, Registration, SdgGoal

    event = make_event(app, attendance=False)
    event.date = (local_now() + timedelta(days=14)).replace(second=0, microsecond=0)
    event.end_date = event.date + timedelta(hours=1)
    event.location = 'Hall A'
    event.slots = 1
    withdrawn = Registration.query.filter_by(event_id=event.id).one()
    withdrawn.status = 'cancelled'
    replacement = Registration(event_id=event.id, status='confirmed',
                               external_participant=ExternalParticipant(id_number='replacement'))
    waiting = Registration(event_id=event.id, status='pending',
                           external_participant=ExternalParticipant(id_number='waiting'))
    db.session.add_all([replacement, waiting])
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/api/v1/workspaces/activities?year={event.date.year}&record={event.id}'

    def form():
        return client.get(url).json['selected']['workflow']['edit']

    def save(action, **changes):
        fields = dict(title=event.title, description=event.description, category=event.category,
                      slots=1, location='Hall A', date=event.date.isoformat(),
                      end_date=event.end_date.isoformat(), aop_goals_present='1',
                      sdg_ids=[s.id for s in SdgGoal.query.limit(1)])
        return client.post(action, headers={'Accept': 'application/json'}, data={**fields, **changes})

    original = form()
    assert original['registrations'] == 1
    assert save(original['action'], location='Hall C').status_code == 200
    assert withdrawn.status == 'cancelled' and replacement.status == 'confirmed'
    stale = save(original['action'], title='Older edit')
    assert stale.status_code == 400 and 'Reload' in stale.json['error']
    assert event.location == 'Hall C' and event.title == 'Activity'
    current = form()
    assert save(current['action'], location='Hall C', title='Revised').status_code == 200
    assert save(current['action'], location='Hall C', title='Older edit').status_code == 400
    assert event.title == 'Revised'
    event.slots = 2
    waiting.status = 'completed'
    db.session.commit()
    full = form()
    assert full['registrations'] == 2
    rejected = save(full['action'])
    assert rejected.status_code == 400 and '2' in rejected.json['error']
    assert event.slots == 2 and event.location == 'Hall C'


def test_venue_notices_are_scoped_and_combined_with_schedule_changes(app):
    from app.models.event import Registration, SdgGoal, ExternalParticipant
    from app.models.notification import Notification
    from app.models.user import User

    event = make_event(app, attendance=False)
    event.date = (local_now() + timedelta(days=14)).replace(second=0, microsecond=0)
    event.end_date = event.date + timedelta(hours=1)
    event.cancellation_deadline = event.date - timedelta(days=2)
    event.location = 'Hall A'
    confirmed = Registration.query.filter_by(event_id=event.id).one()
    confirmed.status = 'confirmed'
    for status in ('pending', 'cancelled', 'completed'):
        user = User(name=status, email=f'{status}@test.invalid', role='volunteer',
                    campus_id=event.campus_id, password_hash='unused')
        db.session.add(user)
        db.session.flush()
        if status == 'pending':
            pending_id = user.id
        db.session.add(Registration(event_id=event.id, user_id=user.id, status=status))
    db.session.add(Registration(event_id=event.id, status='confirmed',
                                external_participant=ExternalParticipant(id_number='external')))
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')

    def save(location, days=0):
        url = f'/api/v1/workspaces/activities?year={event.date.year}&record={event.id}'
        action = client.get(url).json['selected']['workflow']['edit']['action']
        start = event.date + timedelta(days=days)
        return client.post(action, headers={'Accept': 'application/json'}, data=dict(
            title=event.title, description=event.description, category=event.category, slots=10,
            location=location, date=start.isoformat(), end_date=(start + timedelta(hours=1)).isoformat(),
            cancellation_days=2, sdg_ids=[s.id for s in SdgGoal.query.limit(1)]))

    notes = Notification.query.filter_by(related_event_id=event.id)
    assert save('Hall C').status_code == 200
    assert sorted(n.user_id for n in notes) == sorted([confirmed.user_id, pending_id])
    assert all('Hall A' in n.message and 'Hall C' in n.message for n in notes)
    assert save(' Hall C ').status_code == 200
    assert notes.count() == 2
    assert save('', days=1).status_code == 200
    combined = notes.filter_by(notification_type='activity_rescheduled').all()
    assert notes.count() == 4 and len(combined) == 2
    assert all('Hall C' in n.message and 'Location not provided' in n.message
               and 'New schedule' in n.message for n in combined)
    other = login(app.test_client(), app, 'coordinator_b')
    assert other.post(f'/coordinator/events/{event.id}/edit').status_code == 403
    assert notes.count() == 4


def test_schedule_changes_reject_stale_actions_and_preserve_attendance(app):
    from datetime import datetime
    from app.models.event import Registration, SdgGoal
    from app.models.notification import Notification

    event = make_event(app, attendance=False)
    event.date = datetime(local_now().year + 1, 12, 31, 9)
    event.end_date = event.date + timedelta(hours=1)
    registration = Registration.query.filter_by(event_id=event.id).one()
    registration.status = 'confirmed'
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')

    def workflow():
        path = f'/api/v1/workspaces/activities?year={event.date.year}&record={event.id}'
        return client.get(path).json['selected']['workflow']

    def edit(form, start, days=2):
        return client.post(form['edit']['action'], headers={'Accept': 'application/json'}, data=dict(
            title=event.title, description=event.description, category=event.category, slots=10,
            date=start.isoformat(), end_date=(start + timedelta(hours=1)).isoformat(), cancellation_days=days,
            sdg_ids=[s.id for s in SdgGoal.query.limit(1)], aop_goals_present='1'))

    assert edit(workflow(), event.date, days=3).status_code == 200
    assert edit(workflow(), event.date, days=3).status_code == 200
    deadline_notice = Notification.query.filter_by(user_id=registration.user_id, related_event_id=event.id,
                                                   notification_type='withdrawal_deadline_changed').one()
    assert event.cancellation_deadline.strftime('%d %b %Y') in deadline_notice.message
    before = workflow()
    original = event.date
    moved = original + timedelta(days=1)
    assert edit(before, moved).status_code == 200
    assert edit(before, original).status_code == 400
    assert client.post(before['cancel_url'], data={'reason': 'Stale request'}).status_code == 409
    assert event.date == moved and registration.status == 'confirmed'
    current = workflow()
    db.session.add(Attendance(registration_id=registration.id, event_id=event.id,
                              user_id=registration.user_id, status='present'))
    db.session.commit()
    assert edit(current, moved + timedelta(days=1)).status_code == 400
    assert event.date == moved
    assert edit(current, moved).status_code == 200
    assert client.post(current['cancel_url'], data={'reason': 'Weather'}).status_code == 302
    assert registration.status == 'cancelled'
    assert Attendance.query.filter_by(event_id=event.id).one().status == 'present'
    notice = Notification.query.filter_by(user_id=registration.user_id, related_event_id=event.id,
                                           notification_type='activity_rescheduled').one()
    assert original.strftime('%d %b %Y') in notice.message and moved.strftime('%d %b %Y') in notice.message
