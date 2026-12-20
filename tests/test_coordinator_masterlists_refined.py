from tests.test_consolidated_workflow import app, login, make_proposal
from app.models import db
from app.models.simple_hub import ProposalMasterlist, ProposalMasterlistItem

JSON = {'Accept': 'application/json'}


def create_draft(client, proposals, call_id):
    response = client.post('/hub/masterlists', data={'call_id': call_id,
        'proposal_id': [row.id for row in proposals]}, headers=JSON)
    assert response.status_code == 200, response.data
    return db.session.get(ProposalMasterlist, response.json['record'])


def detail(client, identity):
    response = client.get(f'/api/v1/workspaces/proposals?tab=masterlist&year=2026&record={identity}')
    assert response.status_code == 200, response.data
    return response.json['selected']


def test_active_revision_is_reserved_for_one_masterlist(app):
    a, b = [make_proposal(app, status='accepted', receipt=f'reserved-{i}') for i in range(2)]
    client = login(app.test_client(), app, 'coordinator_a')
    call = app.extra['call_id']
    first = create_draft(client, [a], call)
    second = create_draft(client, [b], call)
    assert client.post('/hub/masterlists', data={'call_id': call, 'proposal_id': a.id}, headers=JSON).status_code == 409
    assert client.post(f'/hub/masterlists/{second.id}/items', data={'proposal_id': [a.id, b.id]}, headers=JSON).status_code == 409
    assert client.post(f'/hub/proposals/{a.id}/include', headers=JSON).json['masterlist_id'] == first.id
    assert {row['id'] for row in detail(client, second.id)['membership_options']} == {b.id}
    assert client.post(f'/hub/masterlists/{first.id}/endorse', headers=JSON).status_code == 200
    db.session.add(ProposalMasterlistItem(masterlist_id=second.id, proposal_id=a.id, proposal_version=a.version))
    db.session.commit()
    assert not detail(client, second.id)['readiness']['can_endorse']
    assert client.post(f'/hub/masterlists/{second.id}/endorse', headers=JSON).status_code == 409
    second.status = 'endorsed'
    db.session.commit()
    director = login(app.test_client(), app, 'director')
    blocked = director.post(f'/hub/masterlists/{second.id}/confirm', headers=JSON,
                            data={'confirmation_reference': 'Duplicate'})
    assert blocked.status_code == 409 and 'another active masterlist' in blocked.json['error']
    first.status = 'confirmed'
    db.session.commit()
    assert director.post(f'/hub/masterlists/{second.id}/return', data={'note': 'Remove overlap'}).status_code == 302
    revised = ProposalMasterlist.query.filter_by(replaces_id=second.id).one()
    assert [item.proposal_id for item in revised.items] == [b.id]
    assert a.status == 'confirmed' and first.status == 'confirmed'


def test_membership_save_and_endorsement_use_saved_eligible_revisions(app):
    proposals = [make_proposal(app, status='accepted', receipt=f'eligible-{i}') for i in range(2)]
    client = login(app.test_client(), app, 'coordinator_a')
    draft = create_draft(client, proposals[:1], app.extra['call_id'])
    selected = detail(client, draft.id)
    assert selected['readiness']['can_endorse']
    assert selected['unit_coverage'] == '1 / 1 units verified'
    assert selected['updated_by'] == 'coordinator_a'
    assert selected['history'][0]['actor_label'] == 'coordinator_a'
    assert all(row.get('document_url') for row in selected['membership_options'])
    save = f'/hub/masterlists/{draft.id}/items'
    assert client.post(save, data={}, headers=JSON).status_code == 400
    assert len(draft.items) == 1
    assert client.post(save, data={'proposal_id': [row.id for row in proposals],
        'expected_membership': f'{proposals[0].id}:1'}, headers=JSON).status_code == 200
    endorse = f'/hub/masterlists/{draft.id}/endorse'
    stale = client.post(endorse, data={'expected_membership': f'{proposals[0].id}:1'}, headers=JSON)
    assert stale.status_code == 409 and draft.status == 'draft'
    snapshot = ','.join(sorted(f'{row.id}:1' for row in proposals))
    saved = client.post(endorse, data={'expected_membership': snapshot}, headers=JSON)
    assert saved.status_code == 200 and saved.json['message'] == 'Masterlist endorsed to Director.'
    assert client.post(save, data={'proposal_id': [proposals[0].id]}, headers=JSON).status_code == 409


def test_returned_version_stays_frozen_and_revised_response_is_required(app):
    proposal = make_proposal(app, status='accepted', receipt='returned-flow')
    client = login(app.test_client(), app, 'coordinator_a')
    original = create_draft(client, [proposal], app.extra['call_id'])
    assert client.post(f'/hub/masterlists/{original.id}/endorse', headers=JSON).status_code == 200
    director = login(app.test_client(), app, 'director')
    assert director.post(f'/hub/masterlists/{original.id}/return', data={'note': 'Clarify the included revision'}).status_code == 302
    revised = ProposalMasterlist.query.filter_by(replaces_id=original.id).one()
    client = login(app.test_client(), app, 'coordinator_a')
    frozen = detail(client, original.id)
    assert frozen['status'] == 'Returned' and frozen['revised_id'] == revised.id
    assert frozen['masterlist_actions']['items'] is None
    current = detail(client, revised.id)
    assert current['previous_id'] == original.id and current['requires_correction_response']
    assert current['previous_return_note'] == 'Clarify the included revision'
    endpoint = f'/hub/masterlists/{revised.id}/endorse'
    assert client.post(endpoint, data={'correction_response': 'x'}, headers=JSON).status_code == 400
    response = client.post(endpoint, data={'correction_response': 'Confirmed the exact revision and corrected the summary.'}, headers=JSON)
    assert response.status_code == 200 and 're-endorsed' in response.json['message']
    assert original.status == 'returned' and original.version == 1 and len(original.items) == 1


def test_frozen_membership_and_pdf_do_not_use_current_eligible_pool(app):
    old = make_proposal(app, status='accepted', receipt='versioned', reference='DP-FROZEN', version=1)
    client = login(app.test_client(), app, 'coordinator_a')
    original = create_draft(client, [old], app.extra['call_id'])
    assert client.post(f'/hub/masterlists/{original.id}/endorse', headers=JSON).status_code == 200
    latest = make_proposal(app, status='accepted', receipt='versioned', reference='DP-FROZEN', version=2, replaces_id=old.id)
    frozen = detail(client, original.id)
    assert frozen['items'][0]['proposal_id'] == old.id and frozen['items'][0]['version'] == 1
    assert frozen['items'][0]['document']['view_url']
    assert any(row['id'] == old.id for row in frozen['blocked_proposals'])
    assert any(row['id'] == latest.id for row in frozen['membership_options'])
    other = login(app.test_client(), app, 'coordinator_b')
    assert other.get(f'/api/v1/workspaces/proposals?tab=masterlist&year=2026&record={original.id}').status_code == 404


def test_superseded_draft_blocks_endorsement_and_points_to_current_submission(app):
    old = make_proposal(app, status='accepted', receipt='stale', reference='DP-STALE')
    client = login(app.test_client(), app, 'coordinator_a')
    draft = create_draft(client, [old], app.extra['call_id'])
    newer = make_proposal(app, status='submitted', receipt='stale', reference='DP-STALE', version=2, replaces_id=old.id)
    selected = detail(client, draft.id)
    assert not selected['readiness']['can_endorse']
    blocked = next(row for row in selected['blocked_proposals'] if row['id'] == old.id)
    assert f'record={newer.id}' in blocked['url']
    assert client.post(f'/hub/masterlists/{draft.id}/endorse', headers=JSON).status_code == 409
    assert draft.status == 'draft'


def test_negative_findings_cannot_pass_acceptance_or_endorsement(app):
    proposal = make_proposal(app, receipt='negative')
    client = login(app.test_client(), app, 'coordinator_a')
    url = f'/hub/proposals/{proposal.id}/accept'
    for key in ('campus_owned', 'complete', 'aligned'):
        findings = dict(finding_campus_owned='yes', finding_complete='yes', finding_aligned='yes')
        findings['finding_' + key] = 'no'
        for path in (url, url + '?include_in=new'):
            assert client.post(path, data=findings, headers=JSON).status_code == 400
    assert proposal.status == 'submitted' and not ProposalMasterlist.query.count()
    assert client.post(url).status_code == 302
    draft = create_draft(client, [proposal], proposal.call_id)
    proposal.review_findings = {'complete': False}
    db.session.commit()
    assert not detail(client, draft.id)['readiness']['can_endorse']
    assert client.post(f'/hub/masterlists/{draft.id}/endorse', headers=JSON).status_code == 409


def test_multiple_drafts_require_destination_and_creation_is_atomic(app):
    a, b, c = [make_proposal(app, status='accepted', receipt=f'choice-{i}') for i in range(3)]
    pending = make_proposal(app, receipt='pending')
    client = login(app.test_client(), app, 'coordinator_a')
    for invalid in (pending.id, 'invalid', a.id):
        response = client.post('/hub/masterlists', data={
            'call_id': a.call_id, 'proposal_id': [a.id, invalid]}, headers=JSON)
        assert response.status_code == 400 and not ProposalMasterlist.query.count()
    first = create_draft(client, [a], a.call_id)
    second = create_draft(client, [b], b.call_id)
    data = client.get(f'/api/v1/workspaces/proposals?tab=submissions&year=2026&record={c.id}').json
    choices = data['selected']['draft_choices']
    assert [row['id'] for row in choices] == [first.id, second.id]
    assert next(row for row in data['rows'] if row['id'] == c.id)['draft_choices'] == choices
    url = data['selected']['include_action']
    for payload in ({}, {'draft_id': 'new'}, {'draft_id': ''}, {'draft_id': '99999'}):
        assert client.post(url, data=payload, headers=JSON).status_code == 409
    assert ProposalMasterlistItem.query.count() == 2
    assert client.post(url, data={'draft_id': first.id}, headers=JSON).json['masterlist_id'] == first.id
    assert {item.proposal_id for item in first.items} == {a.id, c.id}
    assert [item.proposal_id for item in second.items] == [b.id]


def test_stale_save_and_release_from_revised_list(app):
    a, b = [make_proposal(app, status='accepted', receipt=f'release-{i}') for i in range(2)]
    client = login(app.test_client(), app, 'coordinator_a')
    original = create_draft(client, [a], a.call_id)
    path = f'/hub/masterlists/{original.id}'
    assert client.post(f'/hub/proposals/{b.id}/include').status_code == 302
    for stale in ({}, {'expected_membership': f'{a.id}:1'}):
        result = client.post(path + '/items', data=dict(stale, proposal_id=a.id), headers=JSON)
        assert result.status_code == 409
    assert client.post(path + '/endorse').status_code == 302
    director = login(app.test_client(), app, 'director')
    assert director.post(path + '/return', data={'note': 'Split the list'}).status_code == 302
    revised = ProposalMasterlist.query.filter_by(replaces_id=original.id).one()
    client = login(client, app, 'coordinator_a')
    saved = client.post(f'/hub/masterlists/{revised.id}/items', data={
        'proposal_id': a.id, 'expected_membership': f'{a.id}:1,{b.id}:1'})
    assert saved.status_code == 302
    db.session.expire_all()
    assert b.status == 'accepted' and a.status == 'endorsed'
    assert len(original.items) == 2 and len(revised.items) == 1
    assert create_draft(client, [b], b.call_id).id != revised.id


def test_director_sees_each_published_list_and_distinct_units(app):
    a, b, c, d = [make_proposal(app, status='accepted', receipt=f'counts-{i}') for i in range(4)]
    client = login(app.test_client(), app, 'coordinator_a')
    first, second, private = [create_draft(client, group, a.call_id) for group in ([a, b], [c], [d])]
    for batch in [first, second]:
        assert client.post(f'/hub/masterlists/{batch.id}/endorse').status_code == 302
    director = login(app.test_client(), app, 'director')
    query = '/api/v1/workspaces/proposals?year=2026&tab='
    data = director.get(query + 'call&record=' + str(app.extra['memo_id'])).json
    assert data['masterlist_total'] == 2 and data['masterlist_counts']['draft'] == 0
    assert data['submission_total'] == data['selected']['submission_summary']['total'] == 3
    coverage = {row['reference']: row for row in data['rows'][0]['coverage']}
    assert set(coverage) == {first.reference, second.reference}
    assert coverage[first.reference]['units_verified'] == coverage[first.reference]['units_total'] == 1
    assert coverage[first.reference]['revisions'] == 2
    assert director.post(f'/hub/masterlists/{first.id}/return', data={'note': 'Correct list'}).status_code == 302
    for tab in ('call', 'submissions', 'masterlist'):
        data = director.get(query + tab).json
        assert data['submission_total'] == data['masterlist_total'] == 1
