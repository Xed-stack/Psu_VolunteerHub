"""Coordinator Partner Agencies reference layout and MOA-derived states."""
from datetime import date, datetime, timedelta
from urllib.parse import quote

from app.models import db
from app.services.activity_workflow import local_now
from app.models.workspace import PartnerAgency, PartnerAgreement
from tests.test_app import app, client
from tests.test_workspace_overhaul import actors, sign_in, docx
from tests.test_partner_journey import records


def _agreement(agency_id, reference, start, end):
    from werkzeug.datastructures import FileStorage
    from app.services.activity_workflow import save_document
    document, _ = save_document(FileStorage(docx(), filename='signed.docx'))
    agreement = PartnerAgreement(agency_id=agency_id, reference=reference,
                                 valid_from=start, valid_until=end, document=document)
    db.session.add(agreement)
    return agreement


def test_partners_reference_layout_and_moa_statuses(app, client, actors, records, monkeypatch):
    now = datetime(2026, 12, 20)
    monkeypatch.setattr('app.routes.workspace.local_now', lambda: now)
    monkeypatch.setattr('app.routes.api_v1_staff.local_now', lambda: now)
    today = now.date()
    active = PartnerAgency(name='Active Partner Agency', contact_name='Active Contact',
                           campus_id=1, email='active@example.org', phone='0917')
    none = PartnerAgency(name='Unassigned Partner Agency', contact_name='Unassigned Contact',
                         campus_id=1, email='none@example.org')
    db.session.add_all([active, none])
    db.session.flush()
    _agreement(active.id, 'MOA-CURRENT', today - timedelta(days=2), today + timedelta(days=5))
    db.session.commit()
    sign_in(client, actors)

    api = '/api/v1/workspaces/staff/partners'
    data = client.get(api + '?moa_status=active').get_json()
    assert data['summary'] == {'total': 3, 'active': 1, 'pending': 2}
    assert [row['id'] for row in data['agencies']] == [active.id]
    assert data['agencies'][0]['active_reference'] == 'MOA-CURRENT'
    assert client.get(api, query_string={'record': records[1]}).status_code == 404
    body = client.get('/workspace/partners?activity_context=create').get_data(as_text=True)
    assert 'partners-reference' in body and 'Quick Summary:' in body
    assert 'All MOA Statuses' in body and 'Apply Filters' in body
    assert 'Campus directory' in body and 'Agency Name (A–Z)' in body
    assert 'Active Valid' in body and 'Upcoming MOA' in body and 'No MOA on file' in body
    assert 'MOA-CURRENT' in body and 'View Agency' in body
    assert 'Total Agencies' in body and 'Pending / Unassigned' in body
    assert 'Other campus' not in body

    only_active = client.get('/workspace/partners?activity_context=create&moa_status=active').get_data(as_text=True)
    assert 'Active Partner Agency' in only_active and 'Unassigned Partner Agency' not in only_active
    only_none = client.get('/workspace/partners?activity_context=create&moa_status=none').get_data(as_text=True)
    assert 'Unassigned Partner Agency' in only_none and 'Active Partner Agency' not in only_none
    assert client.get('/workspace/partners?activity_context=create&moa_status=invalid').status_code == 400

    by_email = client.get('/workspace/partners?activity_context=create&q=active%40example.org').get_data(as_text=True)
    assert 'Active Partner Agency' in by_email
    context = client.get('/workspace/partners?activity_context=create').get_data(as_text=True)
    assert 'Back to Activity Draft' in context and 'name="activity_context" value="create"' in context


def test_agreement_form_reference_layout(client, actors, records):
    agency_id = records[0]
    sign_in(client, actors)
    body = client.get(f'/workspace/partners/{agency_id}/agreements/new').get_data(as_text=True)
    assert 'agreement-form-reference' in body and 'Back to Agency' in body
    assert 'Required fields are marked' in body and 'Agreement Reference' in body
    year = local_now().year
    assert f'e.g., MOA-{year}-LG-001 or CHED-PSU-{year}-08' in body
    assert 'Validity Dates' in body and 'Activities must fall completely' in body
    assert 'Agreement Document' in body and 'PDF or DOCX, up to 10 MB' in body
    assert 'Save Agreement' in body and 'Cancel' in body
    for name in ('reference', 'valid_from', 'valid_until', 'document', '_draft_key'):
        assert f'name="{name}"' in body
    assert 'data-draft-key=' in body and 'moa-date-picker.js' in body

    invalid = client.post(f'/workspace/partners/{agency_id}/agreements/new',
                          data=dict(reference='Authored reference', valid_from='2027-12-31',
                                    valid_until='2027-01-01'))
    body = invalid.get_data(as_text=True)
    assert invalid.status_code == 200 and 'data-form-errors' in body
    assert 'value="Authored reference"' in body and 'value="2027-12-31"' in body


def test_partner_detail_reference_layout(client, actors, records, monkeypatch):
    monkeypatch.setattr('app.routes.workspace.local_now', lambda: datetime(2026, 12, 20))
    agency_id = records[0]
    sign_in(client, actors)
    destination = quote('/workspace/partners?q=%25_&page=2', safe='')
    response = client.get(f'/workspace/partners/{agency_id}?activity_context=create&return_to={destination}')
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'agency-reference' in body and 'agency-reference__hero' in body
    assert 'Back to Agencies' in body and 'Add MOA' in body and 'Edit Agency Details' in body
    assert 'Contact Details' in body and 'Authorized Agency Liaison' in body
    assert 'Campus: Lingayen Campus' in body and 'Agency record in campus directory' in body
    assert 'Upcoming MOA' in body and 'MOA-BOUNDARY' in body
    assert 'name="document"' not in body
    assert '/workspace/partners?q=%25_&amp;page=2' in body
