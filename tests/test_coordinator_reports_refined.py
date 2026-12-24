from tests.test_consolidated_reports import app, login, make_event, make_report
from app.models import db
from app.models.simple_hub import HubReport, HubReportItem, ProposalCall
from app.services import coordinator_reports, hub_reports


def recorded_decisions():
    return {kind: {'status': 'not_applicable', 'reason': 'Filed separately with the activity'}
            for kind in hub_reports.FORM_KINDS}


def test_progress_deduplicates_frozen_quarterly_activities_and_missing_target(app):
    event = make_event(app)
    one = make_report(app, status='endorsed', events=[event])
    two = make_report(app, status='endorsed', events=[event])
    two.quarter = 3
    annual = make_report(app, status='endorsed', events=[event])
    annual.scope = 'annual'
    annual.quarter = None
    db.session.commit()
    result = coordinator_reports.progress(app.extra['campus_a'], 2026)
    assert result['actual'] == 1 and result['endorsed_reports'] == 2
    assert result['target'] is None
    call = ProposalCall(reference='CALL-REPORT-TARGET', campus_id=app.extra['campus_a'],
                        year=2026, campus_commitment=10, public_token='report-target-test')
    db.session.add(call)
    db.session.commit()
    assert coordinator_reports.progress(app.extra['campus_a'], 2026)['target'] == 10


def test_return_revision_is_reused_and_endorsement_preserves_old_note(app):
    previous = make_report(app, status='returned')
    previous.form_statuses = recorded_decisions()
    previous.return_reason = 'Clarify expected beneficiary counts.'
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    headers = {'Accept': 'application/json'}
    path = f'/hub/reports/{previous.id}/revise'
    response = client.post(path, headers=headers)
    assert response.status_code == 200
    revised_id = response.json['record_id']
    assert client.post(path, headers=headers).json['record_id'] == revised_id
    assert HubReport.query.filter_by(replaces_id=previous.id).count() == 1
    selected = client.get(f'/api/v1/workspaces/reports?year=2026&quarter=4&record={revised_id}').json['selected']
    assert selected['return_reason'] == previous.return_reason
    assert all(row['ok'] for row in selected['readiness_checks'])
    assert client.post(f'/hub/reports/{revised_id}/endorse', headers=headers).status_code == 200
    db.session.refresh(previous)
    assert previous.status == 'superseded'
    assert previous.return_reason == 'Clarify expected beneficiary counts.'
    frozen = client.get(f'/api/v1/workspaces/reports?year=2026&quarter=4&record={revised_id}').json['selected']
    assert selected['requirements'] == []
    assert 'preview' not in frozen
    for key in ('overall_count', 'attendance_verified', 'beneficiary_encounters'):
        assert selected['preview'][key] == frozen['frozen'][key]
    assert not frozen['actions']['results'] and not frozen['actions']['endorse']


def test_report_links_open_missing_attendance_and_documents_in_campus_scope(app, monkeypatch):
    from datetime import datetime
    from urllib.parse import parse_qs, urlsplit

    for module in ('app.routes.api_v1_reports', 'app.routes.api_v1_activities', 'app.services.activity_workflow'):
        monkeypatch.setattr(module + '.local_now', lambda: datetime(2026, 11, 11, 18))
    event = make_event(app, attendance=False, evidence=False)
    make_event(app, campus_id=app.extra['campus_b'], attendance=False, evidence=False)
    client = login(app.test_client(), app, 'coordinator_a')
    page = client.get('/api/v1/workspaces/reports?year=2026&quarter=4').json
    row, = page['preparation']['requirements']
    assert row['id'] == event.id and row['missing'] == 1 and row['evidence']
    for key, detail in [('attendance_url', 'attendance'), ('evidence_url', 'documents')]:
        query = urlsplit(row[key]).query
        params = parse_qs(query)
        assert params['detail'] == [detail] and params['record'] == [str(event.id)]
        assert params.get('attendance_status') == (['unmarked'] if detail == 'attendance' else None)
        selected = client.get(f'/api/v1/workspaces/activities?{query}&roster_view=interactive&roster=all').json['selected']
        assert selected['id'] == event.id
        if detail == 'attendance':
            assert selected['detail_data']['attendance_filter'] == 'unmarked'


def test_readiness_uses_actual_results_and_applicability(app):
    report = make_report(app)
    report.expected = {}
    report.form_statuses = {'client_survey': {'status': 'not_applicable', 'reason': 'No survey required.'}}
    db.session.commit()
    checks = coordinator_reports.readiness(report)
    assert not checks[0]['ok'] and 'form decision' in checks[0]['label']
    report.form_statuses = recorded_decisions()
    db.session.commit()
    checks = coordinator_reports.readiness(report)
    assert checks[0]['ok']
    assert not checks[1]['ok']
    client = login(app.test_client(), app, 'coordinator_a')
    rejected = client.post(f'/hub/reports/{report.id}/endorse', headers={'Accept': 'application/json'})
    assert rejected.status_code == 409 and 'expected' in rejected.json['error']
    assert client.post(f'/hub/reports/{report.id}/results', data={'actual.outcomes': 'Saved draft'}, headers={'Accept':'application/json'}).status_code == 200
    db.session.refresh(report)
    assert report.status == 'draft' and report.actual['outcomes'] == 'Saved draft'
    other = login(app.test_client(), app, 'coordinator_b')
    assert other.get(f'/api/v1/workspaces/reports?year=2026&record={report.id}').status_code == 404


def test_directory_history_scoped_to_selected_year(app):
    previous = make_report(app)
    previous.year = 2025
    previous.status = 'superseded'
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    payload = client.get('/api/v1/workspaces/reports?year=2026&quarter=4').json
    assert all(row['year'] == 2026 for row in payload['directory'] + payload['history'])
    payload = client.get('/api/v1/workspaces/reports?year=2025&quarter=4').json
    assert any(row['id'] == previous.id for row in payload['history'])


def test_configured_datetime_deadline_has_overdue_state(app):
    from datetime import datetime
    from app.models.simple_hub import ReportingDeadline
    db.session.add(ReportingDeadline(campus_id=app.extra['campus_a'], year=2026,
        quarter=4, endorsement_due=datetime(2026, 1, 1), reference='DEADLINE-2026-Q4'))
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    response = client.get('/api/v1/workspaces/reports?year=2026&quarter=4')
    assert response.status_code == 200
    assert response.json['deadline']['configured'] and response.json['deadline']['overdue']
    assert response.json['deadline']['reference'] == 'DEADLINE-2026-Q4'


def test_latest_period_deadline_wins_and_overdue_starts_next_day(app, monkeypatch):
    from datetime import datetime
    from app.models.simple_hub import ReportingDeadline
    campus = app.extra['campus_a']
    now = datetime(2026, 12, 15, 23, 59, 59)
    monkeypatch.setattr('app.routes.api_v1_reports.local_now', lambda: now)
    for quarter, reference in [(4, 'First'), (4, 'Updated'), (None, 'Annual')]:
        db.session.add(ReportingDeadline(campus_id=campus, year=2026, quarter=quarter,
            endorsement_due=datetime(2026, 12, 15), reference=reference))
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    url = '/api/v1/workspaces/reports?year=2026&quarter=4'
    deadline = client.get(url).json['deadline']
    assert deadline['reference'] == 'Updated' and not deadline['overdue']
    now = datetime(2026, 12, 16)
    assert client.get(url).json['deadline']['overdue']
