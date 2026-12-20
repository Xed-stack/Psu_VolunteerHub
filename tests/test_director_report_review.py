from copy import deepcopy
from urllib.parse import parse_qs, urlsplit

from tests.test_consolidated_reports import app, login, make_event, make_report
from app.models import db
from app.models.event import Attendance, Registration
from app.models.simple_hub import ConsolidatedReport, HubReport, WorkflowAction
from app.models.notification import Notification


def review(client, report=None, **params):
    query = dict(year=2026, quarter=4, **params)
    if report:
        query['record'] = report.id
    return client.get('/api/v1/workspaces/report-review', query_string=query)


def test_director_review_keeps_frozen_and_live_values_separate(app):
    event = make_event(app)
    report = make_report(app, status='endorsed', events=[event])
    snapshot = deepcopy(report.frozen)
    attendance = Attendance.query.filter_by(event_id=event.id).one()
    attendance.status = 'absent'
    event.title = 'Changed current title'
    db.session.commit()
    client = login(app.test_client(), app, 'director')
    response = review(client, report)
    assert response.status_code == 200
    selected = response.json['selected']
    activity = selected['activities'][0]
    assert activity['title'] != event.title
    assert activity['recorded_present'] == 1
    assert activity['current']['present'] == 0
    assert selected['results']['attendance_verified'] == 1
    assert selected['results']['partner_agencies'] is None
    assert not selected['findings']  # A roster/presence difference does not prove a discrepancy.
    assert selected['can_consolidate']
    assert 'upload_path' not in response.get_data(as_text=True)
    assert report.frozen == snapshot
    assert response.headers['Cache-Control'] == 'no-store'


def test_review_marks_only_saved_evidence_findings_and_respects_na(app):
    report = make_report(app, status='endorsed')
    report.frozen = dict(report.frozen, evidence_complete=False, form_statuses={
        'client_survey': {'status': 'required'},
        'impact_analysis': {'status': 'not_applicable', 'reason': 'Internal briefing'}})
    db.session.commit()
    client = login(app.test_client(), app, 'director')
    selected = review(client, report).json['selected']
    assert len(selected['findings']) == 2
    assert selected['findings'][0]['remark'].startswith('Complete the missing')
    assert selected['findings'][1]['remark'].startswith('Attach the required')
    assert not selected['can_consolidate']
    assert selected['forms'][1]['reason'] == 'Internal briefing'
    assert all('Internal briefing' not in row['label'] for row in selected['findings'])


def test_return_is_idempotent_preserves_snapshot_and_refreshes_queue(app):
    report = make_report(app, status='endorsed')
    other = make_report(app, status='endorsed')
    original = deepcopy(report.frozen)
    client = login(app.test_client(), app, 'director')
    assert len(review(client).json['queue']) == 2
    path = f'/hub/reports/{report.id}/return'
    headers = {'Accept': 'application/json'}
    result = client.post(path, data={'note': '  Clarify saved beneficiary figures.  '}, headers=headers)
    assert result.status_code == 200
    selected = result.json['selected']
    assert selected['status'] == 'returned'
    assert selected['return_reason'] == 'Clarify saved beneficiary figures.'
    assert not selected['return_url'] and not selected['can_consolidate']
    assert selected['decision']['actor'] == 'director'
    notifications = Notification.query.count()
    retry = client.post(path, data={'note': 'A different retry must not overwrite the saved reason.'}, headers=headers)
    assert retry.status_code == 200
    assert retry.json['selected']['return_reason'] == selected['return_reason']
    assert Notification.query.count() == notifications
    assert WorkflowAction.query.filter_by(reference=report.reference, stage='report_returned').count() == 1
    db.session.refresh(report)
    assert report.frozen == original
    reloaded = review(client, report).json
    assert reloaded['selected']['status'] == 'returned'
    assert [row['id'] for row in reloaded['queue']] == [other.id]


def test_return_server_validation_and_private_draft_access(app):
    draft = make_report(app)
    released = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'director')
    assert review(client, draft).status_code == 404
    for note in (' ', 'F5', 'x' * 2001):
        result = client.post(f'/hub/reports/{released.id}/return', data={'note': note}, headers={'Accept': 'application/json'})
        assert result.status_code == 400
    assert client.post(f'/hub/reports/{draft.id}/return', data={'note': 'Needs correction'}, headers={'Accept': 'application/json'}).status_code == 409
    assert WorkflowAction.query.filter_by(reference=released.reference, stage='report_returned').count() == 0
    client = login(app.test_client(), app, 'coordinator_a')
    assert review(client, released).status_code == 403
    assert client.post(f'/hub/reports/{released.id}/return', data={'note': 'Needs correction'}).status_code == 403
    client = login(app.test_client(), app, 'volunteer')
    assert review(client).status_code == 403
    assert review(login(app.test_client(), app)).status_code == 401


def test_correction_handoff_labels_and_private_draft(app):
    report = make_report(app, status='endorsed')
    director = login(app.test_client(), app, 'director')
    reason = 'Clarify the actual results and terminal report.'
    assert director.post(f'/hub/reports/{report.id}/return', data={'note': reason}).status_code == 302
    coordinator = login(app.test_client(), app, 'coordinator_a')
    inbox = coordinator.get('/notifications').get_data(as_text=True)
    assert 'Review correction request' in inbox and reason in inbox
    home = '/workspaces/home?year=2026&quarter=4'
    before = coordinator.get(home).get_data(as_text=True)
    assert 'Start correction' in before and 'Create a private revised draft' in before
    assert reason in before
    detail = f'/workspaces/reports?tab=reports&year=2026&quarter=4&record={report.id}'
    assert coordinator.get(detail).status_code == 200
    assert report.status == 'returned'
    assert HubReport.query.filter_by(replaces_id=report.id).count() == 0
    response = coordinator.post(f'/hub/reports/{report.id}/revise', headers={'Accept': 'application/json'})
    assert response.status_code == 200
    revised_id = response.json['record_id']
    assert 'Open correction draft' in coordinator.get(home).get_data(as_text=True)
    selected = coordinator.get(f'/api/v1/workspaces/reports?year=2026&quarter=4&record={revised_id}').json['selected']
    assert selected['status'] == 'Draft' and selected['return_reason'] == reason
    director = login(director, app, 'director')
    assert director.get(f'/hub/reports/{revised_id}').status_code == 403


def test_director_review_links_to_report_period_and_selected_campus(app):
    report = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'director')
    path = f'/api/v1/workspaces/report-review?year=2026&quarter=0&record={report.id}'
    scope = parse_qs(urlsplit(client.get(path).json['analytics_url']).query)
    assert scope == {'tab': ['analytics'], 'year': [str(report.year)],
                     'quarter': [str(report.quarter)]}
    campus_id = app.extra['campus_a']
    scoped = parse_qs(urlsplit(client.get(f'{path}&campus_id={campus_id}').json['analytics_url']).query)
    assert scoped == {**scope, 'campus_id': [str(campus_id)]}


def test_queue_filters_and_package_inclusion_are_real_and_read_only(app):
    one = make_report(app, status='endorsed')
    two = make_report(app, status='endorsed', campus_id=app.extra['campus_b'])
    earlier = make_report(app, status='endorsed')
    earlier.quarter = 3
    pack = ConsolidatedReport(reference='CR-REVIEW-TEST', version=1, year=2026, quarter=4,
                              status='draft', selected_report_ids=[one.id], frozen={})
    db.session.add(pack)
    db.session.commit()
    client = login(app.test_client(), app, 'director')
    queue = review(client).json['queue']
    assert [(row['id'], row['campus'], row['quarter']) for row in queue] == [
        (report.id, report.frozen['campus'], 4) for report in (one, two)]
    coverage = review(client, one, campus_id=one.campus_id).json['selected']['coverage']
    assert coverage['received'] == 2
    assert len(coverage['missing']) == coverage['total'] - 2
    assert review(client, earlier).json['selected']['coverage']['received'] == 1
    assert [r['id'] for r in review(client, campus_id=app.extra['campus_a']).json['queue']] == [one.id]
    pack.status = 'endorsed'
    db.session.commit()
    assert [r['id'] for r in review(client).json['queue']] == [two.id]
    response = client.get('/api/v1/workspaces/report-review?year=2025&quarter=4')
    assert response.json['queue'] == [] and response.json['selected'] is None
    assert review(client, two, campus_id=app.extra['campus_a']).status_code == 404
    for query in ('year=no', 'quarter=8', 'campus_id=999999', 'record=-1'):
        assert client.get('/api/v1/workspaces/report-review?' + query).status_code == 400
    db.session.refresh(one)
    assert one.status == 'endorsed' and pack.selected_report_ids == [one.id]
