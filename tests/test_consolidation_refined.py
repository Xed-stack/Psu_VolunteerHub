from copy import deepcopy

from tests.test_consolidated_reports import app, login, make_event, make_report, pdf
from app.models import db
from app.models.simple_hub import ConsolidatedReport, WorkflowAction
from app.services import hub_reports

HEADERS = {'Accept': 'application/json'}


def workspace(client, package=None, quarter=4):
    return client.get('/api/v1/workspaces/reports', query_string=dict(year=2026, quarter=quarter,
        **({'consolidation_id': package.id} if package else {}))).json


def save(client, sources, key, base=None, **extra):
    data = dict(year=2026, quarter=4, report_id=[str(row.id) for row in sources], request_key=key,
        **({'base_id': base.id} if base else {}))
    data.update(extra)
    return client.post('/hub/reports/consolidate', headers=HEADERS, data=data)


def test_save_retry_creates_one_version_and_keeps_old_snapshot(app):
    one = make_report(app, status='endorsed')
    two = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'director')
    first = save(client, [one], 'first-save')
    assert first.status_code == 200
    package = db.session.get(ConsolidatedReport, first.json['package_id'])
    old = deepcopy(package.frozen)
    assert save(client, [one], 'first-save').json['package_id'] == package.id
    revised = save(client, [one, two], 'changed-selection', package)
    assert revised.status_code == 200
    new = db.session.get(ConsolidatedReport, revised.json['package_id'])
    assert new.reference == package.reference and new.version == package.version + 1
    assert save(client, [one, two], 'changed-selection', package).json['package_id'] == new.id
    assert ConsolidatedReport.query.count() == 2
    assert package.frozen == old
    assert workspace(client, package)['consolidation_ui']['historical']
    assert not workspace(client, new)['consolidation_ui']['historical']
    assert client.post(f'/hub/reports/consolidation/{package.id}/endorse', headers=HEADERS).status_code == 409
    assert save(client, [two], 'first-save').status_code == 409


def test_current_eligibility_does_not_replace_frozen_sources(app):
    report = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'director')
    response = save(client, [report], 'save-before-revision')
    package = db.session.get(ConsolidatedReport, response.json['package_id'])
    report.status = 'superseded'
    replacement = make_report(app, status='endorsed')
    replacement.supersedes_id = report.id
    db.session.commit()
    data = workspace(client, package)
    meta = data['consolidation_ui']
    assert meta['selected_ids'] == [report.id]
    assert [row['id'] for row in meta['invalid_sources']] == [report.id]
    assert {row['id'] for row in meta['candidates']} == {replacement.id}
    assert data['selected_consolidation']['sources'][0]['reference'] == report.reference
    assert client.post(f'/hub/reports/consolidation/{package.id}/endorse', headers=HEADERS).status_code == 409


def test_endorse_retry_and_frozen_figures_without_submission_workflow(app):
    report = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'director')
    package = db.session.get(ConsolidatedReport, save(client, [report], 'workflow-save').json['package_id'])
    count = package.frozen['overall_count']
    endorse = f'/hub/reports/consolidation/{package.id}/endorse'
    for _ in range(2):
        assert client.post(endorse, headers=HEADERS, data={'request_key':'endorse-once'}).status_code == 200
    assert WorkflowAction.query.filter_by(reference=package.reference, stage='report_endorsed').count() == 1
    path = f'/hub/reports/consolidation/{package.id}/workflow'
    data = dict(action='submission', submission_reference='TX-1', submitted_at='2026-12-10', request_key='submit-once')
    for _ in range(2):
        assert client.post(path, headers=HEADERS, data=data).status_code == 410
    invalid = dict(action='receipt', receipt_reference='R-1', received_at='2026-12-09')
    assert client.post(path, headers=HEADERS, data=invalid).status_code == 410
    data = dict(action='receipt', receipt_reference='R-1', received_at='2026-12-11', request_key='receipt-once')
    assert client.post(path, headers=HEADERS, data=dict(data, receipt_document=pdf())).status_code == 410
    assert client.post(path, headers=HEADERS, data=data).status_code == 410
    assert WorkflowAction.query.filter_by(reference=package.reference, stage='report_submitted').count() == 0
    db.session.refresh(package)
    assert package.frozen['overall_count'] == count
    current = workspace(client, package)
    assert current['consolidation_ui']['stage'] == 'Endorsed'
    assert current['selected_consolidation']['workflow_url'] is None
    assert current['selected_consolidation']['csv_url']


def test_new_draft_preserves_current_endorsed_version_until_reendorsed(app):
    report = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'director')
    base = db.session.get(ConsolidatedReport, save(client, [report], 'base').json['package_id'])
    assert client.post(f'/hub/reports/consolidation/{base.id}/endorse', headers=HEADERS).status_code == 200
    revised = db.session.get(ConsolidatedReport, save(client, [report], 'new-draft', base).json['package_id'])
    assert not workspace(client, base)['consolidation_ui']['historical']
    assert client.post(f'/hub/reports/consolidation/{revised.id}/endorse', headers=HEADERS).status_code == 200
    assert workspace(client, base)['consolidation_ui']['historical']
    assert client.post(f'/hub/reports/consolidation/{base.id}/workflow', headers=HEADERS,
        data=dict(action='submission', submission_reference='TX-OLD', submitted_at='2026-12-01')).status_code == 410


def test_empty_eligibility_keeps_saved_packages_and_period_truthful(app):
    report = make_report(app, status='endorsed')
    client = login(app.test_client(), app, 'director')
    package = db.session.get(ConsolidatedReport, save(client, [report], 'empty-case').json['package_id'])
    report.status = 'returned'
    db.session.commit()
    result = workspace(client, package)
    assert result['consolidation_ui']['candidates'] == []
    assert result['consolidation_ui']['packages'][0]['id'] == package.id
    assert result['selected_consolidation']['sources'][0]['url']
    # Deep-linked package identity controls its displayed period, even with stale URL filters.
    assert workspace(client, package, quarter=3)['consolidation_ui']['quarter'] == 4
    assert workspace(client, quarter=3)['consolidation_ui']['packages'] == []


def test_package_deduplication_and_role_boundaries(app):
    event = make_event(app)
    one = make_report(app, status='endorsed', events=[event])
    two = make_report(app, status='endorsed', events=[event])
    client = login(app.test_client(), app, 'director')
    result = save(client, [one,two], 'overlap')
    package = db.session.get(ConsolidatedReport, result.json['package_id'])
    assert package.frozen['overall_count'] == 1
    assert package.frozen['attendance_verified'] == 1
    assert package.frozen['reported_volunteers'] is None
    assert package.frozen['sources'][0]['report_id'] in (one.id,two.id)
    client = login(app.test_client(), app, 'coordinator_a')
    assert workspace(client).get('consolidation_ui') is None
    assert save(client, [one], 'denied').status_code == 403
    client = login(app.test_client(), app, 'director')
    assert save(client, [], 'empty').status_code == 400
    assert save(client, [one], 'bad-year', year='bad').status_code == 400

def test_consolidation_rejects_frozen_findings_on_save_and_endorse(app):
    client = login(app.test_client(), app, 'director')
    report = make_report(app, status='endorsed')
    package_id = save(client, [report], 'before-check').json['package_id']
    for changes in (dict(evidence_complete=False),
                    dict(form_statuses={'client_survey': {'status': 'required'}}),
                    dict(form_statuses={'client_survey': {'status': 'not_applicable'}})):
        report.frozen = dict(report.frozen, evidence_complete=True)
        report.frozen = dict(report.frozen, **changes)
        db.session.commit()
        assert save(client, [report], 'blocked').status_code == 400
        assert client.post(f'/hub/reports/consolidation/{package_id}/endorse', headers=HEADERS).status_code == 409
    assert ConsolidatedReport.query.count() == 1


def test_invalid_selection_never_saves_partial_package(app):
    client = login(app.test_client(), app, 'director')
    report = make_report(app, status='endorsed')
    for invalid in ('', 'bad', '0', '-1', '9' * 20, str(report.id)):
        assert save(client, [report], 'partial', report_id=[str(report.id), invalid]).status_code == 400
    assert ConsolidatedReport.query.count() == 0
