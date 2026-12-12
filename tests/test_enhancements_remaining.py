from urllib.parse import urlencode

from app.models import db
from app.models.finding_review import FindingReview, FindingReviewEvent
from tests.test_workspace_overhaul import app, client, actors, sign_in
from tests.test_coordinator_needs_desktop import findings
from tests.test_finding_reviews import review_case
from tests.html_helpers import parse_html


def queue(page):
    return parse_html(page.text).one('nav', **{'class': 'na-tabs'})


def test_director_inspect_has_prescriptive_advice_without_review_storage(app, client, actors):
    app.config['FINDING_REVIEWS_ENABLED'] = False
    findings(1)
    sign_in(client, actors, 'director')
    response = client.get('/workspace/follow-up?period=all&finding_type=pending_attendance')
    action = parse_html(response.text).one('a', **{'class': 'na-action'})
    assert '/follow-up/advice?' in action.attrs['href']
    advice = client.get(action.attrs['href'])
    assert advice.status_code == 200
    assert 'Prescriptive advice' in advice.text and 'Attendance is locked' in advice.text
    assert 'Notify Coordinator' in advice.text
    assert FindingReview.query.count() == FindingReviewEvent.query.count() == 0
    sign_in(client, actors)
    assert client.get(action.attrs['href']).status_code == 403


def test_queue_views_stay_available_without_review_storage(app, client, actors):
    app.config['FINDING_REVIEWS_ENABLED'] = False
    findings(2)
    sign_in(client, actors)
    paths = [('your_action', 'Your Action'), ('waiting', 'Waiting for Another Role')]
    for view, label in paths:
        response = client.get('/workspace/follow-up?period=all&queue_tab='+view)
        assert response.status_code == 200
        selected = queue(response).one('a', **{'aria-current': 'page'})
        assert selected.text.startswith(label)
    response = client.get('/workspace/follow-up?period=all&review_tab=reviewed')
    assert queue(response).one('a', **{'aria-current': 'page'}).text.startswith('Reviewed History')
    assert len(queue(response).all('a')) == 4


def test_review_storage_keeps_shared_queue_and_exact_review_links(app, client, actors, review_case):
    response = client.get('/workspace/follow-up?period=all&finding_type=pending_attendance')
    assert response.status_code == 200
    assert len(queue(response).all('a')) == 4
    action = parse_html(response.text).one('a', **{'class': 'na-action'})
    assert '/finding-reviews/' in action.attrs['href']
    assert client.get(action.attrs['href']).status_code == 200
    response = client.get('/workspace/follow-up?period=all&review_tab=reviewed')
    assert response.status_code == 200
    assert queue(response).one('a', **{'aria-current': 'page'}).text.startswith('Reviewed History')
    assert FindingReview.query.count() == FindingReviewEvent.query.count() == 0


def test_ended_document_correction_is_locked(app, client, actors):
    from datetime import timedelta
    from app.models.event import Event
    from app.services.activity_workflow import local_now
    event = db.session.get(Event, 1)
    event.date = local_now() - timedelta(days=2)
    event.end_date = local_now() - timedelta(days=1)
    db.session.commit()
    sign_in(client, actors, 'director')
    assert client.post('/workspace/activities/1/documents/request-correction', data={
        'kind': 'terminal_report', 'milestone_id': 1, 'reason': 'Review the incomplete file.'
    }).status_code == 409
