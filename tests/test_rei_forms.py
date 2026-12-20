from datetime import datetime
from types import SimpleNamespace
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

import pytest

from app.models import db
from app.models.event import Milestone
from app.models.simple_hub import ActivityEvidenceDecision
from app.services import hub_reports as reports
from app.services.proposal_record import capture_proposal
from app.services.rei_forms import read_results
from tests.test_simple_hub_reports import app, login, make_event, make_report


def word(*blocks):
    def paragraph(text):
        return f'<w:p><w:r><w:t>{escape(text)}</w:t></w:r></w:p>'

    xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
    for block in blocks:
        if isinstance(block, str):
            xml += paragraph(block)
        else:
            xml += '<w:tbl>'
            for row in block:
                xml += '<w:tr>' + ''.join('<w:tc>' + paragraph(cell) + '</w:tc>' for cell in row) + '</w:tr>'
            xml += '</w:tbl>'
    stream = BytesIO()
    with ZipFile(stream, 'w') as archive:
        archive.writestr('word/document.xml', xml + '</w:body></w:document>')
    return stream.getvalue()


def test_working_copies_are_staff_only(app, tmp_path, monkeypatch):
    monkeypatch.setattr(app, 'instance_path', str(tmp_path))
    root = tmp_path / 'rei-forms' / '2026'
    root.mkdir(parents=True)
    for kind in reports.FORM_KINDS:
        (root / f'{kind}.docx').write_bytes(word(kind))
    (root / 'impact_analysis.docx').write_bytes(word('Archived'))
    url = '/hub/reports/templates'
    assert app.test_client().get(url + '/2026/proposal').status_code != 200
    for role in ('volunteer', 'coordinator_a', 'director'):
        client = login(app.test_client(), app, role)
        page = client.get(url)
        if role == 'volunteer':
            assert page.status_code == 403
            assert client.get(url + '/2026/proposal').status_code == 403
            continue
        assert page.status_code == 200
        assert '1.4 Terminal report' in page.text and '1.5 Client satisfaction survey' in page.text
        assert 'impact_analysis' not in page.text
        assert client.get(url + '/2026/impact_analysis').status_code == 404
        assert ('Save Working Template' in page.text) == (role == 'director')
        if role == 'coordinator_a':
            assert client.post(url).status_code == 403
        for kind in reports.FORM_KINDS:
            route = f'{url}/2026/{kind}'
            assert route in page.text
            response = client.get(route)
            assert response.cache_control.no_store
            assert response.data == (root / f'{kind}.docx').read_bytes()
        assert client.get(url + '/2026/unlisted').status_code == 404


def test_proposal_plan_and_adjacent_boxes():
    data = word('VII. Target Beneficiaries', '☒ Farmers☐ Fisherfolks', 'IX. Activity Details',
                'Date and Duration: 2027-05-04 08:00 to 2027-05-04 11:30',
                'X. Implementation Plan',
                [['Activity', 'Persons Involved', 'Timeline', 'Expected Output'],
                 ['Reading clinic', 'Staff', 'May', 'One clinic']],
                'XII. Expected Outcomes', '☑ Increased Access to Services☐ Improved Skills & Knowledge')
    record, details, _, _ = capture_proposal(data, 'proposal.docx', posting=True)
    assert record['expected_services'] == 'Reading clinic'
    assert record['beneficiary_groups'] == ['Farmers']
    assert record['outcomes'] == ['Increased Access to Services']
    assert details['end_date'] == '2027-05-04T11:30'


def test_posting_labels_require_clear_values(app):
    from app.models.event import ActivityCategory
    from app.services.hub_activity import posting_defaults
    db.session.add(ActivityCategory(name='Reading sessions'))
    db.session.flush()
    path = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals' / 'posting.docx'
    proposal = SimpleNamespace(document={'path': path.name, 'name': path.name}, title='Reading')
    path.write_bytes(word('Activity Category: reading sessions', 'Participant Type: volunteer',
                          'Public Summary: Read together', 'Open Volunteer Slots: 10'))
    values = posting_defaults(proposal)
    assert values['category'] == ['Reading sessions'] and values['participant_type'] == ['Volunteer']
    assert values['description'] == ['Read together'] and values['slots'] == ['10']
    path.write_bytes(word('Activity Category: Unknown', 'Participant Type: Mixed',
                          'Participant Type: Volunteer', 'Estimated Number of Volunteers: 3',
                          'SDG: 4', 'SDG: 5'))
    assert not {'category', 'participant_type', 'slots', 'sdg_ids'} & posting_defaults(proposal).keys()


def test_posting_suggestions_are_separate_and_conservative(app):
    from app.models.event import ActivityCategory, SdgGoal
    from app.services.hub_activity import posting_defaults

    if not ActivityCategory.query.filter_by(name='Education & Literacy').first():
        db.session.add(ActivityCategory(name='Education & Literacy'))
    goal = SdgGoal.query.filter_by(number=4).first()
    if not goal:
        goal = SdgGoal(number=4, name='Education')
        db.session.add(goal)
    db.session.flush()
    path = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals' / 'reading.docx'
    proposal = SimpleNamespace(document={'path': path.name, 'name': path.name}, title='Reading Day')
    path.write_bytes(word('Estimated Number of Volunteers: 3', 'Expected Services: Reading workshops',
                          'Partnership Status: Existing MOA', 'General Objectives: Private note'))
    hints = {}
    original = posting_defaults(proposal, suggestions=hints)
    assert not original.keys() & hints.keys()
    assert hints['slots'] == ['3'] and hints['participant_type'] == ['Volunteer']
    assert hints['category'] == ['Education & Literacy'] and hints['sdg_ids'] == [str(goal.id)]
    assert hints['pr.partnership_status'] == ['existing']
    assert 'reading' in hints['description'][0] and 'Private note' not in str(hints)

    path.write_bytes(word('Volunteer Slots: 10', 'Estimated Number of Volunteers: 3',
                          'Public Summary: Lead a reading group', 'SDG: 4', 'SDG: 5',
                          'Participant Type: Mixed', 'Participant Type: Volunteer',
                          'Partnership Status: None', 'Partnership Status: New partnership'))
    hints = {}
    original = posting_defaults(proposal, suggestions=hints)
    assert original['slots'] == ['10'] and original['description'] == ['Lead a reading group']
    assert not {'slots', 'description', 'participant_type', 'pr.partnership_status', 'sdg_ids'} & hints.keys()


@pytest.mark.parametrize("batch", [False, True])
def test_verified_form_results_are_editable_and_source_bound(app, batch, monkeypatch):
    event = make_event(app)
    report = make_report(app, events=[event])
    report.actual = {'recommendations': 'Keep my edit'}
    folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
    folder.mkdir()
    evidence = {
        'terminal_report': word(
            [['Planned Output', 'Target', 'Actual Accomplishment Results', 'Outcome Indicators', 'Means of Verification'],
             ['Example: Training', '50', '52 participants trained', '35% gain', 'Photos'],
             ['Clinic', '15', 'Two clinics held', 'Improved reading', 'Attendance']],
            [['Challenge', 'Cause', 'Action Taken', 'Status'], ['E.g. Low attendance', '', '', ''],
             ['Rain', 'Storm', 'Moved indoors', 'Resolved']],
            [['Recommendation', 'Responsible Unit', 'Timeframe'], ['Repeat', 'Team', 'May']]),
        'post_evaluation': word('IV. Target Beneficiaries Reached    Actual Number of Beneficiaries: 15',
                                '☐ Farmers☑ Fisherfolks☐ Urban Poor', 'Number of Actual Volunteers: 4'),
        'client_survey': word('PANGALAN (Name)', 'Private Name', 'Total Score: 43', 'COMPUTED RATING: 86%'),
    }
    decisions = {}
    for kind, data in evidence.items():
        path = folder / f'{kind}.docx'
        path.write_bytes(data)
        row = Milestone(event_id=event.id, category=kind, filename=path.name,
                        upload_path=f'milestones/{path.name}', uploaded_by_id=app.extra['users']['coordinator_a'])
        db.session.add(row)
        db.session.flush()
        decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind=kind).first()
        if not decision:
            decision = ActivityEvidenceDecision(activity_id=event.id, kind=kind, status='required')
            db.session.add(decision)
        decision.document = {'milestone_id': row.id}
        decisions[kind] = decision
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/api/v1/workspaces/reports?year=2026&quarter=4&record={report.id}'
    assert not client.get(url).json['selected']['supporting_suggestions']
    verify = f'/workspace/activities/{event.id}/documents/verify'
    if batch:
        ids = {key: row.document['milestone_id'] for key, row in decisions.items()}
        payload = dict(kind='terminal_report', milestone_id=ids['terminal_report'],
                       also_verify=[f'{key}:{ids[key]}' for key in ('post_evaluation', 'client_survey')])
        assert login(app.test_client(), app, 'director').post(verify, data=payload).status_code == 403
        login(client, app, 'coordinator_a')
        assert client.post(verify, data={**payload, 'also_verify': payload['also_verify'] * 2}).status_code == 400
        stale = [payload['also_verify'][0], 'client_survey:99999']
        assert client.post(verify, data={**payload, 'also_verify': stale}).status_code == 409
        assert not any(row.document.get('verified_at') for row in decisions.values())
        assert client.post(verify, data=payload).status_code == 302
        assert len({row.document['verified_at'] for row in decisions.values()}) == 1
        assert client.post(verify, data=payload).status_code == 409
    else:
        for kind, decision in decisions.items():
            response = client.post(verify, data=dict(kind=kind, milestone_id=decision.document['milestone_id']))
            assert response.status_code == 302
    selected = client.get(url).json['selected']
    assert selected['terminal_actual_suggestion']['values'] == {
        'services': 'Two clinics held', 'outcomes': 'Improved reading', 'challenges': 'Rain'}
    assert selected['reason_suggestions']['post_evaluation']['reason'] == reports.VERIFIED_REASONS['post_evaluation']
    assert selected['items'][0]['impact_review_date'] == reports.impact_review_date(event)
    review = selected['form_reviews'][f"milestone-{decisions['client_survey'].document['milestone_id']}"]
    assert review['rating'] == '86%' and review['responses'] is None
    assert 'Private Name' not in str(review) and client.get(review['url']).status_code == 200
    extra = selected['supporting_suggestions']
    assert {key: row['value'] for key, row in extra.items()} == {
        'beneficiaries': '15', 'beneficiary_groups': 'Fisherfolks', 'reported_volunteers': '4',
        'survey_summary': 'Individual CSS rating 86% (43/50)'}
    assert not selected['terminal_items']
    with monkeypatch.context() as patch:
        read = reports._terminal_values
        patch.setattr(reports, '_terminal_values', lambda source: dict(read(source), beneficiaries='17'))
        review = client.get(url).json['selected']
        choices = review['evidence_conflicts']['beneficiaries']
        assert [(row['value'], row['source_field']) for row in choices] == [
            ('17', 'terminal_actual_source.beneficiaries'), ('15', 'evidence_source.beneficiaries')]
        assert 'beneficiaries' not in review['supporting_suggestions']
        assert 'beneficiaries' not in review['terminal_actual_suggestion']['values']
        assert review['terminal_actual_suggestion']['values']['services'] == 'Two clinics held'
    decision = decisions['post_evaluation']
    decision.document = dict(decision.document, correction_requested_at='2026-11-13')
    db.session.commit()
    save = f'/hub/reports/{report.id}/results'
    payload = {'actual.beneficiaries': '15', 'evidence_source.beneficiaries': extra['beneficiaries']['source_id']}
    assert client.post(save, data=payload).status_code == 409
    assert client.post(save, data={'actual.beneficiaries': '14'}).status_code == 302
    assert report.actual['beneficiaries'] == '14'


def test_rating_review_flags_ambiguous_rows_and_conflicting_scores(tmp_path):
    path = tmp_path / 'review.docx'
    source = dict(name=path.name, path=path)
    path.write_bytes(word([['Criteria', 'Rating', 'Remarks'], ['', '1', '2', '3', '4', '5', ''],
                           ['A', '', '', '', 'x', '', ''], ['B', '', '', '', '', '', ''],
                           ['C', 'x', 'x', '', '', '', '']]))
    details = {}
    read_results(source, 'post_evaluation', review=details)
    assert details['ratings'] == [4, None, None]
    path.write_bytes(word('Total Score: 41', 'COMPUTED RATING: 90%', 'Total responses: 17', 'Private Name'))
    details = {}
    assert not read_results(source, 'client_survey', review=details)
    assert details == dict(score=41, rating='90%', responses=17)


def test_follow_up_preserves_text_and_groups_included_activities():
    def item(key, title):
        event = SimpleNamespace(title=title, end_date=None, date=datetime(2028, 2, key))
        return SimpleNamespace(activity_id=key, event=event)

    report = SimpleNamespace(items=[item(2, 'Reading'), item(1, 'Garden'), item(3, 'Cleanup')],
                             exclusions=[{'activity_id': 3}])
    expected = 'Repeat. Assess the impact of Garden on 2033-02-01. Assess the impact of Reading on 2033-02-02.'
    assert reports.impact_suggestion(report, 'Repeat') == dict(base='Repeat', value=expected, count=2)
    assert reports.impact_suggestion(report, expected) is None
    assert reports.impact_suggestion(report, 'x' * 1999)['value'] is None


def test_five_year_follow_up_and_retired_evidence(app):
    leap = SimpleNamespace(date=datetime(2028, 2, 25), end_date=datetime(2028, 2, 29))
    assert reports.impact_review_date(leap) == '2033-02-28'
    leap.end_date = None
    assert reports.impact_review_date(leap) == '2033-02-25'
    event = make_event(app)
    db.session.add(ActivityEvidenceDecision(activity_id=event.id, kind='impact_analysis',
        status='required', document={'correction_requested_at': '2026-11-13'}))
    db.session.commit()
    assert not reports.evidence_gaps(event.id)


def test_impact_and_survey_placeholders(tmp_path):
    path = tmp_path / 'form.docx'
    source = dict(name=path.name, path=path)
    path.write_bytes(word('OVERALL IMPACT SUMMARY', '(Include lessons (if any), and benefits.)', 'CONCLUSION'))
    assert not read_results(source, 'impact_analysis')
    path.write_bytes(word('Number of Trained Beneficiaries: 150', 'OVERALL IMPACT SUMMARY',
                          '(State the benefit)', 'Better access to books', 'CONCLUSION', 'Other text'))
    assert not read_results(source, 'impact_analysis')
    path.write_bytes(word('Total Score: ______50_______', 'COMPUTED RATING: _____100%_____'))
    assert not read_results(source, 'client_survey')
    path.write_bytes(word('Total Score: 41', 'COMPUTED RATING: 90%'))
    assert not read_results(source, 'client_survey')
    path.write_bytes(b'broken')
    assert not read_results(source, 'terminal_report')


def test_terminal_docx_upload_still_requires_verification(app):
    event = make_event(app)
    Milestone.query.filter_by(event_id=event.id).delete()
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id).one()
    decision.document = None
    db.session.commit()
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/workspace/activities/{event.id}/documents/upload'

    def upload():
        return client.post(url, data={'category': 'terminal_report', 'evidence_kind': 'terminal_report',
            'first_terminal_document': '1', 'file': (BytesIO(word('Actual Services: Reading')), 'form.docx')},
            headers={'Accept': 'application/json'})

    assert upload().status_code == 200
    assert not decision.document.get('verified_at')
    assert upload().status_code == 409


def test_readable_pdf_tables_and_ambiguous_numbers(tmp_path):
    from reportlab.pdfgen.canvas import Canvas

    path = tmp_path / 'table.pdf'
    pdf = Canvas(str(path), pagesize=(1100, 800))
    pdf.setFont('Courier', 10)
    for y, row in [(750, ['Planned Output', 'Target', 'Actual Accomplishment Results',
                          'Outcome Indicators', 'Means of Verification']),
                   (725, ['Reading', '20', 'Two clinics', 'Better access', 'Roster'])]:
        for column, value in enumerate(row):
            pdf.drawString(20 + column * 210, y, value)
    pdf.drawString(20, 680, 'Actual Number of Beneficiaries: 18')
    pdf.drawString(20, 650, 'Actual Number of Beneficiaries: 22')
    pdf.save()
    source = dict(name=path.name, path=path)
    assert read_results(source, 'terminal_report') == {'services': 'Two clinics', 'outcomes': 'Better access'}
    assert not read_results(source, 'post_evaluation')
