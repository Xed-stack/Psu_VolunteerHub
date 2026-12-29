"""Dashboard controls and independently scoped evidence must stay in agreement."""
from datetime import datetime
from urllib.parse import parse_qs, urlsplit

import pytest
from flask import template_rendered

from app.annual_goals import campus_ranking
from app.models import db
from app.models.event import Event, Registration, Attendance, Campus
from app.recommendation.analytics import AnalyticsAggregator
from tests.html_helpers import parse_html, form_with_control, form_values
from tests.test_app import app, client, _create_user, _login_as
from tests.test_campus_ranking import campus


def rendered(app, client, url):
    contexts = []
    def capture(sender, template, context, **extra):
        contexts.append(context)
    with template_rendered.connected_to(capture, app):
        response = client.get(url, follow_redirects=True)
    return response, parse_html(response.get_data(as_text=True)), contexts[-1]


@pytest.mark.parametrize('rows,leaders', [
    ([], []), ([campus('No targets', 0, 0)], []),
    ([campus('Zero', 0, 3), campus('Achieved', 1, 3, 2)], ['Zero']),
    ([campus('Zulu', 0, 2), campus('Alpha', 0, 4, 2)], ['Alpha', 'Zulu']),
    ([campus('Zulu', 1, 2), campus('Alpha', 2, 4, 2)], ['Alpha', 'Zulu']),
    ([campus('Lower', 2, 3), campus('Rounded higher', 667, 1000, 2)], ['Lower']),
    ([campus('Zulu', 1, 1), campus('Alpha', 2, 2, 2)], ['Alpha', 'Zulu']),
])
def test_lowest_achievement_preserves_exact_ties_and_zero(rows, leaders):
    result = campus_ranking(rows, lowest=True)
    assert [row['campus'] for row in result['leaders']] == leaders
    assert result['state'] == ('ranked' if leaders else 'unavailable')
    assert all(row['total'] > 0 for row in result['rows'])


@pytest.mark.parametrize('role', ['director', 'admin'])
def test_director_move_preserves_admin_analytics_and_campus_evidence(app, client, role):
    _login_as(client, _create_user(app, role=role))
    _, dashboard, overview = rendered(app, client, '/director_dash?period=all')
    assert dashboard.one('section', **{'aria-label': 'Overview Scope'})
    _, analytics, report = rendered(app, client, '/analytics?period=all')
    assert analytics.one('section', id='campus-comparison')
    assert len(report['campus_chart']) == 9
    assert report['campus_chart'] == overview['campus_chart']
    assert report['conducted'] == overview['conducted']


@pytest.mark.parametrize('role,path', [('director', '/director_dash'), ('coordinator', '/coordinator_dash')])
def test_dashboard_sample_preview_buttons_are_removed(app, client, role, path):
    _login_as(client, _create_user(app, role=role, campus_id=1))
    page = parse_html(client.get(path, follow_redirects=True).text)
    assert not any(link.text == 'Preview Sample Data' for link in page.all('a'))
    assert page.one('h1').text.endswith('overview')
    assert page.all('select', name='year')


def test_recognition_uses_award_year_independently_and_leaves_analytics(app, client, monkeypatch):
    volunteer = _create_user(app, role='volunteer', email='recognized@test.example')
    event = Event(title='Recognition source', description='Known award evidence',
                  campus_id=1, date=datetime(2024, 7, 10))
    db.session.add(event)
    db.session.flush()
    registration = Registration(event_id=event.id, user_id=volunteer, status='completed')
    db.session.add(registration)
    db.session.flush()
    db.session.add(Attendance(event_id=event.id, registration_id=registration.id,
                              user_id=volunteer, status='present'))
    db.session.commit()
    expected = AnalyticsAggregator.award_leaderboards(2024)
    _login_as(client, _create_user(app, role='director', email='recognition-director@test.example'))
    query = '/director_dash?award_year=2024&goal_year=2026&calendar_year=2025&calendar_month=12'
    _, page, context = rendered(app, client, query + '&campus=2&activity_name=NoMatch&period=all')
    assert context['year'] == 2026 and context['rows'] == []
    assert AnalyticsAggregator.award_leaderboards(2024) == expected
    assert not page.all('section', id='recognition')
    monkeypatch.setattr(AnalyticsAggregator, 'award_leaderboards',
                        lambda year: pytest.fail('Analytics must not calculate recognition'))
    assert client.get('/analytics?period=all', follow_redirects=True).status_code == 200


@pytest.mark.parametrize('query,month', [
    ('calendar_year=2032&calendar_month=12', 'December 2032'),
    ('calendar_year=2033&calendar_month=1', 'January 2033'),
    ('calendar_year=2000&calendar_month=1', 'January 2000'),
    ('calendar_year=1&calendar_month=1', datetime(1, 1, 1).strftime('%B %Y')),
    ('calendar_year=9999&calendar_month=12', 'December 9999'),
    ('calendar_year=invalid&calendar_month=99', datetime.now().strftime('%B %Y')),
])
def test_university_calendar_is_independent_and_month_links_keep_state(app, client, query, month):
    for title, campus_id, day in [('Earlier university event', 1, 2),
                                  ('Later university event', 2, 28),
                                  ('Same-day university event', 1, 28)]:
        db.session.add(Event(title=title, description='Calendar scope', campus_id=campus_id,
                             category='Health', date=datetime(2032, 12, day, 10)))
    db.session.commit()
    _login_as(client, _create_user(app, role='director'))
    path = '/director/calendar?' + query.replace('calendar_', '')
    _, page, context = rendered(app, client, path + '&activity_name=NoMatch&award_year=2026')
    assert context['calendar_month'] == month
    calendar = page.one('div', role='grid')
    assert len(calendar.all('span', role='columnheader')) == 7
    assert bool(context['previous_calendar_url']) == ('calendar_year=1&' not in query)
    assert bool(context['next_calendar_url']) == ('calendar_year=9999&' not in query)
    if month == 'December 2032':
        assert all(title in calendar.text for title in ['Earlier university event', 'Later university event', 'Same-day university event'])
        assert len(context['calendar_event_links']) >= 3
        for href in context['calendar_event_links'].values():
            assert urlsplit(href).path.startswith('/workspace/activities/')
            assert parse_qs(urlsplit(href).query)['return_to'][0].startswith(path)
        standalone = parse_html(client.get(path + '&campus_id=1&category=Health').get_data(as_text=True))
        schedule = standalone.one('div', role='grid')
        assert 'Earlier university event' in schedule.text and 'Same-day university event' in schedule.text
        assert 'Later university event' not in schedule.text
        next_month = standalone.one('a', **{'aria-label': 'Next month'})
        scope = parse_qs(urlsplit(next_month.attrs['href']).query)
        assert scope['year'] == ['2033'] and scope['month'] == ['1']
        assert scope['campus_id'] == ['1'] and scope['category'] == ['Health']


@pytest.mark.parametrize('mode,selected,expected', [('include', [1], 1), ('exclude', [1], 8),
                                                  ('exclude', list(range(1, 10)), 0)])
def test_coverage_and_export_links_share_the_selected_campus_scope(app, client, mode, selected, expected):
    _login_as(client, _create_user(app, role='director'))
    args = [('period', 'all'), ('campus_mode', mode), ('goal_year', '2024'),
            ('award_year', '2026'), ('calendar_year', '2032'), ('calendar_month', '12')]
    args.extend(('campus', str(value)) for value in selected)
    contexts = []
    def capture(sender, template, context, **extra):
        contexts.append(context)
    with template_rendered.connected_to(capture, app):
        page = parse_html(client.get('/director_dash', query_string=args, follow_redirects=True).text)
    context = contexts[-1]
    assert len(context['campus_chart']) == expected
    assert all((row['id'] in selected) == (mode == 'include') for row in context['campus_chart'])
    link = next(a for a in page.all('a') if a.text == 'Open Report')
    _, analytics, report = rendered(app, client, link.attrs['href'])
    assert context['campus_chart'] == report['campus_chart']
    assert context['conducted'] == report['conducted']
    links = analytics.one('nav', **{'aria-label': 'Report Exports'}).all('a')
    assert len(links) == 3
    for link in links:
        scope = parse_qs(urlsplit(link.attrs['href']).query)
        assert scope['campus_mode'] == [mode] and scope['campus'] == [str(value) for value in selected]


def test_invalid_dashboard_campus_scope_shows_error_without_broadening(app, client):
    _login_as(client, _create_user(app, role='director'))
    response = client.get('/director_dash?campus=bad&period=all', follow_redirects=True)
    assert response.status_code == 400
    assert 'Youth Coding Mentor' not in response.text and 'Community Food Drive' not in response.text


def test_attention_filter_groups_with_filters_not_actions(app, client):
    _login_as(client, _create_user(app, role='director'))
    _, page, _ = rendered(app, client, '/analytics?period=all')
    primary = page.one('form', **{'class': 'filter-form'})
    assert primary.one('select', name='attention')
    assert not page.one('nav', **{'aria-label': 'Report Exports'}).all('select')
    assert primary.one('input', name='activity_name').attrs['placeholder'] == 'Activity title'
    assert 'Search Activities' in primary.text


def test_filters_report_scope_count_and_removable_chips(app, client):
    _login_as(client, _create_user(app, role='director'))
    _, page, data = rendered(app, client, '/analytics?period=all&category=Environment&activity_name=clean')
    assert f"{data['total']} matching activities" in page.text
    assert data['total'] > 0
    assert all(row['event'].category == 'Environment' and 'clean' in row['event'].title.lower()
               for row in data['rows'])
    form = page.one('form', **{'class': 'filter-form'})
    assert form.one('input', name='activity_name').attrs['value'] == 'clean'
    assert 'selected' in form.one('select', name='category').one('option', value='Environment').attrs


def test_filters_hide_clear_all_until_a_filter_applies(app, client):
    _login_as(client, _create_user(app, role='director'))
    _, filtered, _ = rendered(app, client, '/analytics?period=all&category=Environment')
    clear = next(link for link in filtered.all('a') if link.text == 'Clear filters')
    assert clear.attrs['href'] == '/workspace/reports/results'
    _, plain, _ = rendered(app, client, clear.attrs['href'])
    assert 'selected' not in plain.one('select', name='category').one('option', value='Environment').attrs


def test_filters_zero_state_confirms_scope_and_recovery(app, client):
    _login_as(client, _create_user(app, role='director'))
    _, page, context = rendered(app, client, '/analytics?period=all&activity_name=NoSuchActivity')
    assert context['rows'] == [] and '0 matching activities' in page.text
    assert page.one('input', type='search', name='activity_name').attrs['value'] == 'NoSuchActivity'
    assert any(a.text == 'Clear filters' for a in page.all('a'))


def test_campus_picker_reads_as_one_of_the_advanced_filter_fields(app, client):
    _login_as(client, _create_user(app, role='director'))
    _, page, _ = rendered(app, client, '/analytics?period=all')
    picker = page.one('form', id='comparison-options')
    assert picker.one('select', name='campus_mode')
    assert len(picker.all('input', name='campus')) == 9
    _, excluded, data = rendered(app, client, '/analytics?period=all&campus=1&campus=2&campus_mode=exclude')
    assert len(data['campus_chart']) == 7
    assert all(row['id'] not in (1, 2) for row in data['campus_chart'])
    assert 'selected' in excluded.one('select', name='campus_mode').one('option', value='exclude').attrs
