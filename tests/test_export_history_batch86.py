"""Exercise the distinction between saved package history and campus exports."""
from copy import deepcopy

from app.models import db
from app.models.simple_hub import ConsolidatedReport, ReportExport, WorkflowAction
from tests.test_consolidated_analytics import app, login, make_flow


def test_package_downloads_preserve_approval_and_campus_export_history(app):
    with app.app_context():
        report = make_flow(app, codes=('69-1',))['report']
        director = login(app.test_client(), app, 'director')
        assert director.get(f'/hub/reports/{report.id}/export/pdf').status_code == 200
        original = ReportExport.query.one()
        saved_export = (original.id, original.report_id, original.actor_id, original.format, original.created_at)
        result = director.post('/hub/reports/consolidate', data={
            'report_id': str(report.id), 'year': str(report.year), 'quarter': str(report.quarter)})
        assert result.status_code == 302
        package = ConsolidatedReport.query.one()
        url = f'/hub/reports/consolidation/{package.id}'
        assert director.post(url + '/endorse').status_code == 302
        actions = WorkflowAction.query.filter_by(reference=package.reference).order_by(WorkflowAction.id)
        before = [(row.id, row.stage, row.actor_id, row.action, row.created_at) for row in actions]
        assert [stage for _, stage, *_ in before] == ['report_draft', 'report_endorsed']
        assert all(actor == app.extra['users']['director'] for _, _, actor, *_ in before)
        frozen = deepcopy(package.frozen)
        for fmt in ('csv', 'xlsx', 'pdf', 'zip'):
            response = director.get(f'{url}/export/{fmt}')
            assert response.status_code == 200 and response.cache_control.no_store
        assert director.get(url + '/export/unsupported').status_code == 404
        db.session.expire_all()
        assert package.status == 'endorsed' and package.frozen == frozen
        assert [(row.id, row.stage, row.actor_id, row.action, row.created_at) for row in actions] == before
        entry = ReportExport.query.one()
        assert (entry.id, entry.report_id, entry.actor_id, entry.format, entry.created_at) == saved_export
