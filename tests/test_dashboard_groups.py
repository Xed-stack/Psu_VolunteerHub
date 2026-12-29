"""Summary-to-detail navigation must preserve the filtered report evidence."""
from datetime import datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from flask import render_template_string

from app.models import db
from app.models.event import Event
from tests.html_helpers import parse_html
from tests.test_app import app, client, _create_user, _login_as


@pytest.mark.parametrize('role,path', [
    ('director', '/analytics'), ('coordinator', '/coordinator_analytics'),
    ('admin', '/analytics'),
])
def test_analytics_groups_hide_details_but_keep_the_overview(app, client, role, path):
    _login_as(client, _create_user(app, role=role, campus_id=1))
    response = client.get(path, follow_redirects=True)
    assert response.status_code == 200 and response.request.path == '/workspace/reports/results'
    page = parse_html(response.text)
    views = page.one('nav', **{'aria-label': 'Report Views'})
    assert views.one('a', **{'aria-current': 'page'}).text == 'Summary'
    assert not page.all('table', **{'class': 'activity-report-table'})
    assert not page.all('table', **{'class': 'participation-report-table'})
    assert page.one('nav', **{'aria-label': 'Report Exports'})
    comparison = page.one('section', id='campus-comparison')
    if role == 'coordinator':
        assert 'Lingayen' in comparison.text and 'Urdaneta' not in comparison.text
    for link, table in zip(views.all('a')[1:], ['activity-report-table', 'participation-report-table'], strict=True):
        detail = parse_html(client.get(link.attrs['href']).text)
        assert detail.one('table', **{'class': table})


@pytest.mark.parametrize('path,query', [
    ('/analytics', '?page=2'), ('/analytics', '?event_id=1'),
    ('/analytics', '?attention=pending_attendance'),
    ('/coordinator_analytics', '?event_id=1'),
    ('/coordinator_analytics', '?attention=pending_attendance'),
])
def test_targeted_report_requests_reveal_the_report(app, client, path, query):
    role = 'coordinator' if path.startswith('/coordinator') else 'director'
    _login_as(client, _create_user(app, role=role, campus_id=1))
    if query == '?page=2':
        for index in range(26):
            db.session.add(Event(title=f'Page record {index}', description='Report fixture',
                                 date=datetime.now(), campus_id=1))
        db.session.commit()
    response = client.get(path + query + '&view=activities&period=all', follow_redirects=True)
    assert response.status_code == 200
    page = parse_html(response.text)
    assert page.one('table', **{'class': 'activity-report-table'})
    assert page.one('nav', **{'aria-label': 'Report Views'}).one(
        'a', **{'aria-current': 'page'}).text == 'Activity Records'
    for key, values in parse_qs(query[1:]).items():
        assert response.request.args.getlist(key) == values


def test_director_dashboard_links_to_the_analytics_campus_chart(app, client):
    _login_as(client, _create_user(app, role='director', campus_id=1))
    page = parse_html(client.get('/director_dash?period=all', follow_redirects=True).text)
    link = next(a for a in page.all('a') if a.text == 'Open Report')
    assert parse_qs(urlsplit(link.attrs['href']).query)['period'] == ['all']
    report = parse_html(client.get(link.attrs['href']).text)
    comparison = report.one('section', id='campus-comparison')
    options = comparison.one('form', id='comparison-options').all('input', name='campus')
    assert len(options) == 9
    assert 'Lingayen' in comparison.text


@pytest.mark.parametrize('primary,secondary', [([], []), ([0], [0]), ([1], [0]), ([3], [3]), ([12000], [11000])])
def test_campus_values_are_readable_without_javascript(app, primary, secondary):
    data = dict(labels=['Long Campus Name'] if primary else [], primary=primary, secondary=secondary)
    with app.test_request_context():
        markup = render_template_string(
            "{% from 'partials/dashboard_ui.html' import chart with context %}"
            "{{ chart('Campus participation', 'Recorded counts', 'All dates', 'campus', data, 'grouped') }}",
            data=data)
    page = parse_html(markup)
    table = page.one('table', **{'class': 'data-table campus-chart-values'})
    assert [cell.text for cell in table.one('thead').all('th')] == [
        'Campus', 'Registrations', 'Verified Attendance']
    if primary:
        assert [int(cell.text) for cell in table.one('tbody').all('td')] == [primary[0], secondary[0]]
    else:
        assert 'No records match this scope.' in table.text


def test_report_pagination_keeps_scope_and_targets_the_expanded_report(app, client):
    for index in range(26):
        db.session.add(Event(title=f'Grouped report {index}', description='Test record',
                             date=datetime.now(), campus_id=1, category='Environment'))
    db.session.commit()
    _login_as(client, _create_user(app, role='director', campus_id=1))
    page = parse_html(client.get(
        '/analytics?period=all&activity_name=Grouped&campus=1&view=activities', follow_redirects=True).get_data(as_text=True))
    links = page.one('nav', **{'aria-label': 'Report Pages'}).all('a')
    assert len(links) == 1
    for link in links:
        url = urlsplit(link.attrs['href'])
        query = parse_qs(url.query)
        assert query['page'] == ['2'] and query['view'] == ['activities']
        assert query['activity_name'] == ['Grouped'] and query['campus'] == ['1']
