"""Activity journeys retain context, evidence states and authorization."""
from tests.html_helpers import review_version
from datetime import timedelta
from html import unescape
import re
from urllib.parse import urlencode, urlsplit, parse_qs

from app.models import db
from app.models.event import Event, Registration
from app.routes.events import _agreement_for
from app.services.activity_workflow import local_now
from tests.test_workspace_overhaul import app, client, actors, sign_in


def upcoming():
    event = Event.query.first()
    event.date = local_now() + timedelta(days=10)
    event.end_date = event.date + timedelta(hours=2)
    event.cancellation_deadline = event.date - timedelta(days=1)
    event.lifecycle_status = 'approved'
    event.slots = 20
    db.session.commit()
    return event


def test_schedule_filter_applies_before_paging_and_preserves_join_choice(client, actors):
    sign_in(client, actors, 'volunteer')
    target = upcoming()
    target.title = 'Schedule check reading'
    booked = Event(title='Schedule check booked', date=target.date, end_date=target.end_date,
                   campus_id=target.campus_id, description='Reading', slots=8, lifecycle_status='approved')
    signup = Registration(event=booked, user_id=actors['volunteer'], status='confirmed')
    db.session.add(signup)
    for index in range(10):
        db.session.add(Event(title=f'Schedule check overlap {index}', date=target.date,
                             campus_id=target.campus_id, description='Reading', slots=8, lifecycle_status='approved'))
    free = Event(title='Schedule check later', date=target.end_date, description='Reading',
                 campus_id=target.campus_id, slots=2, lifecycle_status='approved')
    db.session.add(free)
    full = Event(title='Schedule check full', date=target.end_date, description='Reading',
                 campus_id=target.campus_id, slots=1, lifecycle_status='approved')
    db.session.add(Registration(event=full, user_id=actors['other'], status='confirmed'))
    db.session.commit()
    url = '/opportunities?search=Schedule+check'
    page = client.get(url)
    assert page.status_code == 200 and 'Schedule conflict' in page.text
    assert 'Review before signing up Schedule check reading' in page.text
    filtered = client.get(url + '&available=1')
    assert filtered.status_code == 200
    assert 'Schedule check later' in filtered.text and 'Schedule check overlap' not in filtered.text
    assert 'Schedule check booked' not in filtered.text and 'Schedule check reading' not in filtered.text
    assert 'Schedule check full' not in filtered.text
    assert 'available=1' in filtered.text
    signup.status = 'cancelled'
    db.session.commit()
    assert 'Schedule check reading' in client.get(url + '&available=1').text
    public = client.application.test_client().get(url + '&available=1')
    assert 'Schedule conflict' not in public.text and 'data-save-preferences' not in public.text


def test_schedule_comparison_and_upcoming_registration_actions(client, actors):
    sign_in(client, actors, 'volunteer')
    first = upcoming()
    first.title = 'Itinerary first'
    first.end_date = first.date + timedelta(days=1)
    later = Event(title='Itinerary later', date=first.date + timedelta(days=3),
                  description='Community', campus_id=first.campus_id, slots=1, lifecycle_status='approved')
    db.session.add(later)
    db.session.commit()
    listing = client.get('/opportunities?search=Itinerary').text
    assert first.end_date.strftime('%b %d, %Y at %I:%M %p') in listing
    assert '1 slot remaining' in listing and 'Not specified' in listing
    early = Registration(event=first, user_id=actors['volunteer'], status='confirmed')
    late = Registration(event=later, user_id=actors['volunteer'], status='pending')
    db.session.add_all([early, late])
    db.session.commit()
    for view in ('all', 'upcoming'):
        html = client.get('/workspace/registrations?view=' + view).text
        assert html.index(f'id="registration-{early.id}"') < html.index(f'id="registration-{late.id}"')
        assert f'/registrations/{early.id}/calendar.ics' in html
        assert f'/registrations/{late.id}/calendar.ics' not in html
        assert f'/registrations/{late.id}/cancel' in html
    first.cancellation_deadline = local_now() - timedelta(hours=1)
    db.session.commit()
    assert f'/registrations/{early.id}/cancel' not in client.get('/workspace/registrations').text


def test_schedule_warning_and_private_calendar(client, actors):
    sign_in(client, actors, 'volunteer')
    event = upcoming()
    other = Event(title='Garden, cleanup; ' + 'ñ' * 60, campus_id=event.campus_id,
                  date=event.date - timedelta(minutes=30), end_date=event.date + timedelta(minutes=15),
                  description='Private details', location='Hall\nATTENDEE:test', slots=10,
                  lifecycle_status='approved')
    row = Registration(event=other, user_id=actors['volunteer'], status='confirmed')
    db.session.add_all([other, row])
    db.session.commit()
    join = f'/opportunities/register/{event.id}'
    for path in (join, f'/opportunities/{event.id}'):
        html = client.get(path).text
        assert 'Schedule conflict' in html and 'Garden, cleanup' in html
    url = f'/registrations/{row.id}/calendar.ics'
    home = client.get('/volunteer_dash')
    assert 'Cancel your registration before' in home.text and url in home.text
    assert url in client.get('/workspace/registrations').text
    assert url in client.get(f'/workspace/registrations/{row.id}').text
    result = client.get(url)
    assert result.mimetype == 'text/calendar' and 'attachment' in result.headers['Content-Disposition']
    assert all(len(line) <= 75 for line in result.data.split(b'\r\n'))
    calendar = result.text.replace('\r\n ', '')
    assert 'SUMMARY:Garden\\, cleanup\\; ' + 'ñ' * 60 in calendar
    assert '\nATTENDEE:' not in calendar and 'Private details' not in calendar
    assert (other.date - timedelta(hours=8)).strftime('DTSTART:%Y%m%dT%H%M%SZ') in calendar
    other.end_date = event.date
    db.session.commit()
    assert 'Schedule conflict' not in client.get(join).text
    other.end_date += timedelta(minutes=15)
    row.status = 'cancelled'
    db.session.commit()
    assert 'Schedule conflict' not in client.get(join).text and client.get(url).status_code == 404
    row.status = 'confirmed'
    row.user_id = actors['other']
    db.session.commit()
    assert 'Schedule conflict' not in client.get(join).text and client.get(url).status_code == 404


def test_registration_actions_return_to_filtered_row(client, actors):
    sign_in(client, actors, 'volunteer')
    reg = Registration(event=upcoming(), user_id=actors['volunteer'], status='confirmed')
    db.session.add(reg)
    db.session.commit()
    listing = '/workspace/registrations?view=upcoming&status=confirmed'
    origin = f'{listing}#registration-{reg.id}'
    links = re.findall(r'href="([^"]+)"', unescape(client.get(listing).text))
    for path, action in [(f'/workspace/registrations/{reg.id}', 'View my activities'),
                         (f'/registrations/{reg.id}/cancel', 'Keep my registration')]:
        link = next(url for url in links if urlsplit(url).path == path)
        assert parse_qs(urlsplit(link).query)['return_to'] == [origin]
        assert f'href="{origin}">{action}</a>' in unescape(client.get(link).text)
    assert reg.status == 'confirmed'


def test_registered_detail_and_withdrawal_keep_filtered_origin(client, actors):
    sign_in(client, actors, 'volunteer')
    event = upcoming()
    reg = Registration(event_id=event.id,user_id=actors['volunteer'],status='confirmed')
    db.session.add(reg); db.session.commit()
    origin = '/opportunities?search=tree&campus=1&campus=2&page=3'
    query = '?' + urlencode({'return_to':origin})
    html = unescape(client.get(f'/opportunities/{event.id}'+query).text)
    assert f'/workspace/registrations/{reg.id}?' in html
    assert 'View registration</a>' in html
    assert 'href="'+origin+'"' in html
    path = f'/registrations/{reg.id}/cancel'+query
    html = unescape(client.get(path).text)
    assert 'Back to Registration' in html and f'/workspace/registrations/{reg.id}?' in html
    response = client.post(path, data={'review_version': review_version(client, path)})
    assert urlsplit(response.location).path == f'/workspace/registrations/{reg.id}'
    assert parse_qs(urlsplit(response.location).query)['return_to'] == [origin]
    assert reg.status == 'cancelled'
    html = unescape(client.get(response.location).text)
    assert 'href="'+origin+'"' in html


def test_join_lands_on_registration_and_fresh_get_excludes_consent(client, actors):
    sign_in(client, actors, 'volunteer')
    event = upcoming(); event.nda_required=True; event.nda_text='Authored NDA'; event.nda_version='private-version'
    db.session.commit()
    origin='/opportunities?search=100%25_&campus=1&campus=2'
    query='?'+urlencode({'return_to':origin,'campus':[1,2]},doseq=True)
    url=f'/opportunities/register/{event.id}'+query
    assert client.post(url,data={'review_version': review_version(client, url), 'accept_agreement':'yes'}).status_code == 400
    fresh=client.get(url).text
    assert not re.search(r'<input\b[^>]*\schecked(?:\s|>|=)',fresh) and 'data-no-draft' in fresh
    assert 'href="#participation-agreement"' in fresh
    assert 'id="participation-agreement"' in fresh
    assert 'name="nda_version" value="private-version"' in fresh
    assert 'private-version' not in re.sub(r'<input\b[^>]*>', '', fresh)
    stale = client.post(url, data={'review_version': review_version(client, url), 'accept_agreement': 'yes', 'accept_nda': 'yes', 'nda_version': 'old'})
    assert stale.status_code == 400
    assert not Registration.query.filter_by(event_id=event.id, user_id=actors['volunteer']).first()
    response=client.post(url,data={'review_version': review_version(client, url), 'accept_agreement':'yes','accept_nda':'yes'})
    reg=Registration.query.filter_by(event_id=event.id,user_id=actors['volunteer']).one()
    assert urlsplit(response.location).path == f'/workspace/registrations/{reg.id}'
    assert parse_qs(urlsplit(response.location).query)['campus']==['1','2']
    assert reg.policy_accepted_at and reg.nda_accepted_at
    joined = client.get(response.location).text
    assert joined.index('View Activity Details') < joined.index('Withdrawal Deadline')
    client.post(url, data={'accept_agreement': 'yes', 'accept_nda': 'yes'})
    assert Registration.query.filter_by(event_id=event.id, user_id=actors['volunteer']).count() == 1


def test_cancelled_detail_unlimited_capacity_and_safe_back(client, actors):
    sign_in(client, actors, 'volunteer')
    event=upcoming();event.slots=0;db.session.commit()
    html=client.get(f'/opportunities/{event.id}?return_to=https://example.org').text
    assert 'No capacity limit' in html and 'href="https://example.org"' not in html
    event.lifecycle_status='cancelled';event.cancellation_reason='Authored closure reason';db.session.commit()
    html=client.get(f'/opportunities/{event.id}').text
    assert 'Authored closure reason' in html and 'This activity has started.' not in html
    assert 'Review before signing up</a>' not in html


def test_workspace_primary_action_and_registration_isolation(client, actors, monkeypatch):
    sign_in(client, actors)
    event=upcoming()
    reg=Registration(event_id=event.id,user_id=actors['volunteer'],status='confirmed')
    db.session.add(reg)
    db.session.commit()
    response = client.get(f'/workspace/activities/{event.id}', follow_redirects=True)
    assert response.status_code == 200
    assert response.request.args['record'] == str(event.id)

    def activity(detail='attendance'):
        query = response.request.args.to_dict()
        query['detail'] = detail
        return client.get('/api/v1/workspaces/activities', query_string=query).json['selected']

    assert activity('summary')['workflow']['edit']['readonly_reason'] is None
    selected = activity()
    assert not selected['workflow']['attendance_url']
    assert not selected['detail_data']['can_edit']
    clock = event.date - timedelta(minutes=30)
    monkeypatch.setattr('app.routes.api_v1_activities.local_now', lambda: clock)
    selected = activity()
    assert selected['readiness']['action'] == 'Record attendance'
    assert selected['workflow']['attendance_missing'] == 1
    assert selected['readiness']['attendance_transition_ms'] > 0
    assert parse_qs(urlsplit(selected['workflow']['attendance_url']).query)['detail'] == ['attendance']
    assert selected['detail_data']['can_edit']
    clock = event.end_date
    selected = activity()
    assert selected['readiness']['action'] == 'Record attendance'
    assert selected['detail_data']['can_edit']
    clock = event.end_date.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    selected = activity()
    assert selected['readiness']['action'] == 'Complete evidence'
    assert selected['workflow']['attendance_missing'] == 0
    assert selected['readiness']['attendance_transition_ms'] is None
    assert selected['workflow']['attendance_url']
    assert not selected['detail_data']['can_edit']
    event.end_date=None;db.session.commit()
    assert not activity()['detail_data']['can_edit']
    sign_in(client,actors,'other')
    assert client.get(f'/workspace/activities/{event.id}').status_code==404
    assert client.get(f'/workspace/registrations/{reg.id}').status_code==403


def test_default_agreement_and_authored_policy(client, actors):
    event=upcoming();event.participation_agreement_text='Authored agreement text.';db.session.commit()
    assert _agreement_for(event)['body']=='Authored agreement text.'
    event.participation_agreement_text=None
    from app.models.policy import ParticipationAgreementRevision
    ParticipationAgreementRevision.query.delete();db.session.commit()
    assert 'withdraw before the withdrawal deadline' in _agreement_for(event)['body']


def test_search_and_unavailable_activities_keep_a_route_back(client, actors):
    sign_in(client, actors, 'volunteer')
    event = upcoming()
    empty = client.get('/opportunities?search=zzzz_nomatchingactivity')
    assert 'No opportunities match these filters' in empty.text
    assert 'Clear filters' in empty.text
    event.slots = 1
    db.session.add(Registration(event_id=event.id, user_id=actors['other'], status='confirmed'))
    db.session.commit()
    path = f'/opportunities/{event.id}'
    full = client.get(path)
    assert 'No slots are currently available' in full.text
    assert 'Review before signing up' not in full.text
    event.date = local_now() - timedelta(minutes=10)
    event.slots = 3
    db.session.commit()
    closed = client.get(path)
    assert 'This activity has started' in closed.text
    assert 'Review before signing up' not in closed.text
    assert all('Browse Activities' in page.text for page in (full, closed))
