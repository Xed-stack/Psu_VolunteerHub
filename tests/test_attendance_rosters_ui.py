"""Connected roster UX preserves scope, recording windows and named imports."""
import io
from datetime import timedelta
from urllib.parse import urlsplit, parse_qs
import pytest
from app.models import db
from app.models.event import Event,Registration,Attendance
from app.models.workspace import ExternalGroup
from app.services.activity_workflow import local_now
from tests.test_app import app,client,_create_user
from tests.test_workspace_overhaul import actors,sign_in
from tests.html_helpers import parse_html


@pytest.fixture(autouse=True)
def legacy_roster_templates(monkeypatch, request):
    """These parser assertions cover server templates, not the React shell."""
    if request.node.originalname not in (
            'test_attendance_saves_only_listed_rows_in_one_roster',
            'test_workspace_roster_search_and_attendance_status_are_scoped'):
        monkeypatch.setattr('app.ui.vite_entry', lambda source: None)


@pytest.fixture
def ongoing(app,actors):
    event=db.session.get(Event,1)
    now=local_now();event.date=now-timedelta(hours=1);event.end_date=now+timedelta(hours=1);event.lifecycle_status='approved'
    reg=Registration(event_id=1,user_id=actors['volunteer'],status='confirmed')
    db.session.add(reg);db.session.commit()
    return reg.id


def test_attendance_saves_only_listed_rows_in_one_roster(client,app,actors,ongoing):
    sign_in(client,actors)
    for number in range(5):
        user_id=_create_user(app,email=f'bulk-{number}@rosters.test',campus_id=1,name=f'Bulk Volunteer {number}')
        db.session.add(Registration(event_id=1,user_id=user_id,status='confirmed'))
    cancelled_id=_create_user(app,email='cancelled@rosters.test',campus_id=1,name='Cancelled Volunteer')
    db.session.add(Registration(event_id=1,user_id=cancelled_id,status='cancelled'))
    db.session.commit()
    client.post('/workspace/activities/1/external/new',data={'roster':'External Person'})
    assert client.post('/attendance', data={'event_id': 1, 'mark_all_attended': '1'}).status_code == 400
    assert Attendance.query.count() == 0
    url = f'/api/v1/workspaces/activities?year={local_now().year}&record=1&detail=attendance'
    def roster(query=''):
        return client.get(url + query).json['selected']['detail_data']
    page = roster()
    assert page['attendance_counts'] == {'unmarked': 6}
    assert len(page['registrations']) == 5
    external = roster('&roster=external')['registrations'][0]['id']
    cancelled = Registration.query.filter_by(event_id=1, user_id=cancelled_id).one()
    for invalid in (external, cancelled.id):
        assert client.post('/attendance', data={'event_id': 1, 'registration_id': invalid, 'status': 'present'}).status_code == 403
    filtered = roster('&roster_q=Bulk+Volunteer+1')
    assert filtered['total'] == 1 and filtered['attendance_counts'] == {'unmarked': 6}
    target = filtered['registrations'][0]['id']
    assert client.post('/attendance', data={'event_id': 1, 'registration_id': target, 'status': 'absent'}).status_code == 302
    ids = [row['id'] for row in page['registrations'] if row['id'] != target]
    assert client.post('/attendance', data={'event_id': 1, 'registration_id': ids, 'status': ['present'] * len(ids)}).status_code == 302
    assert roster()['attendance_counts'] == {'present': 4, 'absent': 1, 'unmarked': 1}
    assert roster('&roster=external')['attendance_counts'] == {'unmarked': 1}
    assert cancelled.attendance_record is None
    assert client.post('/workspace/activities/1/external', data={
        'action': 'attendance', 'registration_id': ids[0], 'status': 'absent'}).status_code == 403


def test_interactive_attendance_scope_and_stale_marks(client, actors, ongoing):
    import json
    sign_in(client, actors)
    user = db.session.get(Registration, ongoing).user
    user.id_number = 'PSU-1234'
    db.session.commit()
    url = f'/api/v1/workspaces/activities?year={local_now().year}&record=1&detail=attendance&roster_view=interactive'
    roster = client.get(url).json['selected']['detail_data']
    assert roster['registrations'][0]['student_id'] == 'PSU-1234'
    assert not client.get(url + '&roster=external').json['selected']['detail_data']['registrations']
    def save(status, previous):
        return client.post('/attendance', data={'event_id': 1,
            'attendance_changes': json.dumps([[ongoing, status, previous]])})
    assert save('absent', '').status_code == 302
    assert save('present', '').status_code == 409
    assert Attendance.query.filter_by(registration_id=ongoing).one().status == 'absent'
    assert save('present', 'absent').status_code == 302
    sign_in(client, actors, 'director')
    assert not client.get(url).json['selected']['detail_data']['registrations']


def test_workspace_roster_search_and_attendance_status_are_scoped(client, actors, ongoing):
    sign_in(client, actors)
    year = local_now().year
    url = f'/api/v1/workspaces/activities?year={year}&record=1&detail=attendance'
    internal = client.get(url + '&roster_q=nomatch').json['selected']['detail_data']
    assert internal['total'] == 0
    client.post('/workspace/activities/1/external/new', data={'roster': 'Filtered Person'})
    external = client.get(url + '&roster=external&roster_q=Filtered').json['selected']['detail_data']
    assert external['total'] == 1
    assert external['registrations'][0]['name'] == 'Filtered Person'
    assert client.get(url + '&roster=external&attendance_status=present').json['selected']['detail_data']['total'] == 0
    assert client.get(url + '&roster=external&attendance_status=unmarked').json['selected']['detail_data']['total'] == 1


def test_legacy_redirects_preserve_filters_and_reach_five_row_rosters(client, app, actors, ongoing, monkeypatch):
    monkeypatch.setattr('app.ui.vite_entry', lambda source: {'file': 'fixture.js'})
    sign_in(client, actors)
    client.post('/workspace/activities/1/external/new', data={
        'roster': '\n'.join(f'Filtered Person {i}' for i in range(7))})
    response = client.get('/attendance', query_string={'event_id': 1,
        'volunteer_search': 'Filtered', 'attendance_status': 'unmarked',
        'roster': 'external', 'page': 2, 'record': 999, 'campus_id': 2})
    assert response.status_code == 302
    params = parse_qs(urlsplit(response.location).query)
    assert params['roster_q'] == ['Filtered'] and params['attendance_status'] == ['unmarked']
    assert params['detail_page'] == ['2'] and params['roster'] == ['external']
    assert params['record'] == ['1'] and 'campus_id' not in params and 'page' not in params
    data = client.get('/api/v1/workspaces/activities?' + urlsplit(response.location).query).json['selected']['detail_data']
    assert data['total'] == 7 and data['page'] == 2 and len(data['registrations']) == 2
    assert all('Filtered' in row['name'] for row in data['registrations'])
    response = client.get('/workspace/activities/1/registrations', query_string={
        'q': 'Filtered', 'status': 'confirmed', 'attendance_status': 'unmarked', 'page': 2})
    params = parse_qs(urlsplit(response.location).query)
    assert params['detail'] == ['participants'] and params['registration_status'] == ['confirmed']
    assert params['roster_q'] == ['Filtered'] and params['detail_page'] == ['2']
    data = client.get('/api/v1/workspaces/activities?' + urlsplit(response.location).query).json['selected']['detail_data']
    assert data['total'] == 7 and data['page'] == 2 and len(data['registrations']) == 2
    response = client.get('/workspace/activities/1/registrations', query_string={
        'q': 'Filtered', 'status': 'cancelled', 'page': 500})
    data = client.get('/api/v1/workspaces/activities?' + urlsplit(response.location).query).json['selected']['detail_data']
    assert data['total'] == 0 and data['page'] == 1 and data['registration_filter'] == 'cancelled'
    response = client.get('/attendance', query_string={'event_id': 1, 'page': '-4',
        'attendance_status': 'bad', 'roster': 'bad'})
    params = parse_qs(urlsplit(response.location).query)
    assert params['detail_page'] == ['1'] and 'attendance_status' not in params and 'roster' not in params
    assert client.get('/attendance?event_id=999999').status_code == 403
    sign_in(client, actors, 'other')
    assert client.get('/workspace/activities/1/registrations?q=Filtered').status_code == 404
    assert client.get('/attendance?event_id=1&volunteer_search=Filtered').status_code == 403


def test_connected_entry_and_preserved_filter_context(client,actors,ongoing):
    sign_in(client,actors)
    response=client.get('/workspace/activities/1/external?q=Person&attendance_status=unmarked&page=2&return_to=/workspace/activities?state=ongoing')
    tree=parse_html(response.text).one('main',id='main-content')
    add=next(a for a in tree.all('a') if a.text=='Add External Participants')
    assert urlsplit(add.attrs['href']).path=='/workspace/activities/1/external/new'
    assert parse_qs(urlsplit(add.attrs['href']).query)['attendance_status']==['unmarked']
    assert not tree.all('textarea',name='roster')
    entry=parse_html(client.get(add.attrs['href']).text).one('main',id='main-content')
    form=entry.one('form',**{'data-roster-entry':None})
    assert 'data-no-draft' in form.attrs
    assert form.one('input',name='csrf_token')
    response=client.post(form.attrs['action'],data={'group_name':'Authored Group','roster':'Person One,one@example.org\nPerson Two'})
    assert response.status_code==302
    query=parse_qs(urlsplit(response.location).query)
    assert query['q']==['Person'] and query['attendance_status']==['unmarked'] and query['page']==['2']
    assert query['return_to']==['/workspace/activities?state=ongoing']
    group=ExternalGroup.query.one();assert group.name=='Authored Group'
    rows=Registration.query.filter(Registration.external_participant_id.isnot(None)).all()
    assert len(rows)==2 and all(r.attendance_record is None for r in rows)


def test_entry_errors_retain_ordinary_values_and_file_guidance(client,actors,ongoing):
    sign_in(client,actors)
    response=client.post('/workspace/activities/1/external/new',data={'group_name':'Preserve & Name','roster':'','mark_present':'yes'})
    assert response.status_code==200
    tree=parse_html(response.text)
    assert tree.one('input',name='group_name').attrs['value']=='Preserve & Name'
    assert tree.one('input',name='mark_present').attrs.get('checked') is not None or 'checked' in tree.one('input',name='mark_present').attrs
    assert 'roster' in [a.attrs.get('href','').removeprefix('#') for a in tree.all('a')]
    assert 'Files must be selected again' in tree.text
    assert ExternalGroup.query.count()==0
    response=client.post('/workspace/activities/1/external/new',data={'group_name':'Retained','roster_file':(io.BytesIO(b'\xff\xff'),'bad.csv')})
    assert response.status_code==400 and b'Retained' in response.data
    assert b'Use a UTF-8 CSV file' in response.data


@pytest.mark.parametrize('path',['/workspace/activities/1/external/new','/workspace/activities/1/external'])
def test_csv_precedence_mark_present_and_legacy_posts(client,actors,ongoing,path):
    sign_in(client,actors)
    response=client.post(path,data={'roster':'Ignored Typed Name','roster_file':(io.BytesIO(b'\xef\xbb\xbfCSV Person,csv@example.org\nSecond Person'),'people.csv'),'mark_present':'yes'})
    assert response.status_code==302
    rows=Registration.query.filter(Registration.external_participant_id.isnot(None)).all()
    assert {r.external_participant.name for r in rows}=={'CSV Person','Second Person'}
    assert all(r.attendance_record.status=='present' for r in rows)


@pytest.mark.parametrize('phase',['upcoming','ended','cancelled','missing'])
def test_readonly_states_have_text_and_no_save_controls(client,actors,ongoing,phase):
    sign_in(client,actors)
    event=db.session.get(Event,1);now=local_now()
    if phase=='upcoming':event.date=now+timedelta(hours=1);event.end_date=now+timedelta(hours=2)
    elif phase=='ended':event.date=now-timedelta(days=2);event.end_date=now-timedelta(days=1)
    elif phase=='cancelled':event.lifecycle_status='cancelled'
    else:event.end_date=None
    db.session.add(Attendance(registration_id=ongoing,event_id=1,user_id=actors['volunteer'],status='excused'));db.session.commit()
    for path in ['/attendance?event_id=1','/workspace/activities/1/external','/workspace/activities/1/external/new']:
        response=client.get(path);assert response.status_code==200
        tree=parse_html(response.text).one('main',id='main-content')
        assert not tree.all('select',name='status')
        if phase=='upcoming' and path.endswith('/new'):
            assert tree.one('button',type='submit').text=='Save Named Roster'
            assert not tree.all('input',name='mark_present')
        else:
            assert not [b for b in tree.all('button') if b.text.startswith('Save')]
        assert 'View Registrations' in tree.text if phase=='upcoming' else 'Open Combined Report' in tree.text
    if phase!='upcoming':assert 'Excused' in client.get('/attendance?event_id=1').text
    assert client.post('/workspace/activities/1/external/new',data={'roster':'Named Person'}).status_code==(302 if phase=='upcoming' else 409)
    assert ExternalGroup.query.count()==(1 if phase=='upcoming' else 0)


def test_recorded_choices_cannot_misleadingly_clear_but_blank_post_unchanged(client,actors,ongoing):
    sign_in(client,actors)
    db.session.add(Attendance(registration_id=ongoing,event_id=1,user_id=actors['volunteer'],status='present'));db.session.commit()
    tree=parse_html(client.get('/attendance?event_id=1').text)
    select=tree.one('select',name='status')
    assert '' not in [o.attrs['value'] for o in select.all('option')]
    response=client.post('/attendance?event_id=1',data={'event_id':'1','registration_id':str(ongoing),'status':''})
    assert response.status_code==302 and db.session.get(Registration,ongoing).attendance_record.status=='present'
    assert 'only to the people displayed' in tree.text


@pytest.mark.parametrize('role',['director','volunteer','other'])
def test_new_entry_role_and_campus_restrictions(client,actors,ongoing,role):
    sign_in(client,actors,role)
    expected=404 if role=='other' else 403
    assert client.get('/workspace/activities/1/external/new').status_code==expected
    assert client.post('/workspace/activities/1/external/new',data={'roster':'No Access'}).status_code==expected
    if role=='director':
        response=client.get('/workspace/activities/1/registrations')
        assert response.status_code==200 and 'Report Help' in response.text


def test_safe_return_csrf_and_foreign_ids(client,app,actors,ongoing):
    sign_in(client,actors)
    tree=parse_html(client.get('/workspace/activities/1/external/new?return_to=//outside.example').text).one('main',id='main-content')
    assert '//outside.example' not in tree.one('form',**{'data-roster-entry':None}).attrs['action']
    assert client.post('/attendance?event_id=1',data={'event_id':'1','registration_id':'999999','status':'present'}).status_code==403
    assert client.post('/workspace/activities/1/external',data={'action':'attendance','registration_id':str(ongoing),'status':'present'}).status_code==403
    app.config['WTF_CSRF_ENABLED']=True
    assert client.post('/workspace/activities/1/external/new',data={'roster':'Blocked CSRF'}).status_code==400


@pytest.mark.parametrize('when,allowed',[('start',True),('end',False)])
def test_exact_boundaries_and_final_recheck(client,actors,ongoing,monkeypatch,when,allowed):
    sign_in(client,actors)
    event=db.session.get(Event,1)
    clock=event.date if when=='start' else event.end_date
    from app.services.activity_workflow import attendance_open,external_registration_open
    monkeypatch.setattr('app.routes.workspace.attendance_open',lambda e:attendance_open(e,clock))
    monkeypatch.setattr('app.routes.workspace.external_registration_open',lambda e:external_registration_open(e,clock))
    response=client.post('/workspace/activities/1/external/new',data={'roster':'Boundary Person'})
    assert response.status_code==(302 if allowed else 409)
    assert ExternalGroup.query.count()==(1 if allowed else 0)


def test_roster_ends_before_commit_rolls_back_every_person(client,actors,ongoing,monkeypatch):
    sign_in(client,actors)
    calls=iter([True,False])
    monkeypatch.setattr('app.routes.workspace.attendance_open',lambda e:next(calls))
    response=client.post('/workspace/activities/1/external/new',data={'roster':'First Person\nSecond Person','mark_present':'yes'})
    assert response.status_code==409 and ExternalGroup.query.count()==0
    assert Registration.query.filter(Registration.external_participant_id.isnot(None)).count()==0
    assert b'First Person' in response.data and b'Unsubmitted Participants' in response.data


def test_internal_final_recheck_rolls_back_every_write(client,actors,ongoing,monkeypatch):
    sign_in(client,actors)
    calls=iter([True,False])
    monkeypatch.setattr('app.routes.coordinator.attendance_open',lambda e,*args:next(calls))
    response=client.post('/attendance?event_id=1',data={'event_id':'1','registration_id':str(ongoing),'status':'present'})
    assert response.status_code==409
    assert Attendance.query.count()==0 and db.session.get(Registration,ongoing).status=='confirmed'


@pytest.mark.parametrize('when,allowed', [
    ('early', False), ('open', True), ('start', True), ('end', True),
    ('last_second', True), ('midnight', False),
])
def test_internal_exact_boundaries(client,actors,ongoing,monkeypatch,when,allowed):
    sign_in(client,actors)
    event = db.session.get(Event, 1)
    midnight = event.end_date.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    clock = {
        'early': event.date - timedelta(minutes=30, seconds=1),
        'open': event.date - timedelta(minutes=30),
        'start': event.date,
        'end': event.end_date,
        'last_second': midnight - timedelta(seconds=1),
        'midnight': midnight,
    }[when]
    from app.services.activity_workflow import attendance_open
    monkeypatch.setattr('app.routes.coordinator.attendance_open',lambda e,*args:attendance_open(e,clock))
    response=client.post('/attendance?event_id=1',data={'event_id':'1','registration_id':str(ongoing),'status':'present'})
    assert response.status_code==302
    assert Attendance.query.count()==(1 if allowed else 0)


def test_external_attendance_until_midnight(client, actors, ongoing, monkeypatch):
    sign_in(client, actors)
    url = '/workspace/activities/1/external'
    client.post(url + '/new', data={'roster': 'External Participant'})
    row = Registration.query.filter(Registration.external_participant_id.isnot(None)).one()
    event = db.session.get(Event, 1)
    midnight = event.end_date.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    clock = midnight - timedelta(microseconds=1)
    monkeypatch.setattr('app.services.activity_workflow.local_now', lambda: clock)
    assert client.post(url + '/new', data={'roster': 'Late signup'}).status_code == 409
    data = {'action': 'attendance', 'registration_id': str(row.id), 'status': 'present'}
    assert client.post(url, data=data).status_code == 302
    clock = midnight
    assert client.post(url, data={**data, 'status': 'absent'}).status_code == 409
    assert Attendance.query.filter_by(registration_id=row.id).one().status == 'present'


def test_external_existing_record_final_recheck_and_invalid_batches(client,actors,ongoing,monkeypatch):
    sign_in(client,actors)
    client.post('/workspace/activities/1/external/new',data={'roster':'External Participant'})
    row=Registration.query.filter(Registration.external_participant_id.isnot(None)).one()
    url='/workspace/activities/1/external'
    assert client.post(url,data={'action':'attendance','registration_id':[str(row.id)]*2,'status':['present']*2}).status_code==400
    assert client.post(url,data={'action':'attendance','registration_id':str(row.id),'status':'invalid'}).status_code==400
    calls=iter([True,False]);monkeypatch.setattr('app.routes.workspace.attendance_open',lambda e:next(calls))
    response=client.post(url,data={'action':'attendance','registration_id':str(row.id),'status':'present'})
    assert response.status_code==409 and Attendance.query.count()==0


def test_literal_search_highlighting_and_empty_filters(client,app,actors,ongoing):
    from app.models.user import User
    sign_in(client,actors)
    user=db.session.get(User,actors['volunteer']);user.name='Authored 100%_ <Name>'
    plain=_create_user(app,email='plain@rosters.test',campus_id=1,name='Plain Name')
    db.session.add(Registration(event_id=1,user_id=plain,status='confirmed'));db.session.commit()
    for path,param in [('/attendance','volunteer_search'),('/workspace/activities/1/registrations','q')]:
        query={param:'%_'}
        if path=='/attendance':query['event_id']=1
        response=client.get(path,query_string=query)
        table=parse_html(response.text).one('table',**{'class':'roster-table'})
        assert 'Authored 100%_ <Name>' in table.text and 'Plain Name' not in table.text
        assert '<mark>%_</mark>' in response.text and '&lt;Name&gt;' in response.text
    client.post('/workspace/activities/1/external/new',data={'roster':'External 100%_\nOther External'})
    response=client.get('/workspace/activities/1/external',query_string={'q':'%_'})
    table=parse_html(response.text).one('table',**{'class':'roster-table'})
    assert 'External 100%_' in table.text and 'Other External' not in table.text
    response=client.get('/workspace/activities/1/external?attendance_status=present')
    assert 'No Matching External Volunteers' in response.text


@pytest.mark.parametrize('external', [False, True])
def test_legacy_roster_requires_current_mark_for_corrections(client, actors, ongoing, external):
    sign_in(client, actors)
    if external:
        url = '/workspace/activities/1/external'
        client.post(url + '/new', data={'roster': 'Guest Reader'})
        identity = Registration.query.filter(Registration.external_participant_id.isnot(None)).one().id
    else:
        url, identity = '/attendance?event_id=1', ongoing
    data = dict(action='attendance', event_id=1, registration_id=identity, status='present')
    assert client.post(url, data=data).status_code == 302
    db.session.expire_all()
    assert parse_html(client.get(url).text).one('input', name='original_status').attrs['value'] == 'present'
    data['status'] = 'absent'
    assert client.post(url, data=data).status_code == 409
    assert client.post(url, data=dict(data, original_status='')).status_code == 409
    assert db.session.get(Registration, identity).attendance_record.status == 'present'
    assert client.post(url, data=dict(data, original_status='present')).status_code == 302
    db.session.expire_all()
    assert db.session.get(Registration, identity).attendance_record.status == 'absent'


def test_cancelled_session_preserves_marks_without_withdrawal_or_credit(client, actors, ongoing):
    from app.models.notification import Notification
    sign_in(client, actors)
    event = db.session.get(Event, 1)
    db.session.add(Attendance(registration_id=ongoing, event_id=1, user_id=actors['volunteer'], status='present'))
    db.session.commit()
    from app.services.activity_workflow import schedule_version
    version = schedule_version(db.session.get(Event, 1))
    assert client.post(f'/workspace/activities/1/cancel?schedule_version={version}', data={'reason': 'Storm warning'}).status_code == 302
    notice = Notification.query.filter_by(user_id=actors['volunteer'], title='Activity cancelled').one()
    assert event.date.strftime('%d %b %Y, %I:%M %p') in notice.message
    sign_in(client, actors, 'volunteer')
    assert client.get('/api/v1/volunteer/dashboard').json['verified_count'] == 0
    record = client.get('/api/v1/volunteer/registrations?event_id=1').json['registrations'][0]
    assert record['status_label'] == 'Activity cancelled' and record['attendance'] == 'present'
    for query in ('view=withdrawn', 'status=cancelled'):
        assert event.title not in client.get('/workspace/registrations?' + query).text
    assert event.title in client.get('/workspace/registrations?view=cancelled').text
