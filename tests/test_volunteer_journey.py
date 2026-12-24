from tests.html_helpers import review_version
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from urllib.parse import urlencode

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

from app.models import db
from app.models.event import Event, Registration, ExternalParticipant
from app.models.notification import notify, Notification
from app.routes.events import _external_token
from app.services.activity_workflow import local_now
from tests.test_app import (app, client, _login_as, _create_user,
                            _seed_events, _seed_campuses)


def test_home_signup_uses_review_and_only_shows_open_places(app, client):
    uid = _create_user(app)
    _login_as(client, uid)
    event = db.session.get(Event, 1)
    event.nda_required = True
    event.nda_text = 'Private terms'
    event.nda_version = 'N1'
    db.session.get(Event, 2).lifecycle_status = 'cancelled'
    db.session.get(Event, 3).lifecycle_status = 'draft'
    db.session.get(Event, 4).slots = 0
    db.session.commit()
    page = client.get('/volunteer_dash').text
    assert 'Activities open for signup' in page
    review = '/opportunities/register/1?return_to=/volunteer_dash'
    assert review in page
    assert all(f'/opportunities/register/{i}?' not in page for i in (2, 3, 4))
    assert 'Private terms' in client.get(review).text
    assert client.post(review, data={'review_version': review_version(client, review),
                                     'accept_agreement': 'yes'}).status_code == 400
    assert not Registration.query.filter_by(user_id=uid).count()


def test_home_cancellation_requires_review_and_obeys_deadline(app, client):
    uid = _create_user(app)
    _login_as(client, uid)
    reg = Registration(event_id=1, user_id=uid, status='confirmed')
    db.session.add(reg)
    db.session.commit()
    page = client.get('/volunteer_dash').text
    assert '/opportunities/register/1?' not in page
    cancel = f'/registrations/{reg.id}/cancel?return_to=/volunteer_dash'
    assert cancel in page
    assert 'Yes, cancel my registration' in client.get(cancel).text
    assert reg.status == 'confirmed'
    reg.event.cancellation_deadline = local_now() - timedelta(minutes=1)
    db.session.commit()
    assert cancel not in client.get('/volunteer_dash').text


def test_join_and_withdraw(app, client):
    uid = _create_user(app, campus_id=1)
    event = db.session.get(Event, 1)
    event.nda_required = True
    event.nda_text = 'Private terms'
    event.nda_version = 'N1'
    db.session.commit()
    context = urlencode({'return_to': '/opportunities?campus=1&search=Coding&page=1'})
    join = '/opportunities/register/1?' + context
    assert 'Sign in to join' in client.get('/opportunities/1?' + context).text
    with app.app_context():
        login = client.post('/auth/login?' + urlencode({'next': join}),
                            data={'identifier': 'test@example.com', 'password': 'password123'})
    assert login.location == join
    with app.app_context():
        assert 'Private terms' in client.get(join).text
        assert client.post(join).status_code == 400
        data = {'review_version': review_version(client, join), 'accept_agreement': 'yes', 'accept_nda': 'yes', 'nda_version': 'old'}
        assert client.post(join, data=data).status_code == 400
        assert not Registration.query.count()
        data['nda_version'] = 'N1'
        result = client.post(join, data=data, headers={'X-Volunteer-Join': '1'})
        registration = Registration.query.filter_by(user_id=uid).one()
        assert result.json['destination'].startswith('/workspace/registrations/')
        assert 'Not recorded' in client.get(result.json['destination']).text
        assert client.get('/api/v1/volunteer/opportunities?event=1').json['selected']['state_code'] == 'registered'
        assert event.title in client.get('/workspace/registrations?view=upcoming').text
        cancel = f'/registrations/{registration.id}/cancel?' + context
        assert 'Yes, cancel my registration' in client.get(cancel).text
        assert 'return_to=' in client.post(cancel, data={'review_version': review_version(client, cancel)}).location
        assert event.title in client.get('/workspace/registrations?view=withdrawn').text
        assert client.post(cancel).status_code == 409
        data['review_version'] = review_version(client, join)
        client.post(join, data=data)
        client.post(join, data=data)
        assert Registration.query.one().status == 'confirmed'
        assert registration.nda_version == 'N1'


def test_cancelled_activity_and_personal_notification(app, client):
    uid = _create_user(app)
    _login_as(client, uid)
    reg = Registration(event_id=1, user_id=uid, status='confirmed')
    db.session.add(reg)
    db.session.get(Event, 1).lifecycle_status = 'cancelled'
    notify(uid, 'Schedule change', 'Cancelled', related_event_id=1)
    assert reg.event.title not in client.get('/volunteer_dash').text
    assert reg.event.title in client.get('/workspace/registrations?view=cancelled').text
    assert 'View registration' in client.get('/notifications?view=unread').text
    assert not client.get('/api/v1/volunteer/dashboard').json['calendar']
    other = app.test_client()
    _login_as(other, _create_user(app, email='other@example.com'))
    with app.app_context():
        assert other.get(f'/workspace/registrations/{reg.id}').status_code == 404
        other.post('/notifications/1/read')
        assert not Notification.query.one().is_read


def test_signed_link_withdrawal(app, client):
    row = Registration(event_id=1, status='confirmed',
                       external_participant=ExternalParticipant(id_number='PRIVATE-123'))
    db.session.add(row)
    db.session.commit()
    path = '/external/registrations/' + _external_token(row)
    invalid = client.get(path + 'bad')
    assert invalid.status_code == 404 and 'PRIVATE-123' not in invalid.text
    assert 'Confirm withdrawal' in client.get(path).text
    assert client.post(path + '/cancel', data={'review_version': review_version(client, path)}).status_code == 302
    assert 'Withdrawn' in client.get(path).text
    assert client.post(path + '/cancel').status_code == 409


def test_upcoming_degradation_and_stale_deadline(app, client, monkeypatch):
    uid = _create_user(app)
    _login_as(client, uid)
    reg = Registration(event_id=1, user_id=uid, status='pending')
    db.session.add(reg)
    db.session.commit()

    def unavailable(*args, **kwargs):
        raise OperationalError('unavailable', {}, None)

    monkeypatch.setattr('app.routes.events.get_recommendations', unavailable)
    body = client.get('/volunteer_dash').text
    assert 'Recommendations are unavailable' in body and reg.event.title in body
    path = f'/registrations/{reg.id}/cancel'
    assert client.get(path).status_code == 200
    reg.event.cancellation_deadline = local_now() - timedelta(minutes=1)
    db.session.commit()
    assert client.post(path).status_code == 409
    assert reg.status == 'pending'


def test_competing_for_final_place(app, tmp_path):
    db.session.remove()
    engine = create_engine('sqlite:///' + (tmp_path / 'race.db').as_posix())
    db._app_engines[app][None] = engine
    db.create_all()
    _seed_campuses()
    _seed_events()
    db.session.get(Event, 1).slots = 1
    db.session.commit()
    ids = [_create_user(app, email=f'person{i}@example.com') for i in range(2)]
    gate = Barrier(2)

    def join(uid):
        browser = app.test_client()
        _login_as(browser, uid)
        version = review_version(browser, '/opportunities/register/1')
        gate.wait(timeout=10)
        return browser.post('/opportunities/register/1', data={'review_version': version, 'accept_agreement': 'yes'}).location

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(join, ids))
    assert sum('/workspace/registrations/' in result for result in results) == 1
    assert Registration.query.count() == 1
    db.session.remove()
    engine.dispose()


def test_onboarding_preserves_join_context(app, client):
    from tests.test_auth_remake import signup_data
    from app.models.user import Interest, Skill
    from app.models.policy import TermsRevision, PrivacyRevision
    interest = Interest(name='Education & Literacy')
    skill = Skill(name='Teaching/Tutoring')
    skill.interests.append(interest)
    db.session.add_all([interest, skill, TermsRevision(title='Terms', body='Read me', version='1'),
                        PrivacyRevision(title='Privacy', body='Notice', version='1')])
    db.session.commit()
    target = '/opportunities/register/1?campus=1&search=Coding'
    query = '?' + urlencode({'next': target})
    result = client.post('/auth/interests' + query, data={'interests': interest.id, 'skills': skill.id})
    assert '/auth/register?next=' in result.location
    data = signup_data()
    data.update(password='StrongPassword1!', password_confirmation='StrongPassword1!',
                terms_accepted='on', privacy_acknowledged='on')
    result = client.post(result.location, data=data)
    assert '/auth/login?next=' in result.location
    assert client.post(result.location, data={'identifier': data['email'],
                                             'password': data['password']}).location == target


def test_failed_notification_update_is_retryable(app, client, monkeypatch):
    uid = _create_user(app)
    _login_as(client, uid)
    notify(uid, 'Update', 'Read me')

    def unavailable():
        raise OperationalError('unavailable', {}, None)

    with monkeypatch.context() as patch:
        patch.setattr(db.session, 'commit', unavailable)
        response = client.post('/notifications/1/read?view=unread', follow_redirects=True)
        assert 'Could not mark' in response.text and not Notification.query.one().is_read
    assert client.post('/notifications/1/read').status_code == 302
    assert Notification.query.one().is_read


def test_filters_and_invalid_return_paths(app, client):
    _login_as(client, _create_user(app))
    query = '?campus=1&campus_mode=exclude&search=Coding'
    assert not client.get('/api/v1/volunteer/opportunities' + query).json['activities']
    assert 'No opportunities match' in client.get('/opportunities' + query).text
    for bad in ['//example.org', '/%2fexample.org', '/%5cexample.org', 'https://example.org']:
        page = client.get('/opportunities/1?' + urlencode({'return_to': bad}))
        assert 'class="activity-back" href="/opportunities"' in page.text


def test_retry_check_is_limited_to_the_event_and_owner(app, client):
    uid = _create_user(app)
    other = _create_user(app, email='other@example.com')
    _login_as(client, uid)
    db.session.add_all([Registration(user_id=uid, event_id=1, status='confirmed'),
                        Registration(user_id=uid, event_id=2, status='pending'),
                        Registration(user_id=other, event_id=1, status='confirmed')])
    db.session.commit()
    data = client.get('/api/v1/volunteer/registrations?event_id=1').json
    assert [row['event_id'] for row in data['registrations']] == [1]
    assert data['registrations'][0]['attendance'] == 'Not recorded'


def test_failed_join_does_not_claim_confirmation(app, client, monkeypatch):
    _login_as(client, _create_user(app))

    def unavailable():
        raise OperationalError('unavailable', {}, None)

    with monkeypatch.context() as patch:
        patch.setattr(db.session, 'commit', unavailable)
        response = client.post('/opportunities/register/1', data={'review_version': review_version(client, '/opportunities/register/1'), 'accept_agreement': 'yes'},
                               headers={'X-Volunteer-Join': '1'})
        assert response.status_code == 503
    assert not client.get('/api/v1/volunteer/registrations?event_id=1').json['registrations']


def test_expired_recovery_preserves_destination(client):
    result = client.get('/auth/reset-password/invalid?next=/opportunities/1', follow_redirects=True)
    assert 'invalid or has expired' in result.text
    assert '/auth/login?next=/opportunities/1' in result.text


def test_schedule_and_restored_registration_require_current_review(app, client):
    _login_as(client, _create_user(app))
    event = db.session.get(Event, 1)
    join = '/opportunities/register/1'
    stale = review_version(client, join)
    event.date += timedelta(days=7)
    event.cancellation_deadline = event.date - timedelta(days=1)
    db.session.commit()

    def signup(version):
        return client.post(join, data=dict(accept_agreement='yes', review_version=version))

    assert signup(stale).status_code == 400
    assert not Registration.query.count()
    assert signup(review_version(client, join)).status_code == 302
    reg = Registration.query.one()
    path = f'/registrations/{reg.id}/cancel'
    old = review_version(client, path)
    event.cancellation_deadline -= timedelta(hours=1)
    db.session.commit()
    assert client.post(path, data=dict(review_version=old)).status_code == 409
    current = dict(review_version=review_version(client, path))
    assert client.post(path, data=current).status_code == 302
    assert signup(review_version(client, join)).status_code == 302
    assert client.post(path, data=current).status_code == 409
    assert Registration.query.one().status == 'confirmed'


def test_venue_change_requires_fresh_signup_review(app, client):
    _login_as(client, _create_user(app))
    event = db.session.get(Event, 1)
    event.location = 'Hall A'
    db.session.commit()
    path = '/opportunities/register/1'
    fields = dict(accept_agreement='yes', review_version=review_version(client, path))
    event.location = 'Hall B'
    db.session.commit()
    stale = client.post(path, data=fields)
    assert stale.status_code == 400
    assert 'Hall B' in stale.text and 'Review the current location' in stale.text
    assert 'value="yes" required checked' not in stale.text
    result = client.post(path, data=fields, headers={'X-Volunteer-Join': '1'})
    assert 'Review the current location' in client.get(result.json['destination']).text
    assert not Registration.query.count()
    fields['review_version'] = review_version(client, path)
    assert client.post(path, data=fields).status_code == 302
    assert Registration.query.one().status == 'confirmed'


def test_closed_deadline_is_disclosed_before_joining(app, client):
    _login_as(client, _create_user(app))
    event = db.session.get(Event, 1)
    event.cancellation_deadline = local_now() - timedelta(minutes=1)
    db.session.commit()
    body = client.get('/opportunities/register/1').text
    assert 'Withdrawal is closed' in body and 'Philippine Time' in body
    assert body.index('Withdrawal is closed') < body.index('name="accept_agreement"')
