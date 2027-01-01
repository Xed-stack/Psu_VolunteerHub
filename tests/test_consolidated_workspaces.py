"""Focused checks for the four Phase B workspace shells."""
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from flask import g, url_for

from app import create_app
from app.models import db
from app.models.event import Campus, Event
from app.models.user import User
from app.models.simple_hub import (CallMemorandum, DepartmentProposal, HubActivityLink,
                                   HubReport, HubReportItem, ProposalCall, ProposalMasterlist,
                                   ProposalMasterlistItem)

PATHS = {'home': '/workspaces/home', 'annual': '/workspaces/annual',
         'activities': '/workspaces/activities', 'reports': '/workspaces/reports'}


@pytest.fixture
def app(tmp_path):
    instance = create_app('testing')
    instance.config['PRIVATE_UPLOAD_FOLDER'] = str(tmp_path)
    instance.config['SERVER_NAME'] = 'localhost'
    with instance.app_context():
        db.create_all()
        campuses = Campus.query.order_by(Campus.id).limit(2).all()
        users = {}
        for key, role, campus_id in (('director', 'director', campuses[0].id),
                                     ('coordinator_a', 'coordinator', campuses[0].id),
                                     ('volunteer', 'volunteer', campuses[0].id)):
            user = User(name=key, email=f'{key}@test.com', role=role,
                        campus_id=campus_id, sex='male')
            user.set_password('a-strong-password')
            db.session.add(user)
            db.session.flush()
            users[key] = user.id
        folder = Path(instance.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'sample.pdf').write_bytes(b'%PDF-1.4 sample')
        memo = CallMemorandum(reference='MEM-WS-1', title='2026 call',
            target_campuses=[campuses[0].id], university_target=10, year=2026,
            document={'path': 'sample.pdf', 'name': 'call.pdf'}, status='released')
        db.session.add(memo)
        db.session.flush()
        call = ProposalCall(reference='CALL-WS-1', memorandum_id=memo.id, year=2026,
            campus_id=campuses[0].id, opens_at=datetime.utcnow() - timedelta(days=1),
            deadline_at=datetime.utcnow() + timedelta(days=3), public_token='ws-token',
            is_open=True, campus_commitment=8)
        db.session.add(call)
        db.session.flush()
        proposal = DepartmentProposal(reference='DP-WS-1', version=1, call_id=call.id,
            campus_id=campuses[0].id, department_name='Office A', proponent='Juan',
            contact='123', email='a@psu.edu', status='endorsed', receipt_token='ws-receipt',
            document={'path': 'sample.pdf', 'name': 'proposal.pdf'})
        db.session.add(proposal)
        db.session.flush()
        second = DepartmentProposal(reference='DP-WS-2', version=1, call_id=call.id,
            campus_id=campuses[0].id, department_name='Office B', proponent='Maria',
            contact='456', email='b@psu.edu', status='submitted', receipt_token='ws-receipt-b',
            document={'path': 'sample.pdf', 'name': 'second.pdf'})
        db.session.add(second)
        db.session.flush()
        confirmed_call = ProposalCall(reference='CALL-WS-2025', memorandum_id=memo.id, year=2025,
            campus_id=campuses[0].id, public_token='ws-token-2025', is_open=False)
        db.session.add(confirmed_call)
        db.session.flush()
        confirmed = DepartmentProposal(reference='DP-WS-CONFIRMED', version=1,
            call_id=confirmed_call.id, campus_id=campuses[0].id,
            department_name='Office Confirmed', proponent='Ana', contact='789',
            email='c@psu.edu', status='confirmed', receipt_token='ws-receipt-confirmed',
            document={'path': 'sample.pdf', 'name': 'confirmed.pdf'})
        db.session.add(confirmed)
        db.session.flush()
        masterlist = ProposalMasterlist(reference='ML-WS-1', version=1, call_id=call.id,
            campus_id=campuses[0].id, status='endorsed')
        db.session.add(masterlist)
        db.session.flush()
        db.session.add(ProposalMasterlistItem(masterlist_id=masterlist.id,
            proposal_id=proposal.id, proposal_version=1))
        event = Event(title='Completed outreach', description='Demo', date=datetime(2026, 11, 10, 9),
            end_date=datetime(2026, 11, 10, 11), slots=10, campus_id=campuses[0].id,
            lifecycle_status='approved')
        db.session.add(event)
        db.session.flush()
        link = HubActivityLink(reference='ACT-WS-1', event_id=event.id,
            proposal_id=proposal.id, proposal_version=1, campus_id=campuses[0].id)
        db.session.add(link)
        draft_event = Event(title='Draft from confirmed proposal', description='Draft details',
            date=datetime(2026, 12, 20, 9), end_date=datetime(2026, 12, 20, 11),
            slots=10, campus_id=campuses[0].id, lifecycle_status='draft')
        db.session.add(draft_event)
        db.session.flush()
        draft_link = HubActivityLink(reference='ACT-WS-DRAFT', event_id=draft_event.id,
            proposal_id=confirmed.id, proposal_version=1, campus_id=campuses[0].id)
        db.session.add(draft_link)
        report = HubReport(reference='QR-WS-1', version=1, campus_id=campuses[0].id,
            year=2026, quarter=4, scope='quarterly', title='Q4 report', status='endorsed',
            activity_ids=[event.id], frozen={'totals': {}, 'activities': []})
        db.session.add(report)
        db.session.flush()
        db.session.add(HubReportItem(report_id=report.id, activity_id=event.id,
            category='Environment', indicator_codes=['69-1']))
        db.session.commit()
        instance.extra = dict(users=users, campus_a=campuses[0].id, campus_b=campuses[1].id,
                              proposal_id=proposal.id, confirmed_proposal_id=confirmed.id,
                              masterlist_id=masterlist.id, link_id=link.id,
                              draft_activity_id=draft_event.id, report_id=report.id)
        yield instance


def login(client, app, key):
    g.pop('_login_user', None)
    user = db.session.get(User, app.extra['users'][key])
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
        session['auth_version'] = user.auth_version
    return client


@pytest.mark.parametrize('role', ['coordinator_a', 'director'])
def test_four_workspaces_render_for_staff(app, role):
    client = login(app.test_client(), app, role)
    for path in PATHS.values():
        response = client.get(path)
        assert response.status_code == 200, (role, path, response.status_code)
    sidebar = client.get(PATHS['home']).get_data(as_text=True)
    for endpoint in ('workspaces.home', 'workspaces.annual', 'workspaces.activities',
                     'workspaces.reports'):
        with app.test_request_context():
            assert url_for(endpoint) in sidebar


def test_volunteer_has_no_workspace_access_or_links(app):
    client = login(app.test_client(), app, 'volunteer')
    body = client.get('/volunteer_dash').get_data(as_text=True)
    assert '/workspaces/' not in body
    for path in PATHS.values():
        assert client.get(path).status_code == 403


def test_workspace_nav_active_states_and_legacy_deep_links(app):
    client = login(app.test_client(), app, 'coordinator_a')
    expectations = [(PATHS['home'], 'Home'), (PATHS['annual'], 'Annual Proposals'),
                    (PATHS['activities'], 'Activities'), (PATHS['reports'], 'Reports &amp; Analytics')]
    for path, label in expectations:
        body = client.get(path).get_data(as_text=True)
        assert body.count('navlink--active') == 1
        assert 'aria-current="page"' in body
        assert label in body
    for path in ('/hub/proposals', '/hub/masterlists', '/hub/activities', '/hub/reports',
                 '/hub/analytics'):
        assert client.get(path, follow_redirects=True).status_code == 200


def test_workspace_tabs_preserve_filters_and_selected_records(app):
    client = login(app.test_client(), app, 'coordinator_a')
    proposal_id = app.extra['proposal_id']
    route = client.get(f'/workspaces/annual?tab=submissions&record={proposal_id}&year=2026')
    assert f'data-initial-record="{proposal_id}"' in route.get_data(as_text=True)
    proposal = client.get(f'/api/v1/workspaces/proposals?tab=submissions&record={proposal_id}&year=2026')
    assert proposal.json['selected']['reference'] == 'DP-WS-1'
    body = client.get('/workspaces/reports?tab=reports&record=' + str(app.extra['report_id']))
    assert body.status_code == 200
    assert 'id="reports-root"' in body.get_data(as_text=True)
    analytics = client.get('/workspaces/reports?tab=analytics&year=2026&view=comparisons')
    assert analytics.status_code == 200
    text = analytics.get_data(as_text=True)
    assert 'id="analytics-root"' in text
    assert 'data-year="2026"' in text
    for invalid in ('oops', '1999', '9999'):
        response = client.get(f'/workspaces/reports?tab=analytics&year={invalid}&quarter=5')
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert f'year={invalid}' not in html and 'quarter=5' not in html
        assert f'data-year="{invalid}"' not in html and 'data-quarter="5"' not in html


def test_analytics_api_separates_period_results_from_annual_commitments(app):
    endpoint = '/api/v1/workspaces/analytics'
    assert app.test_client().get(endpoint).status_code == 401
    coordinator = login(app.test_client(), app, 'coordinator_a')
    scoped = coordinator.get(f'{endpoint}?year=2026&quarter=1&campus_id=999')
    assert scoped.status_code == 200
    payload = scoped.json
    assert payload['campus_id'] == app.extra['campus_a']
    assert payload['annual']['metrics'][0]['value'] == 10
    assert payload['annual']['metrics'][1]['value'] == 8
    assert payload['endorsed']['versions'] == []
    assert payload['endorsed']['activities'] is None
    assert 'period=quarterly' in payload['attention']['queue_url']
    assert 'segment=1' in payload['attention']['queue_url']
    assert scoped.headers['Cache-Control'] == 'no-store'
    q4 = coordinator.get(f'{endpoint}?year=2026&quarter=4').json
    campus_rows = next(group['rows'] for group in q4['dimensions'] if group['label'] == 'Campus')
    assert len(campus_rows) == 1 and 'segment=4' in campus_rows[0]['url']
    assert f'campus_id={app.extra["campus_a"]}' in campus_rows[0]['url']

    director = login(app.test_client(), app, 'director')
    no_history = director.get(f'{endpoint}?year=2025&quarter=0')
    assert no_history.status_code == 200
    assert no_history.json['annual']['metrics'][0]['value'] is None
    assert no_history.json['endorsed']['versions'] == []
    assert director.get(f'{endpoint}?campus_id=999').status_code == 400


def test_calendar_scopes_events_and_preserves_selected_day_links(app):
    endpoint = '/api/v1/workspaces/calendar'
    assert app.test_client().get(endpoint).status_code == 401
    coordinator = login(app.test_client(), app, 'coordinator_a')
    response = coordinator.get(f'{endpoint}?year=2026&month=11&day=10&campus_id=999')
    assert response.status_code == 200
    payload = response.json
    assert payload['scope']['campus_id'] == app.extra['campus_a']
    assert payload['selected_day'] == 10
    row = next(row for row in payload['selected_events'] if row['title'] == 'Completed outreach')
    assert '/workspaces/calendar' in row['detail_url'] and 'day%3D10' in row['detail_url']
    assert response.headers['Cache-Control'] == 'no-store'
    shell = coordinator.get('/workspaces/calendar?legacy=1&year=2026&month=11&day=10')
    assert shell.status_code == 200 and 'id="calendar-root"' in shell.get_data(as_text=True)

    director = login(app.test_client(), app, 'director')
    other = director.get(f'{endpoint}?year=2026&month=11&day=10&campus_id={app.extra["campus_b"]}')
    assert other.status_code == 200
    assert 'Completed outreach' not in {row['title'] for row in other.json['selected_events']}


def test_workspace_shows_unconfigured_states_and_real_sources(app):
    client = login(app.test_client(), app, 'director')
    home = client.get('/api/v1/workspaces/overview?year=2026&quarter=4').json
    assert home['reporting']
    assert any('not configured' in row['value'].lower() for row in home['unconfigured'])
    reports = client.get(f'/workspaces/reports?tab=reports&record={app.extra["report_id"]}')
    assert reports.status_code == 200
    assert 'id="reports-root"' in reports.get_data(as_text=True)
    payload = client.get(f'/api/v1/workspaces/reports?year=2026&record={app.extra["report_id"]}')
    assert not payload.json['deadline']['configured']


def test_staff_support_apis_respect_roles_and_campus(app):
    from app.models.workspace import PartnerAgency

    agency = PartnerAgency(name='Other Campus Partner', contact_name='Campus Liaison',
                           campus_id=app.extra['campus_b'])
    db.session.add(agency)
    db.session.commit()
    base = '/api/v1/workspaces/staff'
    coordinator = login(app.test_client(), app, 'coordinator_a')
    assert coordinator.get(f'{base}/partners').json['agencies'] == []
    assert coordinator.get(f'{base}/partners?record={agency.id}').status_code == 404
    assert coordinator.get(f'{base}/aop?year=2026').json['campus_id'] == app.extra['campus_a']
    assert coordinator.get(f'{base}/help').status_code == 200
    assert coordinator.get(f'{base}/management').status_code == 403
    assert coordinator.get('/workspaces/reports?tab=consolidation').status_code == 403
    assert coordinator.get('/api/v1/workspaces/reports?consolidation_id=1').status_code == 403

    director = login(app.test_client(), app, 'director')
    assert director.get(f'{base}/partners').status_code == 403
    assert director.get(f'{base}/aop?year=2026&campus={app.extra["campus_b"]}').json['campus_id'] == app.extra['campus_b']
    assert director.get(f'{base}/management').status_code == 200
    assert director.get(f'{base}/help').status_code == 200

    volunteer = login(app.test_client(), app, 'volunteer')
    for screen in ('partners', 'aop', 'management', 'help'):
        assert volunteer.get(f'{base}/{screen}').status_code == 403


def test_report_draft_action_returns_to_react_with_serializable_history(app):
    from tests.hub_test_helpers import complete_event
    coordinator = login(app.test_client(), app, 'coordinator_a')
    link = db.session.get(HubActivityLink, app.extra['link_id'])
    blocked = coordinator.post('/hub/reports/project/new', headers={'Accept': 'application/json'},
        data={'title': 'Campus project report', 'year': '2026', 'activity_id': str(link.event_id)})
    assert blocked.status_code == 400
    complete_event(app, link.event, coordinator='coordinator_a')
    result = coordinator.post('/hub/reports/project/new', headers={'Accept': 'application/json'},
        data={'title': 'Campus project report', 'year': '2026', 'activity_id': str(link.event_id)})
    assert result.status_code == 200
    from urllib.parse import urlsplit
    location = urlsplit(result.json['redirect_url'])
    assert location.path == '/workspaces/reports'
    payload = coordinator.get('/api/v1/workspaces/reports?' + location.query)
    assert payload.status_code == 200
    assert payload.json['selected']['title'] == 'Campus project report'
    assert payload.json['selected']['timeline'][0]['action'] == 'Created project report covering linked activities'


def test_admin_read_paths_keep_director_only_actions_hidden(app, monkeypatch):
    from sqlalchemy.orm.attributes import set_committed_value

    client = login(app.test_client(), app, 'director')
    user = db.session.get(User, app.extra['users']['director'])
    monkeypatch.setattr(app.login_manager, '_user_callback', lambda identity: user)
    set_committed_value(user, 'role', 'admin')
    for path in ('/workspaces/home', '/workspaces/annual', '/workspaces/activities',
                 '/workspaces/calendar', '/workspaces/reports', '/annual-goals/workspace',
                 '/workspace/management', '/help'):
        assert client.get(path).status_code == 200, path
    assert client.get('/workspace/partners').status_code == 403
    report = client.get(f'/api/v1/workspaces/reports?year=2026&record={app.extra["report_id"]}').json
    assert report['consolidate_url'] is None
    assert report['selected']['actions']['ovprei'] is None
    assert client.post('/hub/reports/consolidate', data={}).status_code == 403


def test_overview_api_enforces_campus_scope_and_director_proposal_privacy(app):
    client = app.test_client()
    assert client.get('/api/v1/workspaces/overview').status_code == 401

    coordinator = login(client, app, 'coordinator_a')
    own = coordinator.get('/api/v1/workspaces/overview?year=2026&quarter=4&campus_id=999')
    assert own.status_code == 200
    assert own.json['scope']['campus_id'] == app.extra['campus_a']
    assert own.json['period'] == {'annual_label': '2026', 'label': 'Q4 2026',
                                  'quarter': 4, 'year': 2026}
    assert 'quarter=4' in own.json['metrics'][1]['source_url']
    assert 'year=2026' in own.json['metrics'][3]['source_url']
    assert 'quarter=' not in own.json['metrics'][3]['source_url']

    with app.app_context():
        db.session.add(HubReport(reference='QR-PRIVATE-1', version=1,
            campus_id=app.extra['campus_b'], year=2026, quarter=4,
            scope='quarterly', title='Private campus draft title', status='draft',
            activity_ids=[], frozen={}))
        db.session.commit()

    director = login(app.test_client(), app, 'director')
    response = director.get('/api/v1/workspaces/overview?year=2026&quarter=4')
    assert response.status_code == 200
    visible = response.get_data(as_text=True)
    assert response.json['queue_total'] == response.json['metrics'][2]['value']
    assert response.json['metrics'][2]['source_url'] == '#needs-attention-source'
    assert len(response.json['ready_sources']) == response.json['metrics'][0]['value']
    assert all({'title', 'campus', 'evidence', 'code', 'url'} <= item.keys()
               for item in response.json['queue'])
    assert 'Office A' not in visible
    assert 'Office B' not in visible
    assert 'Private campus draft title' not in visible
    assert response.json['reporting']
    assert all(item['status'] in ('Endorsed', 'Submitted to OVPREI',
                                  'No endorsed report in scope')
               for item in response.json['reporting'])
    campus_b = director.get(f'/api/v1/workspaces/overview?year=2026&quarter=4&campus_id={app.extra["campus_b"]}')
    assert campus_b.status_code == 200
    with app.app_context():
        campus_b_name = db.session.get(Campus, app.extra['campus_b']).name
    assert all(item['campus'] == campus_b_name for item in campus_b.json['queue'])
    invalid_campus = director.get('/api/v1/workspaces/overview?campus_id=999')
    assert invalid_campus.status_code == 400
    assert invalid_campus.is_json


def test_overview_api_rejects_invalid_period_and_volunteer(app):
    director = login(app.test_client(), app, 'director')
    assert director.get('/api/v1/workspaces/overview?quarter=5').status_code == 400
    volunteer = login(app.test_client(), app, 'volunteer')
    response = volunteer.get('/api/v1/workspaces/overview')
    assert response.status_code == 403
    assert response.is_json


def test_proposal_api_scopes_campus_and_hides_director_drafts(app):
    coordinator = login(app.test_client(), app, 'coordinator_a')
    own = coordinator.get('/api/v1/workspaces/proposals?tab=submissions&year=2026&campus_id=999')
    assert own.status_code == 200
    assert own.json['scope']['campus_id'] == app.extra['campus_a']
    assert {row['department'] for row in own.json['rows']} == {'Office A', 'Office B'}

    with app.app_context():
        call_id = DepartmentProposal.query.filter_by(reference='DP-WS-1').first().call_id
        draft = ProposalMasterlist(reference='ML-PRIVATE-1', version=1,
            call_id=call_id, campus_id=app.extra['campus_a'], status='draft')
        db.session.add(draft)
        db.session.commit()
        draft_id = draft.id

    director = login(app.test_client(), app, 'director')
    visible = director.get('/api/v1/workspaces/proposals?tab=submissions&year=2026')
    assert visible.status_code == 200
    assert {row['department'] for row in visible.json['rows']} == {'Office A'}
    masterlists = director.get('/api/v1/workspaces/proposals?tab=masterlist&year=2026')
    assert masterlists.status_code == 200
    assert all(row['status'] in ('Endorsed', 'Confirmed') for row in masterlists.json['rows'])
    assert director.get(f'/api/v1/workspaces/proposals?tab=masterlist&year=2026&record={draft_id}').status_code == 404
    assert director.get(f'/hub/masterlists/{draft_id}').status_code == 404

    campus_b = director.get(f'/api/v1/workspaces/proposals?tab=submissions&year=2026&campus_id={app.extra["campus_b"]}')
    assert campus_b.status_code == 200
    assert campus_b.json['rows'] == []


def test_released_call_offers_next_cycle_only_if_it_does_not_exist(app):
    path = '/api/v1/workspaces/proposals?tab=call&year=2026'
    director = login(app.test_client(), app, 'director')
    shortcut = director.get(path).json['next_annual_call']
    assert shortcut['year'] == 2027
    assert director.get(shortcut['url']).status_code == 200
    next_cycle = director.get('/api/v1/workspaces/proposals?tab=call&year=2027').json
    assert not next_cycle['rows'] and next_cycle['actions']['new_call']

    coordinator = login(app.test_client(), app, 'coordinator_a')
    assert coordinator.get(path).json['next_annual_call'] is None
    with app.app_context():
        db.session.add(CallMemorandum(reference='MEM-NEXT-1', title='2027 annual call',
                                     year=2027, status='draft', document={}))
        db.session.commit()
    assert director.get(path).json['next_annual_call'] is None


def test_confirmed_proposal_exposes_prepare_activity_to_coordinator_only(app):
    path = ('/api/v1/workspaces/proposals?tab=submissions&year=2025&record='
            f'{app.extra["confirmed_proposal_id"]}')
    coordinator = login(app.test_client(), app, 'coordinator_a')
    result = coordinator.get(path)
    assert result.status_code == 200
    selected = result.json['selected']
    assert selected['status'] == 'confirmed'
    assert selected['prepare_activity'].endswith('/hub/activities/new')
    assert '/workspaces/activities' in selected['activity_url']

    # The stored route is exercised by the activity-posting tests; this check
    # only proves the confirmed proposal exposes it to the authorized role.
    director = login(app.test_client(), app, 'director')
    assert director.get(path).status_code == 404
    source = db.session.get(DepartmentProposal, app.extra['confirmed_proposal_id'])
    masterlist = ProposalMasterlist(reference='ML-2025-CONFIRMED', version=1, call_id=source.call_id,
                                    campus_id=source.campus_id, status='confirmed')
    db.session.add(masterlist)
    db.session.flush()
    db.session.add(ProposalMasterlistItem(masterlist_id=masterlist.id, proposal_id=source.id,
                                         proposal_version=source.version))
    db.session.commit()
    reviewer = director.get(path)
    assert reviewer.status_code == 200
    assert reviewer.json['selected']['prepare_activity'] is None


def test_recurring_templates_are_campus_scoped_and_exclude_private_records(app):
    from app.models.workspace import ActivityProposal, PartnerAgency
    from app.models.event import SdgGoal
    proposal = db.session.get(DepartmentProposal, app.extra['confirmed_proposal_id'])
    campus = proposal.campus_id
    other = Campus.query.filter(Campus.id != campus).first().id
    partner = PartnerAgency(name='Local library', contact_name='Private', campus_id=campus)
    goal = SdgGoal.query.filter_by(number=4).first() or SdgGoal(number=4, name='Education')
    db.session.add_all([partner, goal])
    db.session.flush()
    for name, cid, status, year in [('Prior', campus, 'approved', 2022), ('Other', other, 'approved', 2022),
                                    ('Cancelled', campus, 'cancelled', 2022), ('Draft', campus, 'draft', 2022),
                                    ('Future', campus, 'approved', 2099)]:
        event = Event(title=name, campus_id=cid, lifecycle_status=status, date=datetime(year, 2, 1),
                      location='Library', description='Private', category='Retired category', participant_type='Volunteer', slots=10,
                      proposal_document={'path': 'private.pdf'}, sdgs=[goal])
        db.session.add(event)
        if name == 'Prior':
            db.session.add(ActivityProposal(event=event, agency_id=partner.id, content={'approval': 'Private'}))
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    path = f'/api/v1/workspaces/activities?year=2025&compose={proposal.id}'
    form = client.get(path).json['start']['form']
    assert form['pristine'] is True
    rows = form['templates']
    assert not {row['title'] for row in rows} & {'Other', 'Cancelled', 'Draft', 'Future'}
    prior = next(row for row in rows if row['title'] == 'Prior')
    assert prior == dict(title='Prior', date='2022-02-01', location='Library', slots=10,
                         participant_type='Volunteer', agency_id=partner.id, sdg_ids=[goal.id],
                         category=None)
    assert client.get(path + '&revision=99').status_code == 409
    login(client, app, 'volunteer')
    assert client.get(path).status_code == 403


def test_activity_composer_uses_private_confirmed_revision(app):
    proposal = db.session.get(DepartmentProposal, app.extra['confirmed_proposal_id'])
    client = login(app.test_client(), app, 'coordinator_a')
    path = f'/api/v1/workspaces/activities?year=2025&compose={proposal.id}'
    form = client.get(path).json['start']['form']
    document = form['document']
    assert document['name'] == 'confirmed.pdf' and 'path' not in document
    preview = client.get(document['file_url'])
    assert preview.data == b'%PDF-1.4 sample' and preview.mimetype == 'application/pdf'
    assert 'attachment' in client.get(document['download_url']).headers['Content-Disposition']
    login(client, app, 'volunteer')
    assert client.get(document['file_url']).status_code == 403
    login(client, app, 'coordinator_a')
    proposal.version += 1
    proposal.document = dict(name='approved.docx', path='sample.pdf')
    db.session.commit()
    assert client.get(document['file_url']).status_code == 409
    source = client.get(path).json['start']['form']['document']
    assert source['file_url'] is None and source['download_url']
    proposal.document = dict(name='lost.pdf', path='missing.pdf')
    db.session.commit()
    assert client.get(path).json['start']['form']['document'] is None


def test_legacy_proposal_without_cycle_year_remains_selectable(app):
    with app.app_context():
        proposal = db.session.get(DepartmentProposal, app.extra['proposal_id'])
        proposal.call.year = None
        proposal.call.memorandum.year = None
        proposal.call.memorandum.released_at = datetime(2026, 10, 1)
        db.session.commit()

    client = login(app.test_client(), app, 'director')
    response = client.get(f'/api/v1/workspaces/proposals?tab=submissions&year=2026&record={app.extra["proposal_id"]}')
    assert response.status_code == 200
    selected = response.json['selected']
    assert (selected['reference'], selected['version']) == ('DP-WS-1', 1)
    assert selected['workflow']['stage'] == 'Director Review'
    assert 'view=react' in response.json['rows'][0]['workspace_url']
    assert client.get(selected['document']['download_url']).status_code == 200


def test_react_proposal_review_uses_existing_permissions_and_csrf(app):
    proposal = DepartmentProposal.query.filter_by(reference='DP-WS-2').one()
    proposal_id = proposal.id
    client = login(app.test_client(), app, 'coordinator_a')
    path = f'/api/v1/workspaces/proposals?tab=submissions&year=2026&record={proposal_id}'
    actions = client.get(path).json['selected']['review']
    assert set(actions) == {'findings', 'accept', 'return', 'reject'}
    app.config['WTF_CSRF_ENABLED'] = True
    accepts_json = {'Accept': 'application/json'}
    assert client.post(actions['accept'], headers=accepts_json).status_code == 400
    token = client.get('/auth/session').json['csrf_token']
    result = client.post(actions['return'], headers=accepts_json, data={
        'csrf_token': token, 'note': 'Update the submission', 'needs_new_pdf': 'yes'})
    assert result.status_code == 400
    assert 'correction deadline' in result.json['error'].lower()
    assert client.get(path).json['selected']['status'] == 'submitted'

    findings = client.post(actions['findings'], headers=accepts_json, data={
        'csrf_token': token, 'finding_campus_owned': 'yes',
        'finding_complete': 'yes', 'finding_aligned': 'no', 'finding_notes': 'Review note'})
    assert findings.status_code == 200 and findings.json['status'] == 'submitted'
    assert client.get(path).json['selected']['findings']['notes'] == 'Review note'
    accepted = client.post(actions['accept'], headers=accepts_json, data={'csrf_token': token})
    assert accepted.status_code == 400 and proposal.status == 'submitted'
    accepted = client.post(actions['accept'], headers=accepts_json, data={
        'csrf_token': token, 'finding_campus_owned': 'yes',
        'finding_complete': 'yes', 'finding_aligned': 'yes'})
    assert accepted.status_code == 200 and accepted.json['status'] == 'accepted'
    assert set(client.get(path).json['selected']['review']) == {'findings'}
    stale = client.post(actions['reject'], headers=accepts_json,
                        data={'csrf_token': token, 'reason': 'Another decision is already recorded.'})
    assert stale.status_code == 409
    with app.app_context():
        first = db.session.get(DepartmentProposal, proposal_id)
        db.session.add(DepartmentProposal(reference='DP-WS-3', version=2, call_id=first.call_id,
            campus_id=first.campus_id, department_name=first.department_name,
            proponent=first.proponent, contact=first.contact, email=first.email,
            receipt_token=first.receipt_token, replaces_id=first.id, status='submitted',
            document=first.document))
        db.session.commit()
    historical = client.get(path).json['selected']
    assert historical['review'] == {} and 'view=react' in historical['newer_revision_url']
    stale = client.post(actions['findings'], headers=accepts_json, data={'csrf_token': token})
    assert stale.status_code == 409 and 'newer' in stale.json['error']

    director = login(app.test_client(), app, 'director')
    endorsed = director.get(f'/api/v1/workspaces/proposals?tab=submissions&year=2026&record={app.extra["proposal_id"]}')
    assert endorsed.json['selected']['review'] == {}


def test_draft_activity_exposes_preview_before_publish(app, monkeypatch):
    from app.routes import api_v1_activities

    start = db.session.get(Event, app.extra['draft_activity_id']).date
    monkeypatch.setattr(api_v1_activities, 'local_now', lambda: start - timedelta(minutes=1))
    coordinator = login(app.test_client(), app, 'coordinator_a')
    response = coordinator.get('/api/v1/workspaces/activities?year=2026&record='
                               f'{app.extra["draft_activity_id"]}')
    assert response.status_code == 200
    workflow = response.json['selected']['workflow']
    assert response.json['selected']['status'].lower() == 'draft'
    assert workflow['preview_url'] and 'preview=1' in workflow['preview_url']
    assert workflow['publish_url']

    monkeypatch.setattr(api_v1_activities, 'local_now', lambda: start)
    at_start = coordinator.get(f'/api/v1/workspaces/activities?year=2026&record={app.extra["draft_activity_id"]}')
    assert at_start.json['selected']['workflow']['publish_url'] is None

    director = login(app.test_client(), app, 'director')
    hidden = director.get('/api/v1/workspaces/activities?year=2026&record='
                          f'{app.extra["draft_activity_id"]}')
    assert hidden.status_code == 404


def test_activities_and_reports_api_reuse_role_scope_and_keep_private_data_out(app):
    coordinator = login(app.test_client(), app, 'coordinator_a')
    activities = coordinator.get('/api/v1/workspaces/activities?year=2026&campus=999')
    assert activities.status_code == 200
    assert activities.json['campus_id'] == app.extra['campus_a']
    assert 'Completed outreach' in {row['title'] for row in activities.json['items']}
    with app.app_context():
        assert all(db.session.get(Event, row['id']).campus_id == app.extra['campus_a']
                   for row in activities.json['items'])
    assert 'participant' not in activities.get_data(as_text=True).lower()
    assert 'sample.pdf' not in activities.get_data(as_text=True)
    activity_id = next(row['id'] for row in activities.json['items']
                       if row['title'] == 'Completed outreach')
    activity = coordinator.get(f'/api/v1/workspaces/activities?year=2026&record={activity_id}')
    assert activity.json['selected']['workflow']['reference'] == 'ACT-WS-1'
    assert activity.json['calendar_url']

    reports = coordinator.get('/api/v1/workspaces/reports?year=2026&quarter=4&campus_id=999')
    assert reports.status_code == 200
    assert reports.json['campus_id'] == app.extra['campus_a']
    assert {row['reference'] for row in reports.json['reports']} == {'QR-WS-1'}
    assert reports.json['deadline']['configured'] is False

    with app.app_context():
        db.session.add(Event(title='Private activity draft', description='Private',
            date=datetime(2026, 11, 12, 9), end_date=datetime(2026, 11, 12, 10),
            slots=5, campus_id=app.extra['campus_b'], lifecycle_status='draft'))
        private_report = HubReport(reference='QR-PRIVATE-2', version=1,
            campus_id=app.extra['campus_b'], year=2026, quarter=4,
            scope='quarterly', title='Private report draft', status='draft', activity_ids=[])
        db.session.add(private_report)
        db.session.commit()
        private_id = private_report.id

    director = login(app.test_client(), app, 'director')
    director_events = director.get('/api/v1/workspaces/activities?year=2026')
    assert director_events.status_code == 200
    assert 'Private activity draft' not in director_events.get_data(as_text=True)
    director_reports = director.get('/api/v1/workspaces/reports?year=2026&quarter=4')
    assert director_reports.status_code == 200
    payload = director_reports.get_data(as_text=True)
    assert 'Private report draft' not in payload
    assert 'QR-WS-1' in payload
    assert director_reports.headers['Cache-Control'] == 'no-store'
    scoped_reports = director.get(
        f'/api/v1/workspaces/reports?year=2026&quarter=4&campus_id={app.extra["campus_b"]}')
    assert scoped_reports.status_code == 200
    assert scoped_reports.json['reports'] == []
    assert director.get(f'/api/v1/workspaces/reports?year=2026&record={private_id}').status_code == 404
    exact_report = director.get(f'/api/v1/workspaces/reports?year=2026&record={app.extra["report_id"]}')
    selected = exact_report.json['selected']
    assert selected['reference'] == 'QR-WS-1'
    assert f'/{selected["id"]}/export/pdf' in selected['export_urls']['pdf']
    assert f'/{selected["id"]}/export/xlsx' in selected['export_urls']['xlsx']


def test_migrated_activity_and_report_routes_only_serve_react(app, tmp_path):
    manifest_dir = tmp_path / 'react-static' / 'build' / '.vite'
    manifest_dir.mkdir(parents=True)
    (manifest_dir / 'manifest.json').write_text(
        '{"ui/activities/main.tsx":{"file":"assets/activities.js"},'
        '"ui/reports/main.tsx":{"file":"assets/reports.js"}}', encoding='utf-8')
    app.static_folder = str(manifest_dir.parents[1])
    client = login(app.test_client(), app, 'coordinator_a')
    assert 'id="activities-root"' in client.get(PATHS['activities']).get_data(as_text=True)
    activity = client.get('/workspaces/activities?tab=details&record=1', follow_redirects=True)
    assert 'id="activities-root"' in activity.get_data(as_text=True)
    legacy_activity = client.get('/workspaces/activities?tab=details&record=1&legacy=1', follow_redirects=True)
    assert 'id="activities-root"' in legacy_activity.get_data(as_text=True)
    report = client.get(f'/workspaces/reports?tab=reports&record={app.extra["report_id"]}')
    assert report.status_code == 200
    assert 'id="reports-root"' in report.get_data(as_text=True)
    legacy_report = client.get(
        f'/workspaces/reports?tab=reports&record={app.extra["report_id"]}&legacy=1')
    assert legacy_report.status_code == 200
    assert 'id="reports-root"' in legacy_report.get_data(as_text=True)


def test_home_uses_stitch_template_and_other_shells_use_built_assets(app, tmp_path):
    static_root = tmp_path / 'static'
    manifest_dir = static_root / 'build' / '.vite'
    manifest_dir.mkdir(parents=True)
    (manifest_dir / 'manifest.json').write_text(
        '{"ui/overview/main.tsx":{"file":"assets/main.js",'
        '"css":["assets/main.css"]},'
        '"ui/proposals/main.tsx":{"file":"assets/proposals.js",'
        '"css":["assets/proposals.css"]}}', encoding='utf-8')
    app.static_folder = str(static_root)
    client = login(app.test_client(), app, 'coordinator_a')

    home = client.get('/workspaces/home')
    assert home.status_code == 200
    html = home.get_data(as_text=True)
    assert 'Coordinator overview' in html
    assert 'id="coordinator-attention">Needs Attention' in html
    assert 'id="overview-root"' not in html
    assert '/static/build/assets/main.js' not in html

    proposals = client.get('/workspaces/annual?tab=submissions&record=1&year=2026&view=react')
    proposals_html = proposals.get_data(as_text=True)
    assert proposals.status_code == 200
    assert 'id="proposals-root"' in proposals_html
    assert '/static/build/assets/proposals.js' in proposals_html
    assert '/static/build/assets/proposals.css' in proposals_html
    assert 'data-initial-tab="submissions"' in proposals_html

    legacy = client.get('/workspaces/home?legacy=1')
    assert legacy.status_code == 200
    assert 'Coordinator overview' in legacy.get_data(as_text=True)
    (manifest_dir / 'manifest.json').unlink()
    assert client.get('/workspaces/home').status_code == 200
    assert client.get('/workspaces/annual').status_code == 503
