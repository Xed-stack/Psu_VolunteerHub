from io import BytesIO

from tests.test_consolidated_workflow import app, login, make_masterlist, make_proposal


JSON = {'Accept': 'application/json'}


def test_director_proof_and_final_decision_are_separate(app):
    proposal = make_proposal(app, status='endorsed')
    masterlist = make_masterlist(app, [proposal], status='endorsed')
    client = login(app.test_client(), app, 'director')
    endpoint = f'/hub/masterlists/{masterlist.id}'
    detail = f'/api/v1/workspaces/proposals?tab=masterlist&year=2026&record={masterlist.id}'
    values = dict(proposal_id=proposal.id, covered_revision=proposal.version,
                  approving_authority='Director', approval_identifier='REF-20',
                  decision_date='2026-11-20')
    missing = client.post(endpoint + '/approval', data=values, headers=JSON)
    assert missing.status_code == 400 and missing.json['error']
    assert not client.get(detail).json['selected']['masterlist_actions']['confirm']

    values['supporting_document'] = (BytesIO(b'%PDF-1.4 sample'), 'proof.pdf')
    assert client.post(endpoint + '/approval', data=values, headers=JSON).json['saved']
    selected = client.get(detail).json['selected']
    assert selected['status'] == 'Endorsed'
    assert selected['items'][0]['covered']
    assert selected['history'][0]['action'] == 'Recorded approval proof'
    assert client.post(selected['masterlist_actions']['confirm'],
                       data={'confirmation_reference': 'CONF-20'}, headers=JSON).json['saved']
    final = client.get(detail).json['selected']
    assert final['status'] == 'Confirmed'
    assert not final['masterlist_actions']['record_approval']
    assert final['history'][0]['reason'] == 'CONF-20'
    assert client.post(endpoint + '/return', data={'note': 'Too late'}, headers=JSON).status_code == 409


def test_director_return_requires_reason_and_closes_review(app):
    masterlist = make_masterlist(app, [make_proposal(app, status='endorsed')], status='endorsed')
    client = login(app.test_client(), app, 'director')
    endpoint = f'/hub/masterlists/{masterlist.id}/return'
    assert client.post(endpoint, data={'note': '  x  '}, headers=JSON).status_code == 400
    assert client.post(endpoint, data={'note': 'Correct the title.'}, headers=JSON).json['saved']
    assert client.post(endpoint, data={'note': 'Repeat'}, headers=JSON).status_code == 409


def test_return_receipt_survives_refresh_without_exposing_private_draft(app):
    from app.models.simple_hub import ProposalMasterlist

    original = make_masterlist(app, [make_proposal(app, status='endorsed')], status='endorsed')
    director = login(app.test_client(), app, 'director')
    note = 'Check the implementing unit.'
    assert director.post(f'/hub/masterlists/{original.id}/return',
                         data={'note': note}, headers=JSON).json['saved']
    draft = ProposalMasterlist.query.filter_by(replaces_id=original.id).one()
    path = '/api/v1/workspaces/proposals?tab=masterlist&year=2026'
    url = path + f'&record={original.id}'
    response = director.get(url)
    assert response.status_code == 200
    receipt = response.json['selected']
    assert receipt['return_note'] == note and receipt['version'] == original.version
    assert set(receipt) == {'kind', 'id', 'reference', 'version', 'campus', 'status', 'url', 'return_note'}
    listing = director.get(path).json
    assert listing['masterlist_total'] == 0 and listing['rows'] == []
    assert [row['id'] for row in listing['returns']] == [original.id]
    assert director.get(path + f'&record={draft.id}').status_code == 404
    assert director.get(url + '&campus_id=' + str(app.extra['campus_b'])).status_code == 404
    assert director.get(url.replace('2026', '2025')).status_code == 404
    assert director.get(url + '&call_id=999999').status_code == 404
    other = login(app.test_client(), app, 'coordinator_b')
    assert other.get(url).status_code == 404 and not other.get(path).json['returns']
    owner = login(app.test_client(), app, 'coordinator_a')
    assert owner.get(url).json['selected']['revised_id'] == draft.id
