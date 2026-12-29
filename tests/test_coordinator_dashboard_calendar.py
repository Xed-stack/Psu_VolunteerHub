"""The dashboard calendar shares a campus schedule without changing report scope."""
from datetime import datetime
from urllib.parse import parse_qs, urlsplit

import pytest

from app.models import db
from app.models.event import Event
from tests.html_helpers import parse_html
from tests.test_app import app, client, _create_user, _login_as


@pytest.mark.parametrize('path', ['/coordinator/calendar?year=2026&month=10&campus_id=2',
                                  '/coordinator/calendar?year=2026&month=10'])
def test_calendar_shows_the_full_month_for_only_the_coordinators_campus(app, client, path):
    for title, date, campus in [
        ('Earlier campus event', datetime(2026, 10, 2, 9), 1),
        ('Later campus event', datetime(2026, 10, 29, 14), 1),
        ('Same-day campus event', datetime(2026, 10, 29, 16), 1),
        ('Other campus calendar event', datetime(2026, 10, 29, 12), 2),
        ('Outside calendar month', datetime(2026, 11, 2, 9), 1),
    ]:
        db.session.add(Event(title=title, description='Calendar test', date=date,
                             campus_id=campus, category='Environment'))
    db.session.commit()
    _login_as(client, _create_user(app, role='coordinator', campus_id=1))
    page = parse_html(client.get(path).get_data(as_text=True))
    table = page.one('div', role='grid')
    assert 'Earlier campus event' in table.text and 'Later campus event' in table.text
    assert 'Same-day campus event' in table.text and '04:00 PM' in table.text
    assert 'Other campus calendar event' not in table.text and 'Outside calendar month' not in table.text
    assert len(table.all('span', role='columnheader')) == 7
    assert len(table.all('div', role='gridcell')) in (28, 35, 42)
    same_day = [cell for cell in table.all('div', role='gridcell') if 'Same-day campus event' in cell.text]
    assert len(same_day) == 1 and 'Later campus event' in same_day[0].text
    links = [link for link in table.all('a') if 'unical-event' in link.attrs.get('class', '').split()]
    assert len(links) >= 3
    for link in links:
        target = urlsplit(link.attrs['href'])
        assert target.path.startswith('/workspace/activities/')
        assert parse_qs(target.query)['return_to'] == [path]


def test_calendar_month_links_preserve_dashboard_state_and_roll_years(app, client):
    _login_as(client, _create_user(app, role='coordinator', campus_id=1))
    page = parse_html(client.get('/coordinator/calendar?year=2026&month=12&category=Environment').get_data(as_text=True))
    next_url = page.one('a', **{'aria-label': 'Next month'}).attrs['href']
    query = parse_qs(urlsplit(next_url).query)
    assert query == {'year': ['2027'], 'month': ['1'], 'category': ['Environment']}
    january = parse_html(client.get(next_url).get_data(as_text=True))
    previous = january.one('a', **{'aria-label': 'Previous month'}).attrs['href']
    assert parse_qs(urlsplit(previous).query) == dict(query, year=['2026'], month=['12'])


@pytest.mark.parametrize('scope', ['year=2000&month=1',
                                  'year=10000&month=99',
                                  'year=invalid&month=invalid',
                                  'year=1&month=1',
                                  'year=9999&month=12'])
def test_empty_and_invalid_calendar_months_remain_usable(app, client, scope):
    _login_as(client, _create_user(app, role='coordinator', campus_id=1))
    response = client.get('/coordinator/calendar?' + scope)
    assert response.status_code == 200
    page = parse_html(response.get_data(as_text=True))
    assert page.one('div', role='grid')
    assert bool(page.all('a', **{'aria-label': 'Previous month'})) == (scope != 'year=1&month=1')
    assert bool(page.all('a', **{'aria-label': 'Next month'})) == (scope != 'year=9999&month=12')
    if scope.startswith('year=2000'):
        assert not page.all('span', **{'class': 'unical-event__meta'})
        assert 'No scheduled activities' in page.text
