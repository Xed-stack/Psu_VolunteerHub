from tests.test_consolidated_reports import app, login

from app.models import db
from app.models.simple_hub import HubReport


def test_home_empty_state_and_director_template(app):
    client = login(app.test_client(), app, 'coordinator_a')
    response = client.get('/workspaces/home?year=2026&quarter=4')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'No pending Coordinator actions in this scope.' in html
    assert 'No report-ready activities in Q4 2026' in html
    assert 'No endorsed report for Q4 2026 yet.' in html
    assert 'Populated (5)' not in html
    assert 'Where the primary action goes' not in html
    director = login(app.test_client(), app, 'director')
    response = director.get('/workspaces/home?year=2026&quarter=4')
    assert response.status_code == 200
    assert b'Extension Services Director overview' in response.data
    assert b'coordinator-home' not in response.data


def test_home_current_report_actions_are_campus_and_period_scoped(app):
    for campus, quarter, title in [
        (app.extra['campus_a'], 4, 'Selected campus report'),
        (app.extra['campus_a'], 3, 'Other quarter private report'),
        (app.extra['campus_b'], 4, 'Other campus private report'),
    ]:
        db.session.add(HubReport(reference=title[:30], version=1, title=title,
            campus_id=campus, year=2026, quarter=quarter, status='draft'))
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    response = client.get('/workspaces/home?year=2026&quarter=4')
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'Selected campus report' in html
    assert 'Other quarter private report' not in html
    assert 'Other campus private report' not in html
    assert 'Readiness is checked in the report workspace.' in html
    assert 'Draft Ready' not in html
