"""Rollover, duplicate imports and attendance integrity in an isolated application."""
import io
import json
from datetime import datetime, timedelta

from app.models import db
from app.models.event import Attendance, ExternalParticipant, Registration
from app.models.simple_hub import CallMemorandum, ProposalCall, HubReportItem
from app.models.workspace import ExternalGroup
from app.services import hub_reports, hub_tracking
from tests.hub_test_helpers import login
from tests.test_workflow_efficiency import draft, mixed_event


def test_cycle_rollover_and_inherited_year(hub, monkeypatch):
    with hub.app_context():
        now = datetime(2029, 1, 1, 0, 5)
        for module in ('app.routes.workspaces', 'app.routes.api_v1_proposals', 'app.routes.simple_hub',
                       'app.routes.api_v1_reports', 'app.routes.auth', 'app.services.hub_tracking'):
            monkeypatch.setattr(module + '.local_now', lambda: now)
        client = login(hub.test_client(), hub, 'director')
        result = client.post('/hub/calls/new', data=dict(title='Annual priorities', university_target='15'))
        assert result.status_code == 302
        memo = CallMemorandum.query.one()
        assert memo.year == 2029 and memo.reference.startswith('MEM-2029-')
        call = ProposalCall.query.filter_by(memorandum_id=memo.id).first()
        assert call.reference.startswith('CALL-2029-')
        call.year = None
        call.created_at = datetime(2028, 12, 15)
        db.session.commit()
        assert ProposalCall.query.filter(hub_tracking.call_cycle() == 2028).count() == 0
        assert hub_tracking.cycle_for(call) == 2029
        assert client.get('/api/v1/workspaces/proposals').json['next_annual_call']['year'] == 2030
        assert '2030' in client.get('/hub/calls/new?year=2030').text
        overview = client.get('/workspace/overview?year=2029').text
        assert 'Annual Call for 2030' in overview and '2029 Pangasinan State University' in overview
        assert 'Annual Call for 2029' not in client.get('/workspace/overview?year=2028').text
        options = client.get('/api/v1/workspaces/analytics?year=2032').json['year_options']
        assert {2029, 2031, 2032, 2033}.issubset(options)
        assert len(options) == len(set(options))
        assert client.post('/hub/calls/new', data=dict(
            title='Next cycle', year=2030, university_target='16')).status_code == 302
        assert not client.get('/api/v1/workspaces/proposals?year=2029').json['next_annual_call']
        memo.year = None
        memo.released_at = datetime(2028, 12, 31, 16)
        db.session.commit()
        assert hub_tracking.cycle_for(call) == 2029
        assert ProposalCall.query.filter_by(id=call.id).filter(hub_tracking.call_cycle() == 2029).one()
        memo.released_at -= timedelta(seconds=1)
        db.session.commit()
        assert hub_tracking.cycle_for(call) == 2028
        assert ProposalCall.query.filter_by(id=call.id).filter(hub_tracking.call_cycle() == 2028).one()


def test_repeat_uploads_abort_whole_batch_before_marks(hub):
    with hub.app_context():
        event, internal, _ = mixed_event(hub)
        client = login(hub.test_client(), hub, 'coordinator_l')
        path = f'/workspace/activities/{event.id}/external/new'
        headers = {'Accept': 'application/json'}
        def upload(raw):
            return client.post(path, headers=headers, data={
                'roster_file': (io.BytesIO(raw.encode()), 'roster.csv'), 'mark_present': 'yes'})

        assert upload('Alex,shared@example.org\nOther, SHARED@example.org ').status_code == 409
        assert upload('Alex   Smith\nalex smith').status_code == 409
        assert upload('New participant\n  VISITOR  ').status_code == 409
        assert upload('PSU person,' + internal.user.email).status_code == 409
        assert not ExternalGroup.query.count()
        assert not Attendance.query.count()
        rows = 'Alex,alex@example.org\nAlex,another@example.org'
        assert upload(rows).status_code == 200
        assert upload(rows).status_code == 409
        retry = client.post(path, data={'roster': 'New person\nAlex, ALEX@example.org'}, headers=headers)
        assert retry.status_code == 409 and 'Row 2' in retry.json['errors']['roster']
        assert Registration.query.filter_by(event_id=event.id).count() == 4
        assert ExternalGroup.query.count() == 1
        assert Attendance.query.filter_by(event_id=event.id).count() == 2
        row = ExternalParticipant.query.filter_by(email='alex@example.org').one()
        row.registrations[0].status = 'cancelled'
        db.session.commit()
        assert upload('Alex,alex@example.org').status_code == 200


def test_existing_duplicate_marks_cannot_inflate_endorsement(hub):
    with hub.app_context():
        event, internal, _ = mixed_event(hub)
        person = ExternalParticipant(name='Guest', email=internal.user.email.upper(), id_number='guest-copy')
        db.session.add(person)
        db.session.flush()
        guest = Registration(event_id=event.id, external_participant_id=person.id, status='confirmed')
        db.session.add(guest)
        db.session.commit()
        client = login(hub.test_client(), hub, 'coordinator_l')
        marks = [[guest.id, 'present', ''], [internal.id, 'present', '']]
        response = client.post('/attendance', data={'event_id': event.id, 'roster': 'all',
            'attendance_changes': json.dumps(marks)}, headers={'Accept': 'application/json'})
        assert response.status_code == 409
        assert not Attendance.query.count()
        for reg in (guest, internal):
            db.session.add(Attendance(event_id=event.id, registration_id=reg.id, status='present'))
        report = draft(hub)
        report.year = event.date.year
        report.quarter = (event.date.month - 1) // 3 + 1
        db.session.add(HubReportItem(report_id=report.id, activity_id=event.id, category='Community'))
        db.session.commit()
        assert 'share an email' in hub_reports.endorsement_issue(report, event.end_date + timedelta(days=1))
