from tests.test_consolidated_reports import app, login, make_event, make_report
from app.models import db
from app.services import hub_reports


def test_attendance_drilldown_matches_selected_quarter_and_frozen_metric(app):
    event = make_event(app)
    report = make_report(app, status='endorsed', events=[event])
    earlier = make_report(app, status='endorsed')
    earlier.quarter = 1
    earlier.frozen = dict(earlier.frozen, attendance_verified=99)
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    payload = client.get('/api/v1/workspaces/analytics?year=2026&quarter=4').json
    rows = payload['drilldowns']['attendance']['reports']
    assert [row['reference'] for row in rows] == [report.reference]
    assert sum(row['contribution'] for row in rows) == payload['endorsed']['recorded_present']
    assert 'record=' + str(report.id) in rows[0]['url']
    assert all(row['period'] == '2026 Q4' for row in rows)


def test_category_filters_live_context_without_redefining_endorsed_metric(app):
    report = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'coordinator_a')
    normal = client.get('/api/v1/workspaces/analytics?year=2026&quarter=4').json
    filtered = client.get('/api/v1/workspaces/analytics?year=2026&quarter=4&category=NoSuchCategory').json
    assert filtered['endorsed']['recorded_present'] == normal['endorsed']['recorded_present']
    assert filtered['drilldowns']['attendance']['live'] == []
    assert filtered['drilldowns']['attendance']['reports'] == normal['drilldowns']['attendance']['reports']


def test_live_context_and_records_are_campus_scoped(app):
    report = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'coordinator_b')
    payload = client.get(f'/api/v1/workspaces/analytics?year=2026&quarter=4&campus_id={app.extra["campus_a"]}').json
    assert payload['campus_id'] == app.extra['campus_b']
    assert payload['drilldowns']['attendance']['reports'] == []
    assert all(report.reference != row['reference'] for row in payload['drilldowns']['attendance']['live'])


def test_empty_period_and_director_payload_do_not_get_fake_drilldowns(app):
    client = login(app.test_client(), app, 'coordinator_a')
    payload = client.get('/api/v1/workspaces/analytics?year=2025&quarter=4').json
    assert payload['endorsed']['recorded_present'] is None
    assert payload['overview']['evidence_percent'] is None
    assert payload['drilldowns']['attendance']['reports'] == []
    assert payload['drilldowns']['completeness']['records'] == []
    director = login(app.test_client(), app, 'director')
    assert director.get('/api/v1/workspaces/analytics?year=2026&quarter=4').json['drilldowns'] is None


def test_overlapping_reports_contribute_attendance_only_once(app):
    event = make_event(app)
    make_report(app, status='endorsed', events=[event])
    make_report(app, status='endorsed', events=[event])
    client = login(app.test_client(), app, 'coordinator_a')
    payload = client.get('/api/v1/workspaces/analytics?year=2026&quarter=4').json
    rows = payload['drilldowns']['attendance']['reports']
    assert len(rows) == 2
    assert sum(row['contribution'] for row in rows) == payload['endorsed']['recorded_present']
    assert sorted(row['contribution'] for row in rows) == [0, 1]
