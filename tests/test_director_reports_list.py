from tests.test_consolidated_reports import app, login, make_report
from app.models import db
from app.models.simple_hub import ConsolidatedReport


def directory(client, **scope):
    response = client.get('/api/v1/workspaces/reports', query_string={
        'year': 2026, 'quarter': 4, **scope})
    assert response.status_code == 200
    return response.json['director_directory']


def test_distinct_campus_coverage_excludes_private_and_historical_versions(app):
    old = make_report(app, status='endorsed')
    current = make_report(app, status='endorsed', version=2)
    current.reference = old.reference
    current.supersedes_id = old.id
    old.status = 'superseded'
    another = make_report(app, status='endorsed')
    returned = make_report(app, status='endorsed', campus_id=app.extra['campus_b'])
    returned.status = 'returned'
    private = make_report(app)
    db.session.commit()
    client = login(app.test_client(), app, 'director')
    result = directory(client)
    assert result['eligible_campuses'] == 1
    assert result['eligible_versions'] == 2
    assert result['without_eligible'] == result['campus_count'] - 1
    assert {row['id'] for row in result['rows']} == {current.id, another.id, returned.id}
    queue = client.get('/api/v1/workspaces/report-review?year=2026&quarter=4').json['queue']
    assert [row['id'] for row in result['rows'] if row['awaiting_review']] == [
        row['id'] for row in queue] == [current.id, another.id]
    assert [row['id'] for row in result['history']] == [old.id]
    assert private.id not in {row['id'] for row in result['rows']}
    assert next(row for row in result['rows'] if row['id'] == returned.id)['status'] == 'Returned for correction'
    scoped = directory(client, campus_id=app.extra['campus_b'])
    assert scoped['campus_count'] == 1 and scoped['eligible_campuses'] == 0
    assert scoped['without_eligible'] == 1


def test_membership_identifies_exact_saved_version_and_actual_workflow(app):
    one = make_report(app, status='endorsed')
    two = make_report(app, status='endorsed', campus_id=app.extra['campus_b'])
    two.status = 'submitted'
    draft = ConsolidatedReport(reference='CR-LIST-DRAFT', version=1, year=2026,
        quarter=4, status='draft', selected_report_ids=[one.id], frozen={})
    endorsed = ConsolidatedReport(reference='CR-LIST-OFFICIAL', version=1, year=2026,
        quarter=4, status='endorsed', selected_report_ids=[], frozen={
            'sources': [{'reference': one.reference, 'version': one.version}],
            'onward_submission': {'reference': 'SUB-LIST', 'date': '2026-12-01'}})
    db.session.add_all([draft, endorsed]); db.session.commit()
    client = login(app.test_client(), app, 'director')
    result = directory(client)
    rows = {row['id']: row for row in result['rows']}
    assert {pack['id'] for pack in rows[one.id]['packages']} == {draft.id, endorsed.id}
    assert rows[two.id]['legacy_submission'] and rows[two.id]['packages'] == []
    assert result['endorsed_package_campuses'] == 1
    assert rows[two.id]['status'] == 'Onward submission recorded'
    assert rows[one.id]['action'] == 'View frozen report'
    assert {pack['status'] for pack in rows[one.id]['packages']} == {'Draft', 'Submission recorded'}
    assert all(f"consolidation_id={pack['id']}" in pack['url'] for pack in rows[one.id]['packages'])
    endorsed.frozen = dict(endorsed.frozen, package_receipt={'reference': 'RCPT-LIST'})
    db.session.commit()
    updated = directory(client)
    saved = next(row for row in updated['rows'] if row['id'] == one.id)
    assert {pack['status'] for pack in saved['packages']} == {'Draft', 'Receipt recorded'}


def test_period_scopes_and_coordinator_payload(app):
    q4 = make_report(app, status='endorsed')
    q3 = make_report(app, status='endorsed', campus_id=app.extra['campus_b'])
    q3.quarter = 3
    db.session.commit()
    client = login(app.test_client(), app, 'director')
    assert [r['id'] for r in directory(client, quarter=3)['rows']] == [q3.id]
    full = directory(client, quarter=0)
    assert {r['id'] for r in full['rows']} == {q3.id, q4.id}
    assert full['eligible_campuses'] == 2
    assert directory(client, year=2025)['rows'] == []
    client = login(client, app, 'coordinator_a')
    assert directory(client) is None
