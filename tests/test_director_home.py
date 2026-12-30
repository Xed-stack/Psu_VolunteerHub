from tests.test_consolidated_reports import app, login

from app.models import db
from app.models.simple_hub import CallMemorandum, ConsolidatedReport, HubReport, ProposalCall, ProposalMasterlist


def test_next_call_shortcut_requires_publication_and_an_unused_year(app):
    client = login(app.test_client(), app, 'director')
    home = '/workspaces/home?year=2026'
    label = b'Prepare 2027 annual call'
    memo = CallMemorandum(reference='CALL-A', year=2026, title='Current', document={})
    db.session.add(memo)
    db.session.commit()
    assert label not in client.get(home).data
    memo.status = 'released'
    db.session.commit()
    assert label in client.get(home).data
    assert CallMemorandum.query.filter_by(year=2027).count() == 0
    db.session.add(CallMemorandum(reference='CALL-B', year=2027, title='Next', document={}))
    db.session.commit()
    assert label not in client.get(home).data


def report(campus, reference, quarter=4, status='endorsed'):
    row = HubReport(reference=reference, version=1, title=reference,
        campus_id=campus, year=2026, quarter=quarter, scope='quarterly', status=status,
        frozen={'overall_count': 1, 'activities': [{'activity_id': reference,
                'reference': reference, 'categories': []}]} if status == 'endorsed' else None)
    db.session.add(row)
    db.session.flush()
    return row


def test_director_filters_scope_queue_and_coverage_without_private_drafts(app):
    call = ProposalCall(reference='CALL-B', year=2026, campus_id=app.extra['campus_b'], public_token='call-b')
    db.session.add(call)
    db.session.flush()
    db.session.add(ProposalMasterlist(reference='ML-B', version=1, campus_id=call.campus_id,
                                     call_id=call.id, status='endorsed'))
    report(app.extra['campus_a'], 'PUBLIC-A')
    report(app.extra['campus_b'], 'PUBLIC-B')
    report(app.extra['campus_a'], 'OTHER-PERIOD', quarter=3)
    report(app.extra['campus_a'], 'CAMPUS-PRIVATE-DRAFT', status='draft')
    db.session.commit()
    client = login(app.test_client(), app, 'director')
    html = client.get('/workspaces/home?year=2026&quarter=4').get_data(as_text=True)
    assert 'PUBLIC-A' in html and 'PUBLIC-B' in html
    assert 'Review campus masterlist /' not in html and 'Review campus masterlist: ML-B' in html
    assert 'Review campus report /' in html
    assert 'Date issued' in html and 'aria-sort="descending"' in html and 'task_order=oldest' in html
    assert 'aria-sort="ascending"' in client.get('/workspaces/home?year=2026&quarter=4&task_order=oldest').text
    assert 'OTHER-PERIOD' not in html and 'CAMPUS-PRIVATE-DRAFT' not in html
    assert 'Endorsed 2</span>' in html
    selected = client.get(f"/workspaces/home?year=2026&quarter=4&campus_id={app.extra['campus_a']}")
    assert selected.status_code == 200
    html = selected.get_data(as_text=True)
    assert 'PUBLIC-A' in html and 'PUBLIC-B' not in html
    assert 'Review masterlist ·' not in html and 'ML-B' not in html
    assert 'out of 1 in scope' in html
    assert 'Endorsed 1</span>' in html
    assert 'View summary:' in html


def test_packaged_report_leaves_director_action_queue(app):
    row = report(app.extra['campus_a'], 'PACKAGED-CAMPUS-REPORT')
    package = ConsolidatedReport(reference='PACKAGE-CHECK', version=1, year=2026, quarter=4,
        status='endorsed', selected_report_ids=[row.id],
        frozen={'sources': [{'campus_id': row.campus_id}]})
    db.session.add(package)
    db.session.commit()
    client = login(app.test_client(), app, 'director')
    html = client.get('/workspaces/home?year=2026&quarter=4').get_data(as_text=True)
    assert 'Record submission' not in html
    assert 'No pending Director actions in this scope.' in html
    assert 'Review campus report: PACKAGED-CAMPUS-REPORT' not in html
    package.frozen = dict(package.frozen, onward_submission={'reference': 'SAVED'},
                         package_receipt={'reference': 'RECEIPT', 'reviewed_at': '2026-12-04'})
    db.session.commit()
    html = client.get('/workspaces/home?year=2026&quarter=4').get_data(as_text=True)
    assert 'No pending Director actions in this scope.' in html
    assert 'PACKAGE-CHECK' not in html


def test_director_invalid_scope_and_coordinator_isolation(app):
    client = login(app.test_client(), app, 'director')
    assert client.get('/workspaces/home?campus_id=999999').status_code == 400
    assert client.get('/workspaces/home?year=9999').status_code == 400
    client = login(app.test_client(), app, 'coordinator_a')
    response = client.get('/workspaces/home?year=2026&quarter=4')
    assert response.status_code == 200
    assert b'coordinator-home' in response.data
    assert b'director-home' not in response.data
