"""Focused checks for Step 3: evidence, reports, frozen exports and OVPREI."""
from datetime import date, datetime
from pathlib import Path

import pytest
from flask import g

from app import create_app
from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.user import User
from app.models.simple_hub import (EvidenceTemplate, HubActivityLink, HubReport,
                                   HubReportItem, ReportExport, DepartmentProposal,
                                   ProposalCall, CallMemorandum, ActivityEvidenceDecision)
from app.services import hub_reports as reports
from app.services import hub_tracking as tracking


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
                                     ('coordinator_b', 'coordinator', campuses[1].id),
                                     ('volunteer', 'volunteer', campuses[0].id)):
            user = User(name=key, email=f'{key}@test.com', role=role,
                        campus_id=campus_id, sex='male')
            user.set_password('a-strong-password')
            db.session.add(user)
            db.session.flush()
            users[key] = user.id
        folder = Path(instance.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'evidence.pdf').write_bytes(b'%PDF-1.4 sample')
        db.session.commit()
        instance.extra = dict(users=users, campus_a=campuses[0].id, campus_b=campuses[1].id)
        yield instance


def login(client, app, key=None):
    g.pop('_login_user', None)
    if key is None:
        return client
    user = db.session.get(User, app.extra['users'][key])
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
        session['auth_version'] = user.auth_version
    return client


def make_event(app, title='Quarter activity', campus_id=None):
    event = Event(title=title, description='Completed activity.',
                  date=datetime(2026, 11, 10, 9, 0), end_date=datetime(2026, 11, 11, 17, 0),
                  slots=10, category='Environment',
                  campus_id=campus_id or app.extra['campus_a'], lifecycle_status='approved')
    db.session.add(event)
    db.session.flush()
    db.session.add(Milestone(event_id=event.id, filename='evidence.pdf',
                             upload_path='proposals/evidence.pdf', category='terminal_report',
                             uploaded_by_id=app.extra['users']['coordinator_a']))
    db.session.add(ActivityEvidenceDecision(activity_id=event.id, kind='terminal_report',
        status='required', reason='Completed activity report',
        document={'name': 'evidence.pdf', 'path': 'proposals/evidence.pdf', 'verified_at': '2026-11-12T08:00:00'}))
    registration = Registration(event_id=event.id,
                                user_id=app.extra['users']['volunteer'], status='completed')
    db.session.add(registration)
    db.session.flush()
    db.session.add(Attendance(registration_id=registration.id, event_id=event.id,
                              user_id=app.extra['users']['volunteer'], status='present'))
    db.session.commit()
    return event


def make_report(app, status='draft', events=None, version=1, source=None):
    events = events or [make_event(app)]
    report = HubReport(reference=f'QR-TEST-{version}', version=version, campus_id=app.extra['campus_a'],
        year=2026, quarter=4, scope='quarterly', title='Quarterly report', status=status,
        activity_ids=[event.id for event in events], replaces_id=source.id if source else None,
        form_statuses={kind: {'status': 'not_applicable', 'reason': 'Filed with the activity'}
                       for kind in reports.FORM_KINDS},
        expected={'beneficiaries': '120', 'beneficiary_groups': 'Residents',
                  'volunteers': '20', 'services': 'Health outreach', 'outcomes': 'Improved access'},
        actual={'beneficiaries': '135', 'beneficiary_groups': 'Residents',
                'reported_volunteers': '18', 'services': 'Health outreach',
                'outcomes': '135 people served'})
    db.session.add(report)
    db.session.flush()
    for event in events:
        db.session.add(HubReportItem(report_id=report.id, activity_id=event.id,
            category=event.category, conducted=True, participated=False,
            evidence_versions={'terminal_report': {'name': 'evidence.pdf', 'version': 1}}))
    tracking.record_action(report.reference, version, 'report_draft', 'Test setup',
                           actor_id=app.extra['users']['coordinator_a'])
    db.session.commit()
    return report


def test_approved_posting_defaults(app):
    from types import SimpleNamespace
    from zipfile import ZipFile
    from app.services.hub_activity import posting_defaults
    from app.models.event import SdgGoal
    from app.routes.proposal import stored_record
    goal = SdgGoal.query.filter_by(number=4).first()
    if not goal:
        goal = SdgGoal(number=4, name='Education')
        db.session.add(goal)
        db.session.flush()
    path = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals' / 'approved.docx'
    lines = ['Title: Old title', 'Location: Campus', 'Public Activity Description: Plant trees',
             'Volunteer Slots: 15', 'Estimated Number of Volunteers: 12', 'Target Participants: 26',
             'Start Date: 2026-12-12 11:00', 'End Date: 2026-12-12 14:30', 'SDGs: 4']
    with ZipFile(path, 'w') as archive:
        archive.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            + ''.join(f'<w:p><w:r><w:t>{text}</w:t></w:r></w:p>' for text in lines) + '</w:document>')
    proposal = SimpleNamespace(document={'path': path.name, 'name': path.name}, title='Approved title')
    defaults = posting_defaults(proposal)
    assert defaults['title'] == ['Approved title']
    assert defaults['location'] == ['Campus'] and defaults['description'] == ['Plant trees']
    assert defaults['slots'] == ['15'] and defaults['target_participants'] == ['26']
    assert defaults['sdg_ids'] == [str(goal.id)]
    assert defaults['date'] == ['2026-12-12T11:00'] and defaults['end_date'] == ['2026-12-12T14:30']
    assert stored_record(defaults)['volunteer_count'] == '12'


def test_reported_volunteer_suggestion_requires_closed_complete_volunteer_rosters(app):
    first = make_event(app)
    second = make_event(app, title='Second activity')
    report = make_report(app, events=[first, second])
    after_close = datetime(2026, 11, 12, 1)
    assert reports.reported_volunteer_suggestion(report, after_close) is None

    first.participant_type = second.participant_type = 'Volunteer'
    assert reports.reported_volunteer_suggestion(report, after_close) is None  # The same volunteer attended both.
    report.exclusions = [{'activity_id': second.id}]
    assert reports.reported_volunteer_suggestion(report, datetime(2026, 11, 11, 23, 59)) is None
    assert reports.reported_volunteer_suggestion(report, after_close) == 1

    first.participant_type = 'Mixed'
    assert reports.reported_volunteer_suggestion(report, after_close) is None
    first.participant_type = 'Volunteer'
    db.session.add(Registration(event_id=first.id, user_id=app.extra['users']['coordinator_a'],
                               status='confirmed'))
    db.session.flush()
    assert reports.reported_volunteer_suggestion(report, after_close) is None


def test_verified_terminal_pdf_suggests_only_clear_blank_actuals(app):
    from reportlab.pdfgen.canvas import Canvas

    event = make_event(app)
    milestone = Milestone.query.filter_by(event_id=event.id, category='terminal_report').one()
    folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
    folder.mkdir()
    path = folder / 'terminal.pdf'
    pdf = Canvas(str(path))
    for index, line in enumerate([
        'Actual Beneficiaries: 12', 'Actual Beneficiary Groups: Readers',
        'Actual Services: Reading workshops', 'Actual Outcomes: Increased access', 'Recommendations: Repeat',
        'Actual Outcomes: Improved reading', 'Campus role: Participated', 'Beneficiary encounters: 0',
    ]):
        pdf.drawString(50, 790 - index * 22, line)
    pdf.save()
    milestone.filename = path.name
    milestone.upload_path = f'milestones/{path.name}'
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind='terminal_report').one()
    decision.document = {'milestone_id': milestone.id}
    report = make_report(app, events=[event])
    item = report.items[0]
    item.conducted = False
    assert not reports.terminal_item_suggestions(report, reports.draft_inputs(report)[0], {})
    assert reports.terminal_actual_suggestion(report) is None

    decision.document = dict(decision.document, verified_at='2026-11-12T08:00:00')
    report.actual = {'services': 'Coordinator’s saved text'}
    db.session.commit()
    source = f'milestone-{milestone.id}'
    parsed = reports.terminal_actual_suggestion(report)
    assert parsed['values'] == {
        'beneficiaries': '12', 'beneficiary_groups': 'Readers', 'services': 'Reading workshops', 'recommendations': 'Repeat',
    }
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/api/v1/workspaces/reports?year=2026&quarter=4&record={report.id}'
    selected = client.get(url).json['selected']
    label = f'Quarter activity · Legacy activity {event.id} · {event.date:%d %b %Y} · terminal.pdf'
    assert selected['terminal_items'] == {str(item.id): {
        'source_id': source, 'label': label, 'role': 'participated', 'encounters': 0}}
    assert selected['terminal_actual_suggestion'] == {
        'source_id': source, 'label': label,
        'values': {'beneficiaries': '12', 'beneficiary_groups': 'Readers', 'recommendations': 'Repeat'},
    }
    assert selected['actual']['services'] == 'Coordinator’s saved text'

    save_url = f'/hub/reports/{report.id}/results'
    follow = selected['impact_suggestion']
    assert follow['automatic'] and follow['value'].startswith('Repeat. Assess the impact of Quarter activity on ')
    data = {'actual.beneficiaries': '12', 'terminal_actual_source.beneficiaries': source,
            'actual.recommendations': follow['value'], 'terminal_actual_source.recommendations': source,
            'impact_follow_up': '1'}
    assert client.post(save_url, data={**data, 'actual.recommendations': 'Wrong date'}).status_code == 409
    headers = {'Accept': 'application/json'}
    assert client.post(save_url, data=data, headers=headers).status_code == 200
    assert report.actual['recommendations'] == follow['value']
    assert 'impact_suggestion' not in client.get(url).json['selected']
    assert client.post(save_url, data={'actual.recommendations': ''}, headers=headers).status_code == 200
    cleared = client.get(url).json['selected']
    assert not cleared['impact_suggestion']['automatic']
    assert 'recommendations' not in cleared['terminal_actual_suggestion']['values']
    decision.document = dict(decision.document, correction_requested_at='2026-11-13T08:00:00')
    db.session.commit()
    assert client.post(save_url, data=data, headers=headers).status_code == 409
    item_url = selected['items'][0]['save_url']
    assert client.post(item_url, data={'terminal_item_source': source}, headers=headers).status_code == 409
    assert client.post(save_url, data={'actual.beneficiaries': '15'}, headers=headers).status_code == 200
    assert report.actual['beneficiaries'] == '15'

    decision.document = {'milestone_id': milestone.id, 'verified_at': '2026-11-12T08:00:00'}
    prior = make_report(app, version=3, status='returned', events=[event])
    prior.frozen = {'actual': {'services': 'Original wording'}}
    revised = make_report(app, version=4, source=prior, events=[event])
    correction_url = f'/api/v1/workspaces/reports?year=2026&quarter=4&record={revised.id}'
    draft = client.get(correction_url).json['selected']
    assert draft['actual']['services'] == 'Health outreach'
    assert 'impact_suggestion' not in draft
    assert draft['correction']['original']['services'] == 'Original wording'
    assert draft['correction']['options']['services']['value'] == 'Reading workshops'
    correction_data = {'actual.services': 'Reading workshops', 'terminal_actual_source.services': source}
    correction_save = f'/hub/reports/{revised.id}/results'
    assert client.post(correction_save, data=correction_data, headers=headers).status_code == 200
    verified = decision.document
    decision.document = dict(verified, correction_requested_at='2026-11-13T08:00:00')
    db.session.commit()
    assert client.post(correction_save, data=correction_data, headers=headers).status_code == 409
    assert 'services' not in client.get(correction_url).json['selected']['correction']['options']
    decision.document = verified
    second = make_event(app, title='Second activity')
    group = make_report(app, version=2, events=[event, second])
    assert reports.terminal_actual_suggestion(group) is None
    suggestions = reports.terminal_item_suggestions(group, reports.draft_inputs(group)[0], {})
    assert list(suggestions) == [group.items[0].id]
    assert 'role' not in suggestions[group.items[0].id]
    assert client.post(item_url, data={'terminal_item_source': source, 'conducted': 'on',
        f'item.{item.id}.beneficiary_encounters': '22'}, headers=headers).status_code == 200
    saved = client.get(url).json['selected']
    assert saved['terminal_items'] == {}
    assert saved['items'][0]['conducted'] and saved['items'][0]['beneficiary_encounters'] == 22
    assert client.post(item_url, data={'terminal_item_source': source}, headers=headers).status_code == 200
    cleared = client.get(url).json['selected']
    assert not cleared['items'][0]['conducted'] and cleared['items'][0]['beneficiary_encounters'] is None
    assert not cleared['terminal_items']


def test_terminal_activity_suggestions_need_explicit_unambiguous_labels(app, tmp_path):
    from reportlab.pdfgen.canvas import Canvas

    report = make_report(app)
    item = report.items[0]
    item.conducted = False
    path = tmp_path / 'activity.pdf'
    files = {'terminal_report': {'milestone-1': dict(activity_id=item.activity_id, path=path,
        name=path.name, label='Activity PDF')}}

    def preview(*lines):
        pdf = Canvas(str(path))
        for index, line in enumerate(lines):
            pdf.drawString(50, 790 - index * 22, line)
        pdf.save()
        return reports.terminal_item_suggestions(report, files, {})

    assert not preview('Actual beneficiaries: 22', 'Attendance: 12')
    assert not preview('Campus role: Conducted', 'Campus role: Participated', 'Beneficiary encounters: -1')
    assert not preview('Campus role: Organizer', 'Beneficiary encounters: 10', 'Beneficiary encounters: 22')
    item.beneficiary_encounters = 0
    assert preview('Campus role: Conducted', 'Beneficiary encounters: 22')[item.id] == {
        'role': 'conducted', 'source_id': 'milestone-1', 'label': 'Activity PDF'}


def test_stale_attendance_suggestion_requires_review_and_allows_manual_total(app):
    report = make_report(app)
    coordinator = login(app.test_client(), app, 'coordinator_a')
    url = f'/hub/reports/{report.id}/results'
    headers = {'Accept': 'application/json'}
    payload = {'actual.reported_volunteers': '1', 'volunteer_attendance_suggestion': '1'}
    assert coordinator.post(url, data=payload, headers=headers).status_code == 409
    assert report.actual['reported_volunteers'] == '18'
    payload['actual.reported_volunteers'] = '2'
    assert coordinator.post(url, data=payload, headers=headers).status_code == 200
    assert report.actual['reported_volunteers'] == '2'


def test_first_terminal_pdf_upload_requires_separate_verification_and_rejects_retry(app):
    from io import BytesIO

    event = make_event(app)
    Milestone.query.filter_by(event_id=event.id, category='terminal_report').delete()
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind='terminal_report').one()
    decision.document = None
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/workspace/activities/{event.id}/documents/upload'

    def upload():
        return client.post(url, data={'category': 'terminal_report', 'evidence_kind': 'terminal_report',
                                     'first_terminal_pdf': '1',
                                     'file': (BytesIO(b'%PDF-1.4 sample'), 'terminal.pdf')},
                           headers={'Accept': 'application/json'})

    assert upload().status_code == 200
    assert not decision.document.get('verified_at') and HubReport.query.count() == 0
    assert upload().status_code == 409
    assert Milestone.query.filter_by(event_id=event.id, category='terminal_report').count() == 1


def test_reuse_only_included_verified_files(app):
    from app.models.workspace import ActivityProposal
    event = make_event(app)
    event.proposal_document = {'name': 'plan.pdf', 'path': 'evidence.pdf'}
    db.session.add(ActivityProposal(event_id=event.id, content={'volunteer_count': '12'}))
    report = make_report(app, events=[event])
    row = Milestone.query.filter_by(event_id=event.id).one()
    row.upload_path = 'milestones/result.pdf'
    folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
    folder.mkdir(exist_ok=True)
    source = folder / 'result.pdf'
    source.write_bytes(b'%PDF-1.4 activity result')
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id).one()
    decision.document = dict(name=row.filename, milestone_id=row.id)
    db.session.commit()
    choices, expected, present, suggestions = reports.draft_inputs(report)
    assert 'proposal' in choices and 'terminal_report' not in choices
    assert expected == {'volunteers': '12'} and present == 1
    assert suggestions['expected_sources'] == ['plan.pdf']
    assert 'terminal_report' not in suggestions['reason_suggestions']
    assert report.expected['volunteers'] == '20'
    verify = f'/workspace/activities/{event.id}/documents/verify'
    payload = dict(kind='terminal_report', milestone_id=row.id)
    assert login(app.test_client(), app, 'director').post(verify, data=payload).status_code == 409
    assert login(app.test_client(), app, 'coordinator_b').post(verify, data=payload).status_code == 404
    client = login(app.test_client(), app, 'coordinator_a')
    assert client.post(verify, data=dict(payload, milestone_id=row.id + 999)).status_code == 409
    assert client.post(verify, data=payload).status_code == 302
    assert decision.document['verified_by_id'] == app.extra['users']['coordinator_a']
    assert reports.draft_inputs(report)[3]['reason_suggestions']['terminal_report'] == {
        'status': 'required', 'reason': 'Completed activity report', 'activities': 1,
    }
    assert client.post(verify, data=payload).status_code == 409
    url = f'/hub/reports/{report.id}/forms'
    data = {'forms.terminal_report.status': 'required', 'forms.terminal_report.reason': 'Results',
            'forms.terminal_report.reuse': f'proposal-{event.id}'}
    assert client.post(url, data=data).status_code == 409
    data['forms.terminal_report.reuse'] = f'milestone-{row.id}'
    report.exclusions = [dict(activity_id=event.id, reason='Excluded')]
    db.session.commit()
    assert client.post(url, data=data).status_code == 409
    report.exclusions = []
    db.session.commit()
    assert client.post(url, data=data).status_code == 302
    copy = report.form_statuses['terminal_report']['document']
    saved = folder.parent / 'proposals' / copy['path']
    assert saved.read_bytes() == source.read_bytes()
    source.write_bytes(b'%PDF-1.4 changed')
    assert saved.read_bytes() != source.read_bytes()
    login(client, app, 'coordinator_b')
    assert client.post(url, data=data).status_code in (403, 404)


def test_expected_services_suggestions_respect_scope_and_preserve_edits(app):
    from app.models.workspace import ActivityProposal

    first, second = make_event(app), make_event(app, 'Second activity')
    first.proposal_record = ActivityProposal(content={'expected_services': 'Reading workshops'})
    second.proposal_record = ActivityProposal(content={})
    report = make_report(app, events=[first, second])
    assert 'services' not in reports.draft_inputs(report)[1]
    second.proposal_record.content = {'expected_services': 'Reading workshops'}
    assert reports.draft_inputs(report)[1]['services'] == 'Reading workshops'
    second.proposal_record.content = {'expected_services': 'Tutoring'}
    assert set(reports.draft_inputs(report)[1]['services'].split(', ')) == {'Reading workshops', 'Tutoring'}
    report.exclusions = [dict(activity_id=second.id, reason='Outside the scope')]
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/api/v1/workspaces/reports?year=2026&quarter=4&record={report.id}'
    selected = client.get(url).json['selected']
    assert selected['expected_defaults']['services'] == 'Reading workshops'
    assert selected['expected']['services'] == 'Health outreach'
    assert selected['actual']['services'] == 'Health outreach'


def test_report_reason_suggestions_require_agreement_of_included_activities(app):
    one, two = make_event(app), make_event(app)
    report = make_report(app, events=[one, two])
    records = [ActivityEvidenceDecision(activity_id=event.id, kind='client_survey',
               status='not_applicable', reason='No client survey for this activity type')
               for event in (one, two)]
    db.session.add_all(records)
    db.session.commit()
    suggestion = reports.draft_inputs(report)[3]['reason_suggestions']['client_survey']
    assert suggestion['activities'] == 2 and suggestion['status'] == 'not_applicable'
    records[1].reason = 'The campus logged feedback separately'
    db.session.commit()
    assert 'client_survey' not in reports.draft_inputs(report)[3]['reason_suggestions']
    client = login(app.test_client(), app, 'coordinator_a')
    data = {'forms.client_survey.status': suggestion['status'],
            'forms.client_survey.reason': 'Coordinator edit',
            'forms.client_survey.suggested': suggestion['reason']}
    url = f'/hub/reports/{report.id}/forms'
    assert client.post(url, data=data).status_code == 409
    report.exclusions = [dict(activity_id=two.id, reason='Outside the scope')]
    db.session.commit()
    assert reports.draft_inputs(report)[3]['reason_suggestions']['client_survey'] == {
        **suggestion, 'activities': 1,
    }
    assert client.post(url, data=data).status_code == 302
    assert report.form_statuses['client_survey']['reason'] == 'Coordinator edit'


def test_verify_terminal_and_create_private_quarterly_draft(app):
    event = make_event(app)
    other = make_event(app, 'Other eligible activity')
    make_event(app, 'Other campus', campus_id=app.extra['campus_b'])
    row = Milestone.query.filter_by(event_id=event.id).one()
    row.upload_path = 'milestones/terminal.pdf'
    file = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / row.upload_path
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(b'%PDF-1.4 activity result')
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id).one()
    decision.document = dict(milestone_id=row.id, replaces_milestone_id=999)
    other_upload = Milestone.query.filter_by(event_id=other.id).one()
    other_upload.filename = 'other-terminal.pdf'
    other_upload.upload_path = 'milestones/other-terminal.pdf'
    (file.parent / other_upload.filename).write_bytes(b'%PDF-1.4 another result')
    other_decision = ActivityEvidenceDecision.query.filter_by(activity_id=other.id).one()
    other_decision.document = dict(milestone_id=other_upload.id, verified_at='2026-11-13T09:00:00')
    db.session.commit()
    verify = f'/workspace/activities/{event.id}/documents/verify'
    payload = dict(kind='terminal_report', milestone_id=row.id, create_quarterly_draft='1')
    path = f'/api/v1/workspaces/activities?year=2026&record={event.id}&detail=documents'
    director = login(app.test_client(), app, 'director')
    assert director.post(verify, data=payload).status_code == 403
    client = login(app.test_client(), app, 'coordinator_a')
    data = client.get(path).get_json()['selected']['detail_data']
    terminal = next(row for row in data['evidence_decisions'] if row['kind'] == 'terminal_report')
    assert terminal['draft_option'] == dict(year=2026, quarter=4, activity_count=2)
    assert client.post(verify, data=dict(payload, milestone_id=row.id + 999)).status_code == 409
    assert not decision.document.get('verified_at')
    assert HubReport.query.count() == 0

    response = client.post(verify, data=payload)
    assert response.status_code == 302
    report = HubReport.query.one()
    assert response.location.endswith(f'/hub/reports/{report.id}')
    assert report.status == 'draft' and report.frozen is None
    assert {item.activity_id for item in report.items} == {event.id, other.id}
    assert decision.document['verified_by_id'] == app.extra['users']['coordinator_a']
    suggestion = f'milestone-{row.id}'
    assert report.form_statuses == {'terminal_report': {'suggested_source_id': suggestion}}
    path = f'/api/v1/workspaces/reports?year=2026&quarter=4&record={report.id}'
    selected = client.get(path).get_json()['selected']
    assert selected['terminal_report_suggestion'] == suggestion
    assert {item['id']: item['label'] for item in selected['reuse_options']['terminal_report']} == {
        suggestion: f'{event.title} · Legacy activity {event.id} · {event.date:%d %b %Y} · {row.filename}',
        f'milestone-{other_upload.id}': f'{other.title} · Legacy activity {other.id} · {other.date:%d %b %Y} · {other_upload.filename}',
    }
    assert client.post(verify, data=payload).status_code == 409
    assert HubReport.query.count() == 1
    assert login(director, app, 'director').get(response.location).status_code == 403

    client = login(client, app, 'coordinator_a')
    forms_url = f'/hub/reports/{report.id}/forms'
    pending = {'forms.proposal.status': 'not_applicable', 'forms.proposal.reason': 'Separate record',
               'forms.terminal_report.reuse': suggestion}
    assert client.post(forms_url, data=pending).status_code == 302
    assert report.form_statuses['terminal_report']['suggested_source_id'] == suggestion
    assert 'document' not in report.form_statuses['terminal_report']
    assert client.post(f'/hub/reports/{report.id}/endorse').status_code == 409

    decision.document = {**decision.document, 'correction_requested_at': '2026-11-14T10:00:00'}
    db.session.commit()
    selected = client.get(path).get_json()['selected']
    assert selected['terminal_report_suggestion'] == suggestion
    assert suggestion not in {item['id'] for item in selected['reuse_options']['terminal_report']}
    replacement = dict(pending, **{'forms.terminal_report.status': 'required',
                                  'forms.terminal_report.reason': 'Documents the quarter'})
    assert client.post(forms_url, data=replacement).status_code == 409
    replacement['forms.terminal_report.reuse'] = f'milestone-{other_upload.id}'
    assert client.post(forms_url, data=replacement).status_code == 302
    assert report.form_statuses['terminal_report']['source_id'] == f'milestone-{other_upload.id}'
    assert 'suggested_source_id' not in report.form_statuses['terminal_report']


def test_verify_and_create_requires_eligible_activity_and_unused_quarter(app):
    event = make_event(app)
    ActivityEvidenceDecision.query.filter_by(activity_id=event.id).one().document = {'name': 'terminal.pdf'}
    row = Milestone.query.filter_by(event_id=event.id).one()
    row.upload_path = 'milestones/terminal.pdf'
    file = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / row.upload_path
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(b'%PDF-1.4 activity result')
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id).one()
    db.session.add(ActivityEvidenceDecision(activity_id=event.id, kind='post_evaluation',
                                           status='required'))
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    verify = f'/workspace/activities/{event.id}/documents/verify'
    payload = dict(kind='terminal_report', milestone_id=row.id, create_quarterly_draft='1')
    assert client.post(verify, data=payload).status_code == 409
    assert decision.document.get('verified_at') is None
    assert HubReport.query.count() == 0

    make_report(app, events=[event])
    assert client.post(verify, data=payload).status_code == 409
    assert decision.document.get('verified_at') is None
    payload.pop('create_quarterly_draft')
    assert client.post(verify, data=payload).status_code == 302
    assert decision.document.get('verified_at')
    assert HubReport.query.count() == 1


def test_annual_consolidation_csv_preserves_quarterly_exclusions(app):
    included, excluded = make_event(app), make_event(app, 'Excluded activity')
    report = make_report(app, events=[included, excluded])
    report.exclusions = [dict(activity_id=excluded.id, reason='Filed elsewhere')]
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    assert client.post(f'/hub/reports/{report.id}/endorse').status_code == 302
    assert client.post('/hub/reports/annual/new', data=dict(
        title='Annual', year=report.year, source_report_id=report.id)).status_code == 302
    annual = HubReport.query.filter_by(scope='annual').one()
    assert annual.activity_ids == [included.id]
    assert client.post(f'/hub/reports/{annual.id}/endorse').status_code == 302
    package = reports.build_consolidation([report, annual], report.year)
    assert package.frozen['overall_count'] == 1
    csv = reports.export_consolidation_csv(package.frozen).getvalue()
    assert b'Excluded activity' not in csv and included.title.encode() in csv


def test_form_requirement_logic(app):
    with app.app_context():
        assert set(reports.FORM_KINDS) == {'proposal', 'post_evaluation',
                                           'terminal_report', 'client_survey'}
        valid = {'terminal_report': {'status': 'required',
                                     'document': {'name': 'report.pdf', 'path': 'x'}},
                 'client_survey': {'status': 'not_applicable', 'reason': 'No clients surveyed.'}}
        assert reports.validate_form_statuses(valid) == valid
        with pytest.raises(ValueError):
            reports.validate_form_statuses({'proposal': {'status': 'required'}})
        with pytest.raises(ValueError):
            reports.validate_form_statuses({'proposal': {'status': 'not_applicable'}})
        with pytest.raises(ValueError):
            reports.validate_form_statuses({'unknown': {'status': 'required',
                                                        'document': {'name': 'x', 'path': 'y'}}})


def test_photo_only_activity_needs_terminal_decision_or_reasoned_na(app):
    with app.app_context():
        event = make_event(app, 'Photo only')
        Milestone.query.filter_by(event_id=event.id).one().category = 'photo'
        decision = ActivityEvidenceDecision.query.filter_by(
            activity_id=event.id, kind='terminal_report').one()
        db.session.delete(decision)
        db.session.commit()
        assert 'Terminal report applicability not recorded' in reports.evidence_gaps(event.id)
        assert event.id not in {row.id for row in reports.eligible_activities(
            event.campus_id, 2026, 4)}
        db.session.add(ActivityEvidenceDecision(activity_id=event.id,
            kind='terminal_report', status='not_applicable', reason='Photo record is the authorized evidence.'))
        db.session.commit()
        assert reports.evidence_gaps(event.id) == []
        assert event.id in {row.id for row in reports.eligible_activities(
            event.campus_id, 2026, 4)}


def test_expected_actual_separation_and_attendance_distinction(app):
    with app.app_context():
        report = make_report(app)
        frozen = reports.build_frozen(report)
        assert frozen['expected']['beneficiaries'] == '120'
        assert frozen['actual']['reported_volunteers'] == '18'
        assert frozen['reported_volunteers'] == '18'
        assert frozen['attendance_verified'] == 1
        assert 'impact' not in str(frozen['expected']).lower()
        assert 'satisfaction' not in str(frozen['attendance_verified'])


def test_eligibility_and_attendance_lock_across_report_scopes(app, monkeypatch):
    from app.services import coordinator_reports
    event = make_event(app)
    report = make_report(app, events=[event])
    client = login(app.test_client(), app, 'coordinator_a')
    headers = {'Accept': 'application/json'}
    now = datetime(2026, 11, 11, 23, 59, 59)
    for module in ('app.services.coordinator_reports', 'app.routes.hub_reports', 'app.routes.api_v1_reports'):
        monkeypatch.setattr(module + '.local_now', lambda: now)
    path = f'/hub/reports/{report.id}/endorse'
    for scope in ('annual', 'project', 'quarterly'):
        report.scope = scope
        report.quarter = 4 if scope == 'quarterly' else None
        db.session.commit()
        reason = 'current endorsed quarterly report' if scope == 'annual' else 'midnight'
        assert reason in coordinator_reports.readiness(report)[-1]['label']
        result = client.post(path, headers=headers)
        assert result.status_code == 409 and reason in result.json['error']
        assert report.status == 'draft' and not report.frozen
    project = dict(title='Completed project', activity_id=event.id, year=2026)
    assert client.post('/hub/reports/project/new', data=project, headers=headers).status_code == 200
    record = Attendance.query.filter_by(event_id=event.id).one()
    record.status = 'absent'
    db.session.commit()
    now = datetime(2026, 11, 12)
    assert all(check['ok'] for check in coordinator_reports.readiness(report))
    assert client.post(path, headers=headers).status_code == 200
    assert report.frozen['attendance_verified'] == 0
    annual = dict(title='Annual', source_report_id=report.id, year=2026)
    url = '/hub/reports/annual/new'
    assert client.post(url, data=dict(annual, year=2025), headers=headers).status_code == 400
    first = client.post(url, data=annual, headers=headers)
    retry = client.post(url, data=dict(annual, title='Retry'), headers=headers)
    assert first.status_code == retry.status_code == 200
    assert first.json['redirect_url'] == retry.json['redirect_url']
    assert HubReport.query.filter_by(scope='annual').one().title == 'Annual'


def test_project_rechecks_completion_year_and_evidence(app, monkeypatch):
    now = datetime(2026, 11, 12)
    monkeypatch.setattr('app.routes.hub_reports.local_now', lambda: now)
    event = make_event(app)
    client = login(app.test_client(), app, 'coordinator_a')
    data = dict(title='Project', year=2026, activity_id=event.id)
    url = '/hub/reports/project/new'
    assert client.post(url, data=dict(data, year=2025)).status_code == 400
    assert client.post(url, data=data).status_code == 302
    project = HubReport.query.filter_by(scope='project').one()
    for end in (None, event.date, datetime(2026, 11, 14)):
        event.end_date = end
        db.session.commit()
        assert client.post(url, data=data).status_code == 400
        assert client.post(f'/hub/reports/{project.id}/endorse').status_code == 409
    event.end_date = datetime(2026, 11, 11)
    ActivityEvidenceDecision.query.filter_by(activity_id=event.id).one().document = None
    db.session.commit()
    assert client.post(url, data=data).status_code == 400
    assert client.post(f'/hub/reports/{project.id}/endorse').status_code == 409


def test_project_report_and_quarter_assignment(app):
    with app.app_context():
        assert reports.quarter_for(date(2026, 11, 26)) == 4
        assert reports.quarter_for(date(2026, 1, 5)) == 1
        first = make_event(app, 'First linked activity')
        second = make_event(app, 'Second linked activity')
        eligible = reports.eligible_activities(app.extra['campus_a'], 2026, 4)
        assert {event.id for event in eligible} >= {first.id, second.id}
        client = login(app.test_client(), app, 'coordinator_a')
        result = client.post('/hub/reports/project/new', data={
            'title': 'Outreach project', 'year': '2026',
            'activity_id': [str(first.id), str(second.id)]})
        assert result.status_code == 302
        report = HubReport.query.filter_by(scope='project').first()
        assert report is not None and len(report.items) == 2


def test_five_working_day_requirement(app):
    with app.app_context():
        # Friday 2026-11-20 plus five weekdays is Friday 2026-11-27.
        assert reports.working_days_after(date(2026, 11, 20), 5) == date(2026, 11, 27)
        memo = CallMemorandum(reference='MEM-X', title='Call', target_campuses=[],
                              document={'name': 'memo.pdf', 'path': 'x'}, status='released')
        call = ProposalCall(reference='CALL-X', campus_id=app.extra['campus_a'],
                            memorandum_id=None, public_token='x', is_open=True)
        db.session.add_all([memo, call])
        db.session.flush()
        proposal = DepartmentProposal(reference='DP-X', call_id=call.id,
            campus_id=app.extra['campus_a'], department_name='Office', proponent='P',
            contact='c', email='a@b.c', receipt_token='r',
            document={'name': 'p.pdf', 'path': 'x'})
        db.session.add(proposal)
        db.session.flush()
        event = Event(title='External engagement', description='With agency',
                      date=datetime(2026, 11, 19, 9, 0), end_date=datetime(2026, 11, 20, 17, 0),
                      slots=10, category='Community', campus_id=app.extra['campus_a'],
                      lifecycle_status='approved')
        db.session.add(event)
        db.session.flush()
        link = HubActivityLink(reference='ACT-X', event_id=event.id, proposal_id=proposal.id,
            proposal_version=1, campus_id=app.extra['campus_a'], is_external_agency=True)
        db.session.add(link)
        db.session.commit()
        client = login(app.test_client(), app, 'coordinator_a')
        response = client.post(f'/hub/activities/{link.id}/external', data={
            'is_external_agency': '1', 'report_deadline_note': 'Five working days after end.'})
        assert response.status_code == 302
        # No university calendar file is supplied, so no due date may be invented.
        assert link.report_due_date is None
        assert not link.presidential_approval_reference


def test_endorsement_freeze_return_revision_and_privacy(app):
    with app.app_context():
        report = make_report(app)
        director = login(app.test_client(), app, 'director')
        assert director.get(f'/hub/reports/{report.id}').status_code == 403
        assert director.get(f'/hub/reports/{report.id}/export/pdf').status_code == 403
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.post(f'/hub/reports/{report.id}/endorse').status_code == 302
        assert report.status == 'endorsed'
        frozen_totals = dict(report.frozen['totals'])
        director = login(director, app, 'director')
        assert director.get(f'/hub/reports/{report.id}', follow_redirects=True).status_code == 200
        item = report.items[0]
        item.category = 'Changed after endorsement'
        db.session.commit()
        assert report.frozen['totals'] == frozen_totals
        assert 'Changed after endorsement' not in str(report.frozen)
        assert director.post(f'/hub/reports/{report.id}/return',
                             data={'note': 'Attach the survey summary'}).status_code == 302
        coordinator = login(coordinator, app, 'coordinator_a')
        assert coordinator.post(f'/hub/reports/{report.id}/revise').status_code == 302
        versions = HubReport.query.filter_by(reference=report.reference).order_by(
            HubReport.version).all()
        assert [row.version for row in versions] == [1, 2]
        assert versions[1].replaces_id == report.id
        assert report.status == 'returned'


def test_endorsement_rechecks_required_documents_and_freezes_endorsed_identity(app):
    with app.app_context():
        report = make_report(app)
        report.form_statuses = {**report.form_statuses, 'terminal_report': {'status': 'required', 'reason': 'Campus report'}}
        db.session.commit()
        coordinator = login(app.test_client(), app, 'coordinator_a')
        rejected = coordinator.post(f'/hub/reports/{report.id}/endorse')
        assert rejected.status_code == 409
        assert report.status == 'draft' and not report.frozen

        report.form_statuses = {**report.form_statuses, 'terminal_report': {
            'status': 'required', 'reason': 'Campus report',
            'document': {'name': 'terminal.pdf', 'path': 'unavailable.pdf'}}}
        db.session.commit()
        assert coordinator.post(f'/hub/reports/{report.id}/endorse').status_code == 409
        assert report.status == 'draft' and not report.frozen

        report.form_statuses = {**report.form_statuses, 'terminal_report': {'status': 'required', 'reason': 'Campus report',
            'document': {'name': 'evidence.pdf', 'path': 'evidence.pdf'}}}
        db.session.commit()
        assert coordinator.post(f'/hub/reports/{report.id}/endorse').status_code == 302
        assert report.status == report.frozen['status'] == 'endorsed'
        assert report.frozen['endorsed_at'] == report.endorsed_at.isoformat()
        assert report.frozen['beneficiary_encounters'] is None


def test_quarterly_endorsement_requires_core_results(app):
    with app.app_context():
        report = make_report(app)
        report.actual = {'beneficiaries': '135'}
        db.session.commit()
        coordinator = login(app.test_client(), app, 'coordinator_a')
        response = coordinator.post(f'/hub/reports/{report.id}/endorse')
        assert response.status_code == 409
        assert b'actual results' in response.data.lower()
        assert report.status == 'draft' and not report.frozen


def test_save_and_endorse_rolls_back_files_and_edits_on_readiness_failure(app):
    from pypdf import PdfWriter
    from app.models.notification import Notification

    report = make_report(app)
    extra = make_event(app, 'Additional eligible activity')
    milestone = Milestone.query.filter_by(event_id=extra.id).one()
    milestone.upload_path = 'milestones/verified.pdf'
    source = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / milestone.upload_path
    source.parent.mkdir(exist_ok=True)
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=400)
    with source.open('wb') as stream:
        writer.write(stream)
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=extra.id).one()
    decision.document = dict(milestone_id=milestone.id, verified_at='2026-12-01T10:00:00')
    db.session.commit()
    proposals = source.parent.parent / 'proposals'
    existing_files = set(proposals.iterdir())
    version = reports.draft_revision(report)
    data = {'section': ['results', 'include-activities', 'forms'], 'revision': version,
            'endorse_after_save': '1', 'include-activities:activity_id': str(extra.id)}
    for group in ('expected', 'actual'):
        data.update({f'results:{group}.{key}': value for key, value in getattr(report, group).items()})
    for kind in reports.FORM_KINDS:
        data[f'forms:forms.{kind}.status'] = 'required' if kind == 'terminal_report' else 'not_applicable'
        data[f'forms:forms.{kind}.reason'] = 'Reviewed for this quarter'
    data['forms:forms.terminal_report.reuse'] = f'milestone-{milestone.id}'
    old_services = report.actual['services']
    data['results:actual.services'] = ''
    client = login(app.test_client(), app, 'coordinator_a')
    path = f'/hub/reports/{report.id}/draft'
    headers = {'Accept': 'application/json'}
    response = client.post(path, data=data, headers=headers)
    assert response.status_code == 409 and 'actual results' in response.get_json()['error'].lower()
    assert report.status == 'draft' and report.frozen is None
    assert reports.draft_revision(report) == version
    assert report.actual['services'] == old_services
    assert set(proposals.iterdir()) == existing_files
    notices = Notification.query.filter_by(title='Campus report endorsed',
                                           user_id=app.extra['users']['director'])
    assert notices.count() == 0

    data['results:actual.services'] = 'Community reading sessions'
    assert client.post(path, data=data, headers=headers).get_json()['status'] == 'endorsed'
    assert report.frozen['actual']['services'] == 'Community reading sessions'
    assert extra.id in {item['activity_id'] for item in report.frozen['activities']}
    assert report.form_statuses['terminal_report']['source_id'] == f'milestone-{milestone.id}'
    assert client.post(path, data=data, headers=headers).status_code == 409
    assert notices.count() == 1


def test_frozen_beneficiary_total_stays_unknown_until_all_items_have_counts(app):
    with app.app_context():
        report = make_report(app, events=[make_event(app, 'First'), make_event(app, 'Second')])
        report.items[0].beneficiary_encounters = 3
        report.items[1].beneficiary_encounters = None
        assert reports.build_frozen(report)['beneficiary_encounters'] is None
        report.items[1].beneficiary_encounters = 0
        assert reports.build_frozen(report)['beneficiary_encounters'] == 3


def test_not_applicable_volunteer_count_is_not_a_consolidated_number(app):
    with app.app_context():
        report = make_report(app, status='endorsed')
        report.actual = {**report.actual, 'reported_volunteers': 'N/A'}
        report.frozen = reports.build_frozen(report)
        db.session.commit()
        package = reports.build_consolidation([report], 2026, 4)
        assert package.frozen['reported_volunteers'] is None


def test_director_exports_frozen_version_and_ovprei(app):
    with app.app_context():
        report = make_report(app, status='endorsed')
        report.frozen = reports.build_frozen(report)
        db.session.commit()
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.get(f'/hub/reports/{report.id}/export/pdf').status_code == 403
        director = login(app.test_client(), app, 'director')
        pdf = director.get(f'/hub/reports/{report.id}/export/pdf')
        xlsx = director.get(f'/hub/reports/{report.id}/export/xlsx')
        assert pdf.status_code == 200 and pdf.mimetype == 'application/pdf'
        assert xlsx.status_code == 200 and xlsx.mimetype.endswith('spreadsheetml.sheet')
        assert ReportExport.query.filter_by(report_id=report.id).count() == 2
        response = director.post(f'/hub/reports/{report.id}/ovprei', data={
            'submission_reference': 'OVPREI-2026-01', 'submitted_at': '2026-11-26'})
        assert response.status_code == 410
        assert report.ovprei_reference is None
        assert report.status == 'endorsed'


def test_unendorsed_evidence_hidden_from_director(app):
    with app.app_context():
        report = make_report(app)
        report.form_statuses = {'terminal_report': {'status': 'required',
            'reason': '', 'document': {'name': 'evidence.pdf', 'path': 'evidence.pdf'}}}
        db.session.commit()
        from app.services import hub_documents as docs
        token = docs.make_token('report_form', report, key='terminal_report')
        director = login(app.test_client(), app, 'director')
        assert director.get(f'/hub/documents/view/{token}').status_code == 403
        coordinator = login(app.test_client(), app, 'coordinator_a')
        assert coordinator.get(f'/hub/documents/view/{token}').status_code == 200


def test_matching_session_names_require_separate_verified_files(app):
    a, b = make_event(app), make_event(app)
    report = make_report(app, events=[a, b])
    client = login(app.test_client(), app, 'coordinator_a')
    folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
    folder.mkdir(exist_ok=True)
    for event in (a, b):
        upload = Milestone.query.filter_by(event_id=event.id).one()
        upload.upload_path = f'milestones/{event.id}.pdf'
        (folder / f'{event.id}.pdf').write_bytes(b'%PDF-1.4 example')
        decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id).one()
        decision.document = dict(milestone_id=upload.id, name=upload.filename)
        db.session.commit()
        assert event not in reports.eligible_activities(event.campus_id, 2026, 4)
        assert client.post(f'/hub/reports/{report.id}/endorse').status_code == 409
        assert client.post(f'/workspace/activities/{event.id}/documents/verify', data={
            'kind': 'terminal_report', 'milestone_id': upload.id}).status_code == 302
    choices = reports.draft_inputs(report)[0]['terminal_report']
    assert len({option['label'] for option in choices.values()}) == 2
    assert all('Nov 2026' in option['label'] for option in choices.values())
    upload.upload_path = 'milestones/missing.pdf'
    db.session.commit()
    assert not reports.evidence_gaps(a.id) and reports.evidence_gaps(b.id)
    assert client.post(f'/hub/reports/{report.id}/endorse').status_code == 409
    assert not report.frozen and report.status == 'draft'


def test_cancelled_registration_is_removed_from_draft_and_frozen_counts(app):
    a, b = make_event(app), make_event(app)
    report = make_report(app, events=[a, b])
    assert reports.draft_inputs(report)[2] == 2
    Registration.query.filter_by(event_id=b.id).one().status = 'cancelled'
    db.session.commit()
    assert reports.draft_inputs(report)[2] == 1
    client = login(app.test_client(), app, 'coordinator_a')
    assert client.post(f'/hub/reports/{report.id}/endorse').status_code == 302
    assert report.frozen['overall_count'] == 2 and report.frozen['attendance_verified'] == 1
    assert {row['activity_id']: row['recorded_present'] for row in report.frozen['activities']} == {a.id: 1, b.id: 0}
    assert Attendance.query.filter_by(event_id=b.id).count() == 1
