"""Coordinator and Director Needs Attention queues keep their actions in scope."""
from datetime import timedelta

from app.models import db
from app.models.event import Event, ExternalParticipant, Registration
from app.services.activity_workflow import local_now
from tests.test_workspace_overhaul import app, client, actors, sign_in
from tests.test_finding_reviews import review_case, active, post
from tests.test_ui_reimagining import screen
from tests.html_helpers import parse_html


def findings(count=6):
    from flask import current_app
    current_app.config['ATTENDANCE_DEFAULTS_EFFECTIVE_FROM'] = local_now().isoformat() + '+08:00'
    now = local_now()
    for index in range(count):
        event = Event(title=f'Coordinator finding {index}', description='Synthetic',
                      date=now - timedelta(days=2, minutes=index), end_date=now - timedelta(days=1),
                      campus_id=1, lifecycle_status='approved')
        participant = ExternalParticipant(id_number=f'coord-desktop-{index}', name='Test participant')
        db.session.add_all([event, participant])
        db.session.flush()
        db.session.add(Registration(event_id=event.id, external_participant_id=participant.id, status='confirmed'))
    db.session.commit()


def reviewed_desktop(page):
    return page.one('div', **{'class': 'needs-desktop'})


def active_board(page):
    return page.one('div', **{'class': 'na-board'})


def test_coordinator_generated_queue_opens_scoped_activity_records(client, app, actors):
    findings()
    sign_in(client, actors)
    response, data = screen(client, app, '/workspace/follow-up?period=all')
    page = parse_html(response.text)
    surface = active_board(page)
    assert surface.one('nav', **{'aria-label': 'Queue views'})
    assert 'Overdue status requires a configured deadline.' in surface.text
    assert 'Coordinator' in surface.text
    assert len(surface.all('a', **{'class': 'na-action'})) == 5
    assert len(data['items']) == 5 and data['total'] >= 6
    assert sum(data['category_counts'].values()) == data['total']
    assert 'Export CSV' not in surface.text and 'Remind Coordinator' not in surface.text
    assert all('/workspaces/activities?' in action.attrs['href']
               for action in surface.all('a', **{'class': 'na-action'}))
    assert all('record=' in action.attrs['href'] and 'detail=' in action.attrs['href']
               for action in surface.all('a', **{'class': 'na-action'}))


def test_date_order_precedes_pagination_for_both_roles(client, app, actors):
    findings()
    for role in ('coordinator', 'director'):
        sign_in(client, actors, role)
        app.config['FINDING_REVIEWS_ENABLED'] = role == 'director'
        url = '/workspace/follow-up?period=all&review_group=attendance&sort='
        for order, first in [('newest', 0), ('oldest', 5)]:
            response, data = screen(client, app, url + order)
            rows = data.get('board_items', data['items'])
            assert rows[0]['event'].title == f'Coordinator finding {first}'
            opposite = 'oldest' if order == 'newest' else 'newest'
            assert f'Show {opposite} first' in response.text


def test_coordinator_category_links_keep_scope_and_counts(client, app, actors):
    findings()
    sign_in(client, actors)
    _, all_data = screen(client, app, '/workspace/follow-up?period=all')
    _, scoped = screen(client, app, '/workspace/follow-up?period=all&review_group=attendance')
    assert scoped['category_counts'] == all_data['category_counts']
    assert all_data['total'] >= 6 and scoped['total'] < all_data['total']
    response, _ = screen(client, app, '/workspace/follow-up?period=all&review_group=attendance')
    assert active_board(parse_html(response.text)).one('nav', **{'aria-label': 'Queue views'})
    assert client.get('/workspace/follow-up?period=all&review_group=invalid').status_code == 400


def test_coordinator_action_tabs_filter_and_highlight(client, app, actors):
    findings(3)
    sign_in(client, actors)
    response, data = screen(client, app, '/workspace/follow-up?period=all&queue_tab=your_action')
    tabs = parse_html(response.text).one('nav', **{'class': 'na-tabs'}).all('a')
    assert len(tabs) == 3
    assert [tab.text for tab in tabs if tab.attrs.get('aria-current') == 'page'][0].startswith('All open tasks')
    assert data['total'] == data['queue_counts']['active']
    response, data = screen(client, app, '/workspace/follow-up?period=all&queue_tab=waiting')
    tabs = parse_html(response.text).one('nav', **{'class': 'na-tabs'}).all('a')
    assert [tab.text for tab in tabs if tab.attrs.get('aria-current') == 'page'][0].startswith('Waiting for others')
    assert data['total'] == data['queue_counts']['waiting'] == 0
    assert client.get('/workspace/follow-up?queue_tab=invalid').status_code == 400


def test_coordinator_reviewed_queue_uses_five_rows_and_read_only_actions(client, app, actors, review_case):
    app.config['FINDING_REVIEWS_ENABLED'] = True
    findings(5)
    cases = active(client, app)
    for item in cases:
        assert post(client, item).status_code == 302
    expected = len(cases)
    sign_in(client, actors)
    response, data = screen(client, app, '/workspace/follow-up?period=all&review_tab=reviewed')
    surface = active_board(parse_html(response.text))
    assert data['page_size'] == 5 and data['total'] == expected
    assert data['pages'] == max(1, (expected + 4) // 5)
    assert data['tab_counts']['reviewed'] == expected and sum(data['category_counts'].values()) == expected
    _, generated = screen(client, app, '/workspace/follow-up?period=all')
    assert generated['reviewed_count'] == expected
    assert len(surface.all('a', **{'class': 'na-action'})) == 5
    assert 'Export CSV' not in surface.text and 'Remind Coordinator' not in surface.text
    actions = surface.all('a', **{'class': 'na-action'})
    assert len(actions) == 5 and all(action.text == 'View assessment' for action in actions)
    assert any(current.text.startswith('Completed reviews')
               for current in surface.all('a', **{'aria-current': 'page'}))


def test_director_review_queue_keeps_director_actions(client, app, review_case):
    response, data = screen(client, app, '/workspace/follow-up?period=all')
    surface = active_board(parse_html(response.text))
    assert surface.one('nav', **{'aria-label': 'Queue views'})
    assert surface.one('form', **{'class': 'needs-sort'})
    assert 'Export CSV' in surface.text and data['page_size'] == 5
