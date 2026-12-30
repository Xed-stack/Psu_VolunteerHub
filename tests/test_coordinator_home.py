from datetime import datetime, timedelta

from tests.test_consolidated_reports import app, login, make_event

from app.models import db
from app.models.simple_hub import HubReport


def test_participants_shortcut_targets_first_published_campus_activity_in_period(app, monkeypatch):
    monkeypatch.setattr('app.services.coordinator_home.local_now', lambda: datetime(2026, 9, 1))
    for title, day in [('Later', 10), ('Next', 7), ('Draft', 6), ('Other campus', 4)]:
        event = make_event(app, title, app.extra['campus_b' if day == 4 else 'campus_a'],
                           attendance=False, evidence=False)
        event.date = datetime(2026, 11, day)
        event.end_date = event.date + timedelta(hours=1)
        if title == 'Draft':
            event.lifecycle_status = 'draft'
        if title == 'Next':
            expected_id = event.id
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    html = client.get('/workspaces/home?year=2026&quarter=4').get_data(as_text=True)
    assert html.count('Participants for ') == 1
    assert 'Participants for Next' in html
    assert f'record={expected_id}&amp;detail=participants' in html
    assert b'Participants for ' not in client.get('/workspaces/home?year=2026&quarter=3').data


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


def test_home_orders_tasks_by_date_within_scope(app):
    for day in (1, 3, 2):
        db.session.add(HubReport(reference=f'R-{day}', version=1, title=f'Report {day}',
            campus_id=app.extra['campus_a'], year=2026, quarter=4, status='draft',
            created_at=datetime(2026, 12, day)))
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    url = '/workspaces/home?year=2026&quarter=4&task_order='
    for order, days in [('newest', (3, 2, 1)), ('oldest', (1, 2, 3))]:
        page = client.get(url + order).text
        positions = [page.index(f'Report {day}') for day in days]
        assert positions == sorted(positions)
        assert 'Date issued' in page and 'Dec-03-2026' in page
        assert ('aria-sort="descending"' if order == 'newest' else 'aria-sort="ascending"') in page


def test_home_create_quarterly_draft_once(app):
    from tests.test_consolidated_reports import make_event
    from flask import url_for
    event = make_event(app)
    client = login(app.test_client(), app, 'coordinator_a')
    assert b'Create Q4 draft' not in client.get('/workspaces/home?year=2026&quarter=3').data
    home = '/workspaces/home?year=2026&quarter=0'
    html = client.get(home).text
    assert 'Create Q4 draft' in html
    assert 'form="first-campus-task"' in html and html.count('id="first-campus-task"') == 1
    with app.test_request_context():
        action = url_for('hub_reports.quarterly_new')
    for _ in range(2):
        assert client.post(action, data={'year': 2026, 'quarter': 4}).status_code == 302
    report = HubReport.query.filter_by(year=2026, quarter=4, campus_id=event.campus_id).one()
    assert report.status == 'draft' and report.activity_ids == [event.id]
    assert b'Create Q4 draft' not in client.get(home).data


def test_staff_activity_links_keep_only_selected_year(app):
    from tests.html_helpers import parse_html

    for role in ('coordinator_a', 'director'):
        client = login(app.test_client(), app, role)
        page = client.get('/workspaces/home?year=2027&quarter=1')
        root = parse_html(page.get_data(as_text=True))
        for section in (root.one('aside', id='roleSidebar'), root.one('nav', **{'aria-label': 'Quick Navigation'})):
            section.one('a', href='/workspaces/activities?year=2027')
