import json
from datetime import timedelta

from app.models import db
from app.models.event import Event, ExternalParticipant, Registration
from app.models.simple_hub import HubReport
from app.services import hub_reports
from app.services.activity_workflow import local_now
from app.services.director_report_review import _revision_changes
from tests.hub_test_helpers import login


def draft(hub):
    row = HubReport(reference='QR-5', year=2026, quarter=4, title='Community work',
                    campus_id=hub.extra['campuses']['Lingayen'].id, status='draft')
    db.session.add(row)
    db.session.commit()
    return row


def test_report_batch_is_atomic_and_rejects_stale_edits(hub):
    with hub.app_context():
        row = draft(hub)
        client = login(hub.test_client(), hub, 'coordinator_l')
        path = f'/hub/reports/{row.id}/draft'
        kind = hub_reports.FORM_KINDS[0]
        data = {'section': ['results', 'forms'], 'revision': hub_reports.draft_revision(row),
                'results:actual.services': 'Tutoring', f'forms:forms.{kind}.status': 'not_applicable'}
        headers = {'Accept': 'application/json'}
        assert client.post(path, data=data, headers=headers).status_code == 400
        db.session.expire_all()
        assert not row.actual
        data[f'forms:forms.{kind}.reason'] = 'No survey needed'
        assert client.post(path, data=data, headers=headers).status_code == 200
        db.session.expire_all()
        assert row.actual['services'] == 'Tutoring'
        assert row.form_statuses[kind]['reason'] == 'No survey needed'
        assert client.post(path, data=data, headers=headers).status_code == 409
        row.status = 'endorsed'
        row.frozen = {'actual': row.actual}
        db.session.commit()
        revised = HubReport(reference=row.reference, version=2, replaces_id=row.id,
                            year=row.year, quarter=4, title=row.title, campus_id=row.campus_id,
                            frozen={'actual': dict(row.actual, services='Reading clinic')})
        assert _revision_changes(revised)['rows'] == [
            dict(label='Actual · services', before='Tutoring', after='Reading clinic')]


def mixed_event(hub):
    now = local_now()
    event = Event(title='Reading clinic', description='Community tutoring', date=now,
                  end_date=now + timedelta(hours=2), slots=20, category='Education',
                  campus_id=hub.extra['campuses']['Lingayen'].id,
                  created_by_id=hub.extra['users']['coordinator_l'], lifecycle_status='approved')
    visitor = ExternalParticipant(name='Visitor', id_number='EXT-123')
    db.session.add_all([event, visitor])
    db.session.flush()
    internal = Registration(event_id=event.id, user_id=hub.extra['users']['volunteer'], status='confirmed')
    external = Registration(event_id=event.id, external_participant_id=visitor.id, status='confirmed')
    db.session.add_all([internal, external])
    db.session.commit()
    return event, internal, external


def test_midnight_defaults_and_report_eligibility(hub, monkeypatch):
    from types import SimpleNamespace
    from app.models.simple_hub import ActivityEvidenceDecision
    from app.routes import api_v1_activities
    from app.services.activity_workflow import attendance_close
    from app.services.attendance_state import state, roster_filter

    with hub.app_context():
        hub.config['ATTENDANCE_DEFAULTS_EFFECTIVE_FROM'] = None
        event, internal, external = mixed_event(hub)
        event.date = local_now().replace(hour=9, minute=0, second=0, microsecond=0)
        event.end_date = event.date + timedelta(hours=3)
        db.session.commit()
        midnight = attendance_close(event)
        before = midnight - timedelta(seconds=1)
        period = (event.campus_id, event.date.year, None)
        report = SimpleNamespace(items=[SimpleNamespace(activity_id=event.id)], exclusions=[],
                                 year=event.date.year, scope='quarterly', quarter=hub_reports.quarter_for(event.date),
                                 campus_id=event.campus_id)
        assert hub_reports.endorsement_issue(report, midnight)
        db.session.add(ActivityEvidenceDecision(activity_id=event.id, kind='terminal_report',
                                                status='not_applicable', reason='No terminal report required'))
        from app.models.event import Milestone
        db.session.add(Milestone(event_id=event.id, filename='evidence.pdf', upload_path='evidence.pdf'))
        db.session.commit()
        client = login(hub.test_client(), hub, 'coordinator_l')
        path = (f'/api/v1/workspaces/activities?year={event.date.year}&record={event.id}'
                '&detail=attendance&roster_view=interactive&roster=all')
        for now, locked in [(before, False), (midnight, True)]:
            monkeypatch.setattr(api_v1_activities, 'local_now', lambda: now)
            detail = client.get(path).get_json()['selected']['detail_data']
            assert detail['attendance_counts'] == {'absent' if locked else 'unmarked': 2}
            assert detail['attendance_open'] is not locked
            assert all(row['attendance_default'] == locked for row in detail['registrations'])
            for row in (internal, external):
                assert state(row, now)['status'] == ('absent' if locked else None)
                assert row.attendance_record is None and not row.certificate_eligible
            assert roster_filter(Registration.query.filter_by(event_id=event.id),
                                 'unmarked', event, now).count() == (0 if locked else 2)
            assert len(hub_reports.attendance_gaps(event.id, now)) == (0 if locked else 2)
            assert (event in hub_reports.eligible_activities(*period, now)) == locked
            assert any(row['event'] == event for row in hub_reports.incomplete_activities(*period, now)) != locked
            assert (hub_reports.endorsement_issue(report, now) is None) == locked


def test_unified_attendance_and_reminders(hub):
    with hub.app_context():
        event, internal, external = mixed_event(hub)
        client = login(hub.test_client(), hub, 'coordinator_l')
        path = f'/api/v1/workspaces/activities?year={event.date.year}&record={event.id}&detail=attendance&roster_view=interactive&roster=all'
        detail = client.get(path).get_json()['selected']['detail_data']
        assert {row['id'] for row in detail['registrations']} == {internal.id, external.id}
        assert 'Attendance reminder' in client.get('/workspaces/home').get_data(as_text=True)
        assert 'Attendance reminders' in client.get('/notifications').get_data(as_text=True)
        overview = '/api/v1/workspaces/overview'
        assert client.get(overview).get_json()['attendance_reminders'][0]['missing'] == 2
        data = dict(event_id=event.id, roster='all', attendance_changes=json.dumps([
            [internal.id, 'present', ''], [external.id, 'absent', '']]))
        headers = {'Accept': 'application/json'}
        assert client.post(detail['submit_url'], data=data, headers=headers).status_code == 200
        db.session.expire_all()
        assert internal.attendance_record.status == 'present'
        assert external.attendance_record.status == 'absent'
        assert external.attendance_record.user_id is None
        assert 'Attendance reminders' not in client.get('/notifications').get_data(as_text=True)
        assert not client.get(overview).get_json()['attendance_reminders']
        assert client.post(detail['submit_url'], data=data, headers=headers).status_code == 409


def test_personal_recovery_is_versioned_and_cleared_on_save(hub):
    with hub.app_context():
        report = draft(hub)
        client = login(hub.test_client(), hub, 'coordinator_l')
        revision = hub_reports.draft_revision(report)
        base = f'/hub/reports/{report.id}'
        payload = dict(revision=revision, entries=[['results', [['actual.services', 'Private notes']]]])
        headers = {'Accept': 'application/json'}
        saved = client.post(base + '/recovery', json=payload, headers=headers)
        assert saved.status_code == 200
        token = saved.json['token']
        assert client.post(base + '/recovery', json=payload, headers=headers).status_code == 409
        assert not report.actual
        assert 'Private notes' not in client.get('/api/v1/drafts').text
        assert 'report-recovery:' not in client.get('/api/v1/drafts').text
        workspace = f'/api/v1/workspaces/reports?year=2026&quarter=4&record={report.id}'
        assert client.get(workspace).json['selected']['recovery']['entries'] == payload['entries']
        assert hub_reports.recovery_state(report, hub.extra['users']['coordinator_u'], revision) is None
        other = login(hub.test_client(), hub, 'coordinator_u')
        assert other.post(base + '/recovery', json=payload, headers=headers).status_code == 403
        client = login(client, hub, 'coordinator_l')
        shared = {'section': 'results', 'revision': revision, 'results:actual.services': 'Reviewed'}
        assert client.post(base + '/draft', data=shared, headers=headers).status_code == 409
        shared['recovery_token'] = token
        assert client.post(base + '/draft', data=shared, headers=headers).status_code == 200
        assert not hub_reports.recovery_rows(report).count()
        assert client.post(base + '/recovery', json=payload, headers=headers).status_code == 409


def test_reminders_use_opening_time_and_midnight(hub):
    from app.services.coordinator_home import attendance_reminders
    from app.services.activity_workflow import attendance_close

    with hub.test_request_context():
        event, _, _ = mixed_event(hub)
        assert not attendance_reminders(event.campus_id, event.date - timedelta(minutes=91))
        early = attendance_reminders(event.campus_id, event.date - timedelta(minutes=90))
        assert not early[0]['active'] and early[0]['when'].startswith('Opens')
        assert attendance_reminders(event.campus_id, event.date - timedelta(minutes=30))[0]['active']
        assert attendance_reminders(event.campus_id, attendance_close(event) - timedelta(seconds=1))[0]['active']
        assert not attendance_reminders(event.campus_id, attendance_close(event))
