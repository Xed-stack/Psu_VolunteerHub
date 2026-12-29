"""Dashboard follow-up pages and coverage must retain their distinct scopes."""
from datetime import datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest
from flask import template_rendered

from app.models import db
from app.models.event import Campus, Event, ExternalParticipant, Registration
from tests.html_helpers import parse_html
from tests.test_app import app, client, _create_user, _login_as


def pending_activities(count, campus_id=1):
    ids = []
    for number in range(count):
        event = Event(title=f'Pending campus {campus_id} activity {number}', description='Follow-up test',
                      campus_id=campus_id, date=datetime.now() - timedelta(days=3, minutes=number))
        participant = ExternalParticipant(id_number=f'page-{campus_id}-{number}', name='Test participant')
        db.session.add_all([event, participant])
        db.session.flush()
        db.session.add(Registration(event_id=event.id, external_participant_id=participant.id, status='confirmed'))
        ids.append(event.id)
    db.session.commit()
    return ids


def screen(app, client, path):
    contexts = []

    def capture(sender, template, context, **extra):
        contexts.append(context)

    with template_rendered.connected_to(capture, app):
        response = client.get(path, follow_redirects=True)
    assert response.status_code == 200
    return parse_html(response.text), contexts[-1]


QUEUE = '/workspace/follow-up?period=all&finding_type=schedule_limit&activity_name=Pending'


@pytest.mark.parametrize('count', [0, 1, 5, 6, 15])
def test_coordinator_pages_cover_each_followup_once(app, client, count):
    ids = pending_activities(count)
    pending_activities(2, campus_id=2)
    _login_as(client, _create_user(app, role='coordinator', campus_id=1))
    seen = []
    total_pages = max(1, (count + 4) // 5)
    for number in range(1, total_pages + 1):
        page, data = screen(app, client, f'{QUEUE}&page={number}')
        nav = page.one('nav', **{'aria-label': 'Queue pages'})
        assert f'Page {number} of {total_pages}' in nav.text
        assert data['total'] == count
        assert len(data['items']) == min(5, count - (number - 1) * 5)
        for item in data['items']:
            assert item['title'] in page.text
            assert any(a.attrs.get('href') == item['url'] for a in page.all('a'))
            seen.append(item['event'].id)
        links = [link.text for link in nav.all('a')]
        assert ('Previous' in links) == (number > 1)
        assert ('Next' in links) == (number < total_pages)
    assert sorted(seen) == sorted(ids)


@pytest.mark.parametrize('value,expected', [('invalid', 1), ('0', None), ('-2', None), ('999', 3)])
def test_coordinator_page_validation_preserves_dashboard_filters(app, client, value, expected):
    pending_activities(15)
    _login_as(client, _create_user(app, role='coordinator', campus_id=1))
    url = f'{QUEUE}&page={value}'
    if expected is None:
        assert client.get(url).status_code == 400
        return
    page, data = screen(app, client, url)
    assert data['page'] == expected
    nav = page.one('nav', **{'aria-label': 'Queue pages'})
    assert f'Page {expected} of 3' in nav.text
    link = nav.one('a')
    assert parse_qs(urlsplit(link.attrs['href']).query) == dict(
        parse_qs(urlsplit(QUEUE).query), page=['2'])


def test_many_followup_pages_show_only_the_current_page_number(app, client):
    pending_activities(60)
    _login_as(client, _create_user(app, role='coordinator', campus_id=1))
    page, data = screen(app, client, QUEUE + '&page=6')
    nav = page.one('nav', **{'aria-label': 'Queue pages'})
    assert 'Page 6 of 12' in nav.text and len(data['items']) == 5
    assert [parse_qs(urlsplit(link.attrs['href']).query)['page'] for link in nav.all('a')] == [['5'], ['7']]


@pytest.mark.parametrize('role,path', [('director', '/director_dash'), ('coordinator', '/coordinator_dash')])
def test_dashboard_period_and_metrics_share_one_overview(app, client, role, path):
    _login_as(client, _create_user(app, role=role, campus_id=1))
    page, data = screen(app, client, path + '?period=all')
    overview = page.one('section', **{'aria-label': 'Overview Scope'})
    assert 'selected' in overview.one('select', name='period').one('option', value='all').attrs
    assert data['period'] == 'all' and data['start'] is None and data['end'] is None
    assert data['campus_id'] == (1 if role == 'coordinator' else None)
    assert data['conducted'] == sum(row['conducted'] for row in data['rows'])


def test_coordinator_period_submit_keeps_workspace_dates_independent(app, client):
    _login_as(client, _create_user(app, role='coordinator', campus_id=1))
    _, custom = screen(app, client, '/coordinator_dash?start_date=2000-01-01&end_date=2000-01-31')
    assert custom['period'] == 'custom' and not custom['rows']
    _, current = screen(app, client, '/workspace/overview?period=all')
    assert current['rows'] and all(row['event'].campus_id == 1 for row in current['rows'])


@pytest.mark.parametrize('scenario', ['none', 'partial', 'full', 'unassigned', 'no_campuses'])
def test_director_coverage_counts_campuses_in_the_selected_period(app, client, scenario):
    query = '?period=all'
    if scenario == 'none':
        query = '?start_date=2000-01-01&end_date=2000-01-31'
    if scenario == 'full':
        for campus in Campus.query.all():
            db.session.add(Event(title='Campus coverage', description='Test record', date=datetime.now(), campus_id=campus.id))
    if scenario == 'no_campuses':
        Event.query.delete()
        Campus.query.delete()
    if scenario in ('unassigned', 'no_campuses'):
        db.session.add(Event(title='Unassigned activity', description='Test record', date=datetime.now()))
    db.session.commit()
    _login_as(client, _create_user(app, role='director'))
    _, data = screen(app, client, '/director_dash' + query)
    campus_ids = {campus['id'] for campus in data['campus_chart']}
    assigned = {row['event'].campus_id for row in data['rows'] if row['event'].campus_id}
    assert len(campus_ids) == (0 if scenario == 'no_campuses' else 9)
    assert assigned <= campus_ids
    expected = {'none': 0, 'partial': 6, 'full': 9, 'unassigned': 6, 'no_campuses': 0}
    assert len(assigned) == expected[scenario]
    assert sum(row['event'].campus_id is None for row in data['rows']) == int(scenario in ('unassigned', 'no_campuses'))
    for campus in data['campus_chart']:
        assert campus['count'] == sum(row['conducted'] for row in data['rows']
                                      if row['event'].campus_id == campus['id'])
