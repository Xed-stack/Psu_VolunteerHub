"""Full two-campus end-to-end verification of the consolidated Simple Hub.

Every check uses create_app('testing') with in-memory SQLite and a disposable
upload folder. No running server, configured database, migration, seeding of a
real database, or write outside pytest's tmp_path is involved.
"""
from tests.html_helpers import review_version
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.notification import Notification
from app.models.user import User
from app.models.workspace import FormDraft
from app.models.simple_hub import (ActivityEvidenceDecision, ApprovalDocument, ApprovalRecord,
                                   CallMemorandum, ConsolidatedReport, DepartmentProposal,
                                   EvidenceTemplate, HubActivityCategory, HubActivityLink,
                                   HubReport, HubReportItem, ImplementingUnit, OvpreiReceipt,
                                   ProposalCall, ProposalMasterlist, ProposalUnitReview,
                                   ReportExport, ReportingDeadline, UniversityCalendar,
                                   WorkflowAction)
from app.services import hub_analytics, hub_calendar, hub_categories, hub_documents as docs
from app.services import hub_reports as reports
from app.services import hub_tracking as tracking
from app.services.activity_workflow import local_now
from tests.html_helpers import parse_html

from tests.hub_test_helpers import (YEAR, pdf, login, anon, data_for, make_activity,
                                    complete_event)


def correction_deadline():
    return min(local_now().date() + timedelta(days=5), date(YEAR, 12, 31)).isoformat()


def past_event(hub, days=20):
    start = local_now() - timedelta(days=days)
    return start, start + timedelta(days=1)


@pytest.mark.parametrize('reviewed', [False, True])
def test_reuse_attached_proposal_as_activity_evidence(hub, reviewed):
    with hub.app_context():
        event = Event(title='Evidence reuse', description='Test activity', date=local_now(),
            end_date=local_now() + timedelta(hours=1), slots=10, category='Community',
            campus_id=hub.extra['campuses']['Lingayen'].id, lifecycle_status='approved',
            created_by_id=hub.extra['users']['coordinator_l'],
            proposal_document=dict(path='plan.pdf', name='plan.pdf'))
        db.session.add(event)
        db.session.commit()
        folder = Path(hub.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
        folder.mkdir(exist_ok=True)
        (folder / 'plan.pdf').write_bytes(b'%PDF-1.4 example')
        db.session.add(ActivityEvidenceDecision(activity_id=event.id, kind='proposal',
            status='not_applicable', reason='A proposal was not required for the original scope.'))
        db.session.commit()
        client = login(hub.test_client(), hub, 'coordinator_l')
        url = f'/workspace/activities/{event.id}/documents/upload'
        data = dict(reuse_proposal='1', category='proposal', evidence_kind='proposal')
        assert client.post(url, data=dict(data, category='terminal_report')).status_code == 400
        if reviewed:
            from app.services.hub_activity import proposal_attachment_key
            data.update(verify_proposal='1', proposal_key=proposal_attachment_key(event))
            assert client.post(url, data=data).status_code == 409
            decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind='proposal').one()
            decision.status = 'required'
            decision.reason = None
            db.session.commit()
            assert client.post(url, data=dict(data, proposal_key='stale')).status_code == 409
        assert client.post(url, data=data).status_code == 302
        decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind='proposal').one()
        assert decision.status == 'required' and decision.reason is None
        assert bool(decision.document.get('verified_at')) == reviewed
        if reviewed:
            assert decision.document['verified_by_id'] == hub.extra['users']['coordinator_l']
            assert client.post(url, data=data).status_code == 409
            assert Milestone.query.filter_by(event_id=event.id, category='proposal').count() == 1
        row = db.session.get(Milestone, decision.document['milestone_id'])
        assert (folder.parent / row.upload_path).read_bytes() == (folder / 'plan.pdf').read_bytes()


def test_returned_evidence_requires_verified_replacement_even_after_end(hub):
    with hub.app_context():
        event = Event(title='Correction', description='Activity', date=local_now() - timedelta(hours=2),
            end_date=local_now() + timedelta(hours=1), slots=10, category='Community',
            campus_id=hub.extra['campuses']['Lingayen'].id, lifecycle_status='approved',
            created_by_id=hub.extra['users']['coordinator_l'])
        db.session.add(event)
        db.session.commit()
        base = f'/workspace/activities/{event.id}/documents/'
        kind = 'terminal_report'
        original_reason = 'The terminal report documents delivery of the activity.'
        db.session.add(ActivityEvidenceDecision(activity_id=event.id, kind=kind,
            status='required', reason=original_reason))
        db.session.commit()
        client = login(hub.test_client(), hub, 'coordinator_l')
        def upload(name):
            return client.post(base + 'upload', data=dict(category=kind, evidence_kind=kind, file=pdf(name)))
        assert upload('original.pdf').status_code == 302
        decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind=kind).one()
        assert decision.reason == original_reason
        old = dict(kind=kind, milestone_id=decision.document['milestone_id'])
        director = login(hub.test_client(), hub, 'director')
        assert director.post(base + 'request-correction', data=dict(old, reason='Missing appendix')).status_code == 302
        assert director.post(base + 'request-correction', data=dict(old, reason='Duplicate')).status_code == 409
        notices = Notification.query.filter_by(title='Evidence correction requested', related_event_id=event.id).all()
        recipients = User.query.filter_by(role='coordinator', campus_id=event.campus_id).all()
        assert sorted(note.user_id for note in notices) == sorted(user.id for user in recipients)
        from app.services.coordinator_home import overview
        with hub.test_request_context():
            tasks = overview(event.campus_id, event.date.year, None)['queue']
            task = next(row for row in tasks if row['title'] == event.title)
            assert task['label'] == 'Replace file' and 'evidence=terminal_report' in task['url']
        assert reports.evidence_gaps(event.id)
        client = login(client, hub, 'coordinator_l')
        assert client.post(base + 'verify', data=old).status_code == 409
        event.end_date = local_now() - timedelta(minutes=5)
        db.session.commit()
        assert upload('replacement.pdf').status_code == 302
        assert decision.reason == original_reason
        notice = Notification.query.filter_by(title='Replacement evidence uploaded', related_event_id=event.id).one()
        assert notice.user_id == hub.extra['users']['director']
        from app.services.director_home import replacement_updates
        def updates():
            with hub.test_request_context():
                return list(replacement_updates(notice.user_id, event.campus_id, event.date.year, 0))
        assert 'evidence=terminal_report' in updates()[0]['url']
        assert reports.evidence_gaps(event.id)
        assert client.post(base + 'verify', data=old).status_code == 409
        current = dict(kind=kind, milestone_id=decision.document['milestone_id'])
        assert client.post(base + 'verify', data=current).status_code == 302
        assert decision.reason == original_reason
        assert not reports.evidence_gaps(event.id)
        assert updates() == []
        assert upload('extra.pdf').status_code == 409


def test_document_verification_is_bound_to_current_upload(hub):
    with hub.app_context():
        event = Event(title='Evidence review', description='Test activity',
                      date=local_now(), end_date=local_now() + timedelta(hours=1),
                      slots=10, category='Community',
                      campus_id=hub.extra['campuses']['Lingayen'].id,
                      lifecycle_status='approved',
                      created_by_id=hub.extra['users']['coordinator_l'])
        db.session.add(event)
        db.session.flush()
        old = Milestone(event_id=event.id, filename='old.pdf',
                        upload_path='milestones/old.pdf', category='proposal',
                        uploaded_by_id=hub.extra['users']['coordinator_l'])
        current = Milestone(event_id=event.id, filename='current.pdf',
                            upload_path='milestones/current.pdf', category='proposal',
                            uploaded_by_id=hub.extra['users']['coordinator_l'])
        db.session.add_all([old, current])
        db.session.flush()
        decision = ActivityEvidenceDecision(activity_id=event.id, kind='proposal',
            status='required', document={'name': 'current.pdf', 'milestone_id': current.id})
        db.session.add(decision)
        db.session.commit()
        folder = Path(hub.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
        folder.mkdir()
        (folder / 'current.pdf').write_bytes(b'%PDF-1.4 test')

        coordinator = login(hub.test_client(), hub, 'coordinator_l')
        url = f'/workspace/activities/{event.id}/documents/verify'
        assert coordinator.post(url, data={'kind': 'proposal', 'milestone_id': old.id}).status_code == 409
        assert decision.document.get('verified_at') is None
        assert login(hub.test_client(), hub, 'coordinator_u').post(
            url, data={'kind': 'proposal', 'milestone_id': current.id}).status_code == 404
        coordinator = login(coordinator, hub, 'coordinator_l')
        assert coordinator.post(url, data={'kind': 'proposal', 'milestone_id': current.id}).status_code == 302
        assert decision.document['verified_by_id'] == hub.extra['users']['coordinator_l']
        assert decision.document['milestone_id'] == current.id
        assert decision.document['verified_at']


def create_published_call(app):
    director = login(app.test_client(), app, 'director')
    created = director.post('/hub/calls/new', data={
        'title': f'{YEAR} annual call', 'year': str(YEAR),
        'university_target': '12',
        'planning_reference_id': 'EA-2026-01'})
    assert created.status_code == 302, created.get_data(as_text=True)[:400]
    memo = CallMemorandum.query.filter_by(year=YEAR).first()
    assert memo is not None and memo.planning_reference == 'Extension Agenda'
    assert memo.planning_reference_id == 'EA-2026-01' and memo.planning_verified is False
    assert memo.university_target == 12
    assert memo.status == 'released'
    assert len(memo.target_campuses) == Campus.query.count() == 9
    assert memo.document == {}
    for key in ('coordinator_l', 'coordinator_u'):
        assert Notification.query.filter_by(user_id=app.extra['users'][key],
            title='Annual call published').count() == 1
    call_view = director.get(f'/hub/calls/{memo.id}', follow_redirects=True)
    assert call_view.status_code == 200
    selected = director.get(f'/api/v1/workspaces/proposals?tab=call&year={YEAR}&record={memo.id}').json['selected']
    assert selected['planning_reference_identifier'] == 'EA-2026-01'
    assert not selected['planning_verified']
    assert selected['status_label'] == 'Published'
    return memo


def test_coordinators_see_published_university_call_for_every_campus(hub):
    with hub.app_context():
        memo = create_published_call(hub)
        published_calls = ProposalCall.query.filter_by(memorandum_id=memo.id).all()
        assert len(published_calls) == 9
        assert all(row.public_token and not row.is_open for row in published_calls)
        memo.target_campuses = [hub.extra['campuses']['Lingayen'].id]
        db.session.commit()

        coordinator = login(hub.test_client(), hub, 'coordinator_u')
        campus_call = ProposalCall.query.filter_by(
            memorandum_id=memo.id, campus_id=hub.extra['campuses']['Urdaneta'].id).one()
        public_url = f'/public/proposals/{campus_call.public_token}'
        response = coordinator.get(f'/api/v1/workspaces/proposals?tab=call&year={YEAR}')
        assert response.status_code == 200
        call = next(row for row in response.json['rows'] if row['id'] == memo.id)
        assert call['title'] == memo.title
        assert call['status_label'] == 'Published'
        assert call['university_target'] == memo.university_target
        assert call['call_actions']['open']
        assert call['call_actions']['public'] == public_url

        db.session.delete(campus_call)
        db.session.commit()
        missing = coordinator.get(f'/api/v1/workspaces/proposals?tab=call&year={YEAR}')
        initialize = next(row for row in missing.json['rows'] if row['id'] == memo.id)['call_actions']['initialize']
        assert coordinator.post(initialize).status_code == 302
        restored = ProposalCall.query.filter_by(
            memorandum_id=memo.id, campus_id=hub.extra['campuses']['Urdaneta'].id).one()
        assert coordinator.post(initialize).status_code == 302
        assert ProposalCall.query.filter_by(memorandum_id=memo.id,
            campus_id=restored.campus_id).count() == 1
        public_url = f'/public/proposals/{restored.public_token}'

        selected = coordinator.get(
            f'/api/v1/workspaces/proposals?tab=call&year={YEAR}&record={memo.id}')
        assert selected.status_code == 200
        assert selected.json['selected']['status_label'] == 'Published'
        assert coordinator.get(f'/hub/calls/{memo.id}/open').status_code == 200
        invalid = coordinator.post(f'/hub/calls/{memo.id}/open', data={
            'close_in_days': '0', 'campus_commitment': '7'},
            headers={'Accept': 'application/json'})
        assert invalid.status_code == 400
        missing = coordinator.post(f'/hub/calls/{memo.id}/open', data={
            'close_in_days': '10', 'campus_commitment': '7'}, headers={'Accept': 'application/json'})
        assert missing.status_code == 400 and 'memo_confirmed' in missing.json['errors']
        now = datetime.utcnow()
        opened = coordinator.post(f'/hub/calls/{memo.id}/open', data={
            'close_in_days': '10', 'memo_confirmed': '1', 'campus_memorandum': pdf('campus.pdf'),
            'campus_commitment': '7'})
        assert opened.status_code == 302
        campus_call = ProposalCall.query.filter_by(
            memorandum_id=memo.id, campus_id=hub.extra['campuses']['Urdaneta'].id).one()
        assert campus_call.is_open and campus_call.campus_commitment == 7
        assert campus_call.received_memorandum and campus_call.campus_memorandum['name'] == 'campus.pdf'
        assert now <= campus_call.opens_at <= datetime.utcnow()
        assert campus_call.deadline_at - campus_call.opens_at == timedelta(days=10)
        same_deadline = campus_call.deadline_at
        assert coordinator.post(f'/hub/calls/{memo.id}/open', data={
            'campus_commitment': '8'}).status_code == 302
        assert campus_call.deadline_at == same_deadline
        refreshed = coordinator.get(f'/api/v1/workspaces/proposals?tab=call&year={YEAR}')
        refreshed_call = next(row for row in refreshed.json['rows'] if row['id'] == memo.id)
        assert refreshed_call['periods'][0]['commitment'] == 8
        assert refreshed_call['call_actions']['public'] == public_url
        assert coordinator.post(f'/hub/calls/{memo.id}/close').status_code == 302
        closed = coordinator.get(f'/api/v1/workspaces/proposals?tab=call&year={YEAR}')
        closed_call = next(row for row in closed.json['rows'] if row['id'] == memo.id)
        assert closed_call['call_actions']['public'] == public_url


def open_calls(app, memo):
    result = {}
    for key in ('coordinator_l', 'coordinator_u'):
        client = login(app.test_client(), app, key)
        response = client.post(f'/hub/calls/{memo.id}/open', data={
            'memo_confirmed': '1',
            'opens_at': (datetime.utcnow() - timedelta(hours=1)).isoformat(timespec='minutes'),
            'deadline_at': (datetime.utcnow() + timedelta(days=10)).isoformat(timespec='minutes')})
        assert response.status_code == 302, response.get_data(as_text=True)[:400]
        campus_id = app.extra['users'][key] and db.session.get(
            User, app.extra['users'][key]).campus_id
        call = ProposalCall.query.filter_by(memorandum_id=memo.id, campus_id=campus_id).first()
        assert call is not None and call.is_open and call.public_token
        assert call.deadline_at > call.opens_at
        form = anon(app).get(f'/public/proposals/{call.public_token}')
        body = form.get_data(as_text=True)
        assert form.status_code == 200
        assert 'Campus:' in body and 'Planning year:' in body
        assert '<input name="campus"' not in body and '<input name="year"' not in body
        result[key] = call
    return result


def public_submit(app, call, title, **extra):
    client = anon(app)
    extra.setdefault('raw_unit_name', extra.get('department_name', 'New Extension Unit'))
    response = client.post(f'/public/proposals/{call.public_token}',
                           data=data_for(title=title, **extra),
                           content_type='multipart/form-data')
    assert response.status_code == 200, response.get_data(as_text=True)[:400]
    assert 'Submission Received' in response.get_data(as_text=True)
    proposal = DepartmentProposal.query.filter_by(call_id=call.id,
                                                   department_name=extra.get(
                                                       'department_name', 'New Extension Unit')
                                                   ).order_by(DepartmentProposal.id.desc()).first()
    assert proposal is not None
    assert proposal.campus_id == call.campus_id
    assert proposal.title == title
    assert proposal.unit_verified is False
    status = client.get(f'/public/proposals/status/{proposal.receipt_token}')
    assert status.status_code == 200 and 'Version 1' in status.get_data(as_text=True)
    return proposal


def test_public_submission_retries_keep_one_private_receipt(hub):
    with hub.app_context():
        call = open_calls(hub, create_published_call(hub))['coordinator_l']
        client = anon(hub)
        url = f'/public/proposals/{call.public_token}'
        assert client.get(url).status_code == 200
        for _ in range(2):
            response = client.post(url, data=data_for(title='One outreach', raw_unit_name='Extension'))
            proposal = DepartmentProposal.query.filter_by(call_id=call.id).one()
            assert response.status_code == 200 and proposal.receipt_token in response.text
            assert WorkflowAction.query.filter_by(reference=proposal.reference).count() == 1
        other = anon(hub).post(url, data=data_for(title='One outreach', raw_unit_name='Extension'))
        assert other.status_code == 409 and proposal.receipt_token not in other.text
        assert client.post(url, data=data_for(title='Another outreach', raw_unit_name='Extension')).status_code == 200
        assert DepartmentProposal.query.filter_by(call_id=call.id).count() == 2


def test_full_two_campus_journey(hub):
    """Steps 1-9: Director call through consolidated, exported and OVPREI-reported results."""
    with hub.app_context():
        # 1. Director call, unconfigured planning reference, university target.
        memo = create_published_call(hub)
        calls = open_calls(hub, memo)

        # 2. Public department submissions, one per campus, no account needed.
        lingayen = public_submit(hub, calls['coordinator_l'], 'Lingayen health outreach')
        urdaneta = public_submit(hub, calls['coordinator_u'], 'Urdaneta volunteerism project',
                                 department_name='Urdaneta Extension Office')
        to_return = public_submit(hub, calls['coordinator_l'], 'Lingayen revision case',
                                  department_name='Budget Office')
        to_reject = public_submit(hub, calls['coordinator_l'], 'Lingayen out-of-scope case',
                                  department_name='External Office')
        assert ImplementingUnit.query.count() == 1
        assert lingayen.uncatalogued is True and urdaneta.uncatalogued is True

        # 3. Coordinator decisions: findings, accept, return/revise, reject.
        coord_l = login(hub.test_client(), hub, 'coordinator_l')
        missing_pdf_choice = coord_l.post(f'/hub/proposals/{to_return.id}/return', data={
            'note': 'Fix the budget section', 'return_deadline': correction_deadline()})
        assert missing_pdf_choice.status_code == 400
        review = coord_l.get(f'/hub/proposals/{to_return.id}', follow_redirects=True)
        assert review.status_code == 200
        selection = coord_l.get(f'/api/v1/workspaces/proposals?tab=submissions&year={YEAR}'
                                f'&record={to_return.id}').json['selected']
        assert 'findings' in selection['review']
        blocked = coord_l.post(f'/hub/proposals/{lingayen.id}/accept', data={
            'finding_campus_owned': 'yes', 'finding_complete': 'no', 'finding_aligned': 'yes',
            'finding_notes': 'Uncatalogued unit remains unverified'})
        assert blocked.status_code == 400 and lingayen.status == 'submitted'
        accepted = coord_l.post(f'/hub/proposals/{lingayen.id}/accept', data={
            'finding_campus_owned': 'yes', 'finding_complete': 'yes', 'finding_aligned': 'yes',
            'finding_notes': 'Verified unit and completed review'})
        assert accepted.status_code == 302 and lingayen.status == 'accepted'
        assert not lingayen.uncatalogued and lingayen.unit_verified
        review_row = ProposalUnitReview.query.filter_by(proposal_id=lingayen.id).first()
        assert review_row.verified_unit_id == lingayen.unit_id and not review_row.uncatalogued_unverified
        returned = coord_l.post(f'/hub/proposals/{to_return.id}/return', data={
            'note': 'Fix the budget; no new PDF is needed.', 'needs_new_pdf': 'no',
            'return_deadline': correction_deadline(),
            'finding_campus_owned': 'yes', 'finding_complete': 'yes', 'finding_aligned': 'yes'})
        assert returned.status_code == 302 and to_return.status == 'returned'
        assert to_return.requires_new_pdf is False and to_return.return_deadline is not None
        revised = anon(hub).post(
            f'/public/proposals/status/{to_return.receipt_token}/revise',
            data=data_for(title='Lingayen revised budget', department_name='Budget Office'),
            content_type='multipart/form-data')
        assert revised.status_code == 302
        versions = DepartmentProposal.query.filter_by(
            receipt_token=to_return.receipt_token).order_by(DepartmentProposal.version).all()
        assert [row.version for row in versions] == [1, 2]
        assert versions[1].replaces_id == to_return.id
        assert len(WorkflowAction.query.filter_by(reference=to_return.reference).all()) >= 2
        assert (Path(hub.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals' /
                Path(versions[0].document['path']).name).is_file()
        coord_l = login(coord_l, hub, 'coordinator_l')
        assert coord_l.post(f'/hub/proposals/{versions[1].id}/accept').status_code == 302
        assert db.session.get(DepartmentProposal, versions[1].id).status == 'accepted'
        rejected = coord_l.post(f'/hub/proposals/{to_reject.id}/reject',
                                data={'reason': 'Outside the annual call scope'})
        assert rejected.status_code == 302
        db.session.expire_all()
        assert to_reject.rejection_reason is not None
        assert 'Outside the annual call scope' in anon(hub).get(
            f'/public/proposals/status/{to_reject.receipt_token}').get_data(as_text=True)
        coord_u = login(hub.test_client(), hub, 'coordinator_u')
        assert coord_u.post(f'/hub/proposals/{urdaneta.id}/accept').status_code == 302

        # 4. Masterlists: current revision only, endorsement freezes membership.
        coord_l = login(coord_l, hub, 'coordinator_l')
        selected = coord_l.post('/hub/masterlists', data={
            'call_id': str(calls['coordinator_l'].id),
            'proposal_id': [str(lingayen.id), str(to_return.id), str(versions[1].id)]})
        assert selected.status_code == 400
        assert ProposalMasterlist.query.filter_by(call_id=lingayen.call_id).count() == 0
        selected = coord_l.post('/hub/masterlists', data={
            'call_id': str(calls['coordinator_l'].id),
            'proposal_id': [str(lingayen.id), str(versions[1].id)]})
        assert selected.status_code == 302
        master_l = ProposalMasterlist.query.filter_by(campus_id=hub.extra['campuses'][
            'Lingayen'].id).first()
        assert {item.proposal_id for item in master_l.items} == {lingayen.id, versions[1].id}
        assert coord_l.post(f'/hub/masterlists/{master_l.id}/endorse').status_code == 302
        assert master_l.status == 'endorsed'
        assert coord_l.post(f'/hub/masterlists/{master_l.id}/endorse').status_code == 409
        assert all(db.session.get(DepartmentProposal, item.proposal_id).status == 'endorsed'
                   for item in master_l.items)
        coord_u = login(coord_u, hub, 'coordinator_u')
        assert coord_u.post('/hub/masterlists', data={
            'call_id': str(calls['coordinator_u'].id), 'proposal_id': [str(urdaneta.id)]
        }).status_code == 302
        master_u = ProposalMasterlist.query.filter_by(campus_id=hub.extra['campuses'][
            'Urdaneta'].id).first()
        assert coord_u.post(f'/hub/masterlists/{master_u.id}/endorse').status_code == 302

        # 5. Approval coverage: one reusable document, complete-coverage gate.
        director = login(hub.test_client(), hub, 'director')
        assert director.post(f'/hub/masterlists/{master_l.id}/confirm',
                             data={'confirmation_reference': 'CONF-E2E-1'}).status_code == 409
        first_approval = director.post(f'/hub/masterlists/{master_l.id}/approval', data={
            'proposal_id': str(lingayen.id), 'approving_authority': 'Office of the President',
            'approval_identifier': 'APP-L-1', 'decision_date': '2026-11-20',
            'covered_revision': '1', 'supporting_document': pdf('authority-one.pdf')},
            content_type='multipart/form-data')
        assert first_approval.status_code == 302
        assert not tracking.coverage(master_l, strict=True)['complete']
        shared = director.post(f'/hub/masterlists/{master_l.id}/approval-document', data={
            'document_reference': 'SHARED-APPROVAL-2026',
            'shared_document': pdf('shared-authority.pdf')},
            content_type='multipart/form-data')
        assert shared.status_code == 302
        document = ApprovalDocument.query.filter_by(reference='SHARED-APPROVAL-2026').first()
        assert document is not None
        second_approval = director.post(f'/hub/masterlists/{master_l.id}/approval', data={
            'proposal_id': str(versions[1].id), 'approving_authority': 'Office of the President',
            'approval_identifier': 'APP-L-2', 'decision_date': '2026-11-20',
            'covered_revision': '2', 'batch_document_id': str(document.id)},
            content_type='multipart/form-data')
        assert second_approval.status_code == 302
        coverage = tracking.coverage(master_l, strict=True)
        assert coverage['complete'] and coverage['covered'] == 2
        assert ApprovalRecord.query.filter_by(batch_document_id=document.id).count() == 1
        assert director.post(f'/hub/masterlists/{master_l.id}/confirm',
                             data={'confirmation_reference': 'CONF-E2E-1'}).status_code == 302
        assert master_l.status == 'confirmed' and lingayen.status == 'confirmed'
        assert Notification.query.filter_by(user_id=hub.extra['users']['coordinator_l'],
                                            title='Institutional approval confirmed').count() >= 1
        approved_notice = login(hub.test_client(), hub, 'coordinator_l').get('/notifications')
        assert approved_notice.status_code == 200
        assert f'record={master_l.id}' in approved_notice.get_data(as_text=True)
        director = login(director, hub, 'director')
        assert director.post(f'/hub/masterlists/{master_u.id}/approval', data={
            'proposal_id': str(urdaneta.id), 'approving_authority': 'Office of the President',
            'approval_identifier': 'APP-U-1', 'decision_date': '2026-11-21',
            'covered_revision': '1', 'supporting_document': pdf('authority-u.pdf')},
            content_type='multipart/form-data').status_code == 302
        assert director.post(f'/hub/masterlists/{master_u.id}/confirm',
                             data={'confirmation_reference': 'CONF-E2E-2'}).status_code == 302
        assert urdaneta.status == 'confirmed'
        # Seeded with an explicit reference: next_reference() returns an unchecked
        # candidate after three collisions (risk R1, reported outside this test).
        extra_u = DepartmentProposal(reference='DP-E2E-EXTRA-0001', version=1,
            call_id=calls['coordinator_u'].id,
            campus_id=hub.extra['campuses']['Urdaneta'].id,
            department_name='Urdaneta Correction Office', proponent='Maria', contact='09171234568',
            email='correction@psu.edu', title='Urdaneta correction case', status='submitted',
            document={'path': 'evidence.pdf', 'name': 'proposal.pdf'},
            receipt_token='e2e-extra-receipt')
        db.session.add(extra_u)
        db.session.commit()
        coord_u = login(coord_u, hub, 'coordinator_u')
        assert coord_u.post(f'/hub/proposals/{extra_u.id}/accept').status_code == 302
        assert coord_u.post('/hub/masterlists', data={
            'call_id': str(calls['coordinator_u'].id), 'proposal_id': [str(extra_u.id)]
        }).status_code == 302
        correction_list = ProposalMasterlist.query.filter_by(
            campus_id=hub.extra['campuses']['Urdaneta'].id).order_by(
                ProposalMasterlist.id.desc()).first()
        assert coord_u.post(f'/hub/masterlists/{correction_list.id}/endorse').status_code == 302
        director = login(director, hub, 'director')
        return_note = director.post(f'/hub/masterlists/{correction_list.id}/return',
                                    data={'note': 'Attach the campus endorsement page'})
        assert return_note.status_code == 302
        revised_lists = ProposalMasterlist.query.filter_by(
            reference=correction_list.reference).order_by(ProposalMasterlist.version).all()
        assert [row.version for row in revised_lists] == [1, 2]
        assert revised_lists[1].replaces_id == correction_list.id
        assert Notification.query.filter_by(user_id=hub.extra['users']['coordinator_u'],
                                            title='Masterlist returned by the Director').count() >= 1
        returned_notice = login(hub.test_client(), hub, 'coordinator_u').get('/notifications')
        assert returned_notice.status_code == 200
        assert f'record={revised_lists[1].id}' in returned_notice.get_data(as_text=True)

        # 6. Activities: prefill, multiple drafts from one proposal, publication transaction.
        coord_l = login(coord_l, hub, 'coordinator_l')
        home_path = f'/workspaces/home?year={YEAR}'
        home = parse_html(coord_l.get(home_path).text)
        shortcut = home.one('a', **{'aria-label': f'Prepare Activity: {lingayen.title}'}).attrs['href']
        assert coord_l.get(shortcut).status_code == 200
        query = urlsplit(shortcut).query
        assert parse_qs(query)['year'] == [str(YEAR)]
        form = coord_l.get(f'/api/v1/workspaces/activities?{query}').json['start']['form']
        assert form['proposal_id'] == lingayen.id and form['proposal_title'] == lingayen.title
        assert coord_l.get(form['document']['file_url']).status_code == 200
        other_campus = login(hub.test_client(), hub, 'coordinator_u')
        assert other_campus.get(form['document']['file_url']).status_code == 403
        coord_l = login(coord_l, hub, 'coordinator_l')
        assert not FormDraft.query.filter_by(user_id=hub.extra['users']['coordinator_l'],
                                             key=f'activity:new:{lingayen.id}:{lingayen.version}').first()
        assert coord_l.get(f'/api/v1/workspaces/activities?year={YEAR}&compose={urdaneta.id}').status_code == 404
        headers = {'Accept': 'application/json'}
        opened = coord_l.post('/hub/activities/new', data={'proposal_id': str(lingayen.id)}, headers=headers)
        assert opened.status_code == 200
        assert f'compose={lingayen.id}' in opened.json['redirect_url']
        resumed = parse_html(coord_l.get(home_path).text)
        assert resumed.one('a', **{'aria-label': f'Resume saved form: {lingayen.title}'}).attrs['href'] == shortcut
        assert coord_l.get(opened.json['redirect_url']).status_code == 200
        composer = coord_l.get(f'/api/v1/workspaces/activities?year={YEAR}&compose={lingayen.id}')
        assert composer.json['start']['form']['proposal_id'] == lingayen.id
        assert coord_l.post('/hub/activities/new', data={'proposal_id': str(lingayen.id),
                            'title': 'Incomplete'}, headers=headers).status_code == 409
        assert coord_l.post('/hub/activities/new', data={'proposal_id': str(lingayen.id),
                            'posting_snapshot': composer.json['start']['form']['posting_snapshot'],
                            'title': 'Incomplete'}, headers=headers).status_code == 400
        prefill = coord_l.post('/hub/activities/new', data={'proposal_id': str(lingayen.id)})
        assert prefill.status_code == 302
        draft = FormDraft.query.filter_by(user_id=hub.extra['users']['coordinator_l'],
                                          key=f'activity:new:{lingayen.id}:{lingayen.version}').first()
        assert draft.payload['_hub_proposal_id'] == lingayen.id
        assert draft.payload['_hub_campus'] == 'Lingayen'
        assert draft.payload['_hub_unit'] == 'New Extension Unit'
        assert draft.payload['_hub_annual_cycle'] == YEAR
        assert draft.payload['_hub_planning_alignment'] == lingayen.planning_alignment
        end_start, end_finish = past_event(hub)
        first = make_activity(hub, lingayen, 'Lingayen outreach session one')
        second = make_activity(hub, lingayen, 'Lingayen outreach session two',
                               start=datetime.utcnow() + timedelta(days=8))
        assert first.proposal_id == second.proposal_id == lingayen.id
        volunteer = login(hub.test_client(), hub, 'volunteer')
        assert volunteer.get(f'/opportunities/{first.event_id}').status_code == 404
        coord_l = login(coord_l, hub, 'coordinator_l')
        assert coord_l.post(f'/hub/activities/{first.id}/publish').status_code == 302
        assert first.event.lifecycle_status == 'approved'
        assert second.event.lifecycle_status == 'draft'
        assert login(volunteer, hub, 'volunteer').get(
            f'/opportunities/{first.event_id}').status_code == 200
        assert login(hub.test_client(), hub, 'coordinator_u').post(
            f'/hub/activities/{first.id}/publish').status_code == 403
        stale = db.session.get(DepartmentProposal, lingayen.id)
        stale.status = 'returned'
        db.session.commit()
        coord_l = login(coord_l, hub, 'coordinator_l')
        assert coord_l.post(f'/hub/activities/{second.id}/publish').status_code == 409
        assert second.event.lifecycle_status == 'draft'
        stale.status = 'confirmed'
        db.session.commit()

        # External agency: Presidential reference and unconfigured five-day deadline.
        coord_l = login(coord_l, hub, 'coordinator_l')
        external_response = coord_l.get(f'/hub/activities/{second.id}', follow_redirects=True)
        assert external_response.status_code == 200
        external = coord_l.post(f'/hub/activities/{second.id}/external', data={
            'is_external_agency': '1', 'presidential_approval_reference': 'PA-E2E-01',
            'presidential_approval_date': '2026-11-20', 'endorsement_reference': 'END-E2E-01',
            'report_deadline_note': 'Five working days after the activity ends.',
            'participant_clearance': 'Clearance A\nClearance B'})
        assert external.status_code == 302
        assert second.is_external_agency is True
        assert second.report_deadline_days == 5 and second.report_due_date is None
        assert second.participant_clearance == ['Clearance A', 'Clearance B']
        external_page = coord_l.get(f'/api/v1/workspaces/activities?year={second.event.date.year}'
                                    f'&record={second.event_id}').json['selected']['workflow']['preparation']
        assert not external_page['calendar_configured']
        assert external_page['due_date'] is None
        assert coord_l.post(f'/hub/activities/{second.id}/publish').status_code == 409
        assert second.event.lifecycle_status == 'draft'
        future = make_activity(hub, urdaneta, 'Urdaneta external outreach',
                               start=datetime.utcnow() + timedelta(days=9))
        coord_u = login(coord_u, hub, 'coordinator_u')
        assert coord_u.post(f'/hub/activities/{future.id}/external', data={
            'is_external_agency': '1', 'presidential_approval_reference': 'PA-E2E-02',
            'endorsement_reference': 'END-E2E-02'}).status_code == 302
        assert future.report_due_date is None
        db.session.add(UniversityCalendar(reference='UNIVERSITY-CALENDAR-2026',
                                          holidays=[], is_configured=True,
                                          uploaded_by_id=hub.extra['users']['director']))
        db.session.commit()
        assert hub_calendar.is_configured() is True
        assert coord_u.post(f'/hub/activities/{future.id}/external', data={
            'is_external_agency': '1', 'presidential_approval_reference': 'PA-E2E-02',
            'endorsement_reference': 'END-E2E-02'}).status_code == 302
        assert future.report_due_date == reports.working_days_after(
            future.event.end_date.date(), 5, hub_calendar.holidays())
        assert coord_u.post(f'/hub/activities/{future.id}/publish').status_code == 302
        advance = coord_u.post(f'/workspace/activities/{future.event_id}/external', data={
            'action': 'add', 'group_name': 'Partner agency roster',
            'roster': 'Ana,ana@example.org\nBen'})
        assert advance.status_code in (302, 200), advance.get_data(as_text=True)[:400]
        registrations = Registration.query.filter_by(event_id=future.event_id).all()
        assert len(registrations) == 2
        assert all(row.attendance_record is None for row in registrations)

        # 7. Evidence and participation: completed versus ended-but-incomplete.
        # Ended events are seeded directly; the publish route only accepts future starts.
        ended_one = make_activity(hub, lingayen, 'Lingayen completed outreach',
                                  start=end_start, end=end_finish, status='approved')
        ended_two = make_activity(hub, lingayen, 'Lingayen external completed outreach',
                                  start=end_start, end=end_finish, status='approved')
        complete_event(hub, ended_one.event)
        complete_event(hub, ended_two.event)
        incomplete = make_activity(hub, lingayen, 'Lingayen incomplete session',
                                   start=end_start, end=end_finish, status='approved')
        db.session.add(Registration(event_id=incomplete.event_id,
                                    user_id=hub.extra['users']['volunteer'],
                                    status='completed'))
        db.session.add(ActivityEvidenceDecision(activity_id=ended_one.event.id, kind='proposal',
                                                status='required', document={
                                                    'name': 'proposal.pdf', 'path': 'evidence.pdf'},
                                                decided_by_id=hub.extra['users']['coordinator_l']))
        db.session.add(ActivityEvidenceDecision(activity_id=ended_one.event.id,
                                                kind='client_survey', status='not_applicable',
                                                reason='No clients were surveyed',
                                                decided_by_id=hub.extra['users']['coordinator_l']))
        db.session.commit()
        coord_l = login(coord_l, hub, 'coordinator_l')
        documents = f'/api/v1/workspaces/activities?year={YEAR}&record={incomplete.event_id}&detail=documents'
        for role in ('coordinator_l', 'director'):
            viewer = login(hub.test_client(), hub, role)
            detail = viewer.get(documents).json['selected']['detail_data']
            assert len(detail['roster']) == 1
            assert 'external_reference' not in detail['roster'][0]
            assert bool(detail['upload_url']) == (role == 'coordinator_l')
        coord_l = login(coord_l, hub, 'coordinator_l')
        assert not reports.attendance_gaps(ended_one.event.id) and not reports.evidence_gaps(
            ended_one.event.id)
        gaps = reports.incomplete_activities(hub.extra['campuses']['Lingayen'].id, YEAR, None)
        assert not reports.attendance_gaps(incomplete.event_id)
        assert any(row['event'].id == incomplete.event_id and
                   'No supporting evidence file recorded' in row['reasons'] for row in gaps)
        incomplete_page = coord_l.get('/hub/reports/incomplete').get_data(as_text=True)
        assert 'Lingayen incomplete session' in incomplete_page

        # Four versioned form templates and per-activity applicability with reasons.
        director = login(director, hub, 'director')
        for kind in reports.FORM_KINDS:
            assert director.post('/hub/reports/templates', data={
                'kind': kind, 'title': f'{kind} working form', 'document': pdf(f'{kind}.pdf')},
                content_type='multipart/form-data').status_code == 302
        assert EvidenceTemplate.query.count() == 4

        # 8. Reports: exclusions, form decisions, categories 69/82, freezes and corrections.
        coord_l = login(coord_l, hub, 'coordinator_l')
        assert coord_l.post('/hub/reports/quarterly/new',
                            data={'year': str(YEAR), 'quarter': str(reports.quarter_for(
                                end_start))}).status_code == 302
        quarterly = HubReport.query.filter_by(campus_id=hub.extra['campuses']['Lingayen'].id,
                                              scope='quarterly').first()
        assert quarterly is not None and quarterly.status == 'draft'
        ready_activity = coord_l.get(f'/api/v1/workspaces/activities?year={YEAR}&record={ended_one.event_id}').json
        preparation = coord_l.get(f'/api/v1/workspaces/reports?year={YEAR}').json['preparation']
        missing = next(row for row in preparation['requirements'] if row['id'] == incomplete.event_id)
        assert missing['locked'] and missing['missing'] == 0 and missing['evidence']
        assert 'detail=attendance' in missing['attendance_url']
        assert 'detail=documents' in missing['evidence_url']
        destination = ready_activity['selected']['readiness']['report_url']
        assert f'record={quarterly.id}' in destination and f'quarter={quarterly.quarter}' in destination
        assert ready_activity['selected']['workflow']['report_preparation_url'] == destination
        assert coord_l.get(destination).status_code == 200
        retry = coord_l.post('/hub/reports/quarterly/new', headers=headers,
                             data={'year': YEAR, 'quarter': quarterly.quarter})
        assert retry.status_code == 200 and f'record={quarterly.id}' in retry.json['redirect_url']
        assert HubReport.query.filter_by(campus_id=quarterly.campus_id, year=YEAR,
                                         scope='quarterly', quarter=quarterly.quarter).count() == 1
        for partial in ({}, {'proposal': {'status': 'not_applicable', 'reason': 'Already supplied'}}):
            quarterly.form_statuses = partial
            db.session.commit()
            blocked = coord_l.post(f'/hub/reports/{quarterly.id}/endorse', headers=headers)
            assert blocked.status_code == 409 and 'form decision' in blocked.json['error']
            assert quarterly.status == 'draft'
        assert all(event.id in quarterly.activity_ids for event in (ended_one.event, ended_two.event))
        excluded_id = ended_two.event.id
        assert coord_l.post(f'/hub/reports/{quarterly.id}/exclusions', data={
            'exclusion.activity_id': [str(excluded_id)],
            f'exclusion.reason.{excluded_id}': 'External agency report still pending'}).status_code == 302
        form_data = {}
        files = {}
        for kind in reports.FORM_KINDS:
            if kind in ('proposal', 'terminal_report'):
                form_data[f'forms.{kind}.status'] = 'required'
                form_data[f'forms.{kind}.reason'] = f'Required for {kind}'
                files[f'forms.{kind}.document'] = pdf(f'{kind}-filed.pdf')
            else:
                form_data[f'forms.{kind}.status'] = 'not_applicable'
                form_data[f'forms.{kind}.reason'] = f'Not applicable for {kind}'
        bad_forms = coord_l.post(f'/hub/reports/{quarterly.id}/forms', data={
            'forms.proposal.status': 'required', 'forms.proposal.reason': ''},
            content_type='multipart/form-data')
        assert bad_forms.status_code == 400
        assert coord_l.post(f'/hub/reports/{quarterly.id}/forms', data={**form_data, **files},
                            content_type='multipart/form-data').status_code == 302
        db.session.expire_all()
        assert quarterly.form_statuses['proposal']['status'] == 'required'
        assert quarterly.form_statuses['client_survey']['reason']
        assert coord_l.post(f'/hub/reports/{quarterly.id}/results', data={
            'expected.beneficiaries': '120', 'expected.beneficiary_groups': 'Residents',
            'expected.volunteers': '20', 'expected.services': 'Health outreach',
            'expected.outcomes': 'Improved access',
            'actual.beneficiaries': '135', 'actual.beneficiary_groups': 'Residents',
            'actual.reported_volunteers': '18', 'actual.services': 'Health outreach',
            'actual.outcomes': '135 people served',
            'actual.challenges': 'Transport delays'}).status_code == 302
        item = HubReportItem.query.filter_by(report_id=quarterly.id,
                                             activity_id=ended_one.event.id).first()
        assert item is not None
        assert coord_l.post(f'/hub/reports/{quarterly.id}/items/{item.id}', data={
            'category': 'Health', 'conducted': '1', 'participated': '1',
            f'item.{item.id}.codes': ['69-1', '82-2'],
            f'item.{item.id}.beneficiary_encounters': '12',
            f'item.{item.id}.distinct_person': '1',
            'beneficiary_basis': 'Distinct-person register from the partner agency'}).status_code == 302
        assert {entry['code'] for entry in item.category_codes} == {'69-1', '82-2'}
        # Live category rows use the service directly: no UI route writes them (reported defect).
        hub_categories.set_categories(ended_one.event.id, ['69-1', '82-2'])
        assert set(hub_categories.codes_for(ended_one.event.id)) == {'69-1', '82-2'}
        db.session.expire_all()
        assert item.beneficiary_encounters == 12 and item.distinct_person_supported is True
        assert coord_l.post('/hub/reports/project/new', data={
            'title': 'Lingayen unified outreach project', 'year': str(YEAR),
            'activity_id': [str(ended_one.event.id), str(ended_two.event.id)]}).status_code == 302
        project = HubReport.query.filter_by(campus_id=hub.extra['campuses']['Lingayen'].id,
                                            scope='project').first()
        assert len(project.items) == 2
        assert coord_l.post(f'/hub/reports/{quarterly.id}/endorse').status_code == 302
        assert quarterly.status == 'endorsed' and quarterly.frozen
        frozen = quarterly.frozen
        assert frozen['overall_count'] == 1
        assert {row['code'] for row in frozen['category_totals']} == {'69-1', '82-2'}
        assert frozen['beneficiary_encounters'] == 12 and frozen['distinct_person_supported'] is True
        assert frozen['exclusions'][0]['reason'] == 'External agency report still pending'
        assert all(row['activity_id'] != excluded_id for row in frozen['activities'])
        item.beneficiary_encounters = 999
        db.session.commit()
        assert quarterly.frozen['beneficiary_encounters'] == 12
        assert coord_l.post(f'/hub/reports/{quarterly.id}/forms', data=form_data).status_code == 409

        # Director correction creates a new version and supersedes the old one.
        director = login(director, hub, 'director')
        assert director.post(f'/hub/reports/{quarterly.id}/return',
                             data={'note': 'Record the beneficiary basis in the summary'}).status_code == 302
        assert quarterly.status == 'returned'
        coord_l = login(coord_l, hub, 'coordinator_l')
        assert coord_l.post(f'/hub/reports/{quarterly.id}/revise').status_code == 302
        corrected = HubReport.query.filter_by(reference=quarterly.reference, version=2).first()
        assert corrected is not None and corrected.supersedes_id == quarterly.id
        assert coord_l.post(f'/hub/reports/{corrected.id}/endorse').status_code == 302
        assert quarterly.status == 'superseded' and corrected.status == 'endorsed'
        assert coord_l.post(f'/hub/reports/{project.id}/endorse').status_code == 302

        # Campus Urdaneta's own quarterly report for university consolidation.
        coord_u_event = make_activity(hub, urdaneta, 'Urdaneta completed session',
                                      start=end_start, end=end_finish, status='approved')
        complete_event(hub, coord_u_event.event)
        coord_u = login(coord_u, hub, 'coordinator_u')
        # Project scope avoids the QR reference-suffix collision (reported defect).
        assert coord_u.post('/hub/reports/project/new', data={
            'title': 'Urdaneta completed project outcomes', 'year': str(YEAR),
            'activity_id': [str(coord_u_event.event_id)]}).status_code == 302
        report_u = HubReport.query.filter_by(campus_id=hub.extra['campuses']['Urdaneta'].id,
                                             scope='project').first()
        assert coord_u.post(f'/hub/reports/{report_u.id}/endorse').status_code == 302

        # Director consolidation accepts only current endorsed campus versions.
        coord_l = login(coord_l, hub, 'coordinator_l')
        preview_url = '/api/v1/workspaces/consolidation-preview'
        selection = dict(year=YEAR, quarter=reports.quarter_for(end_start),
                         report_id=[corrected.id, project.id])
        assert coord_l.post(preview_url, data=selection).status_code == 403
        director = login(director, hub, 'director')
        preview = director.post(preview_url, data=selection)
        assert preview.status_code == 200
        assert len(preview.json['overlaps']) == 1
        assert preview.json['reported_volunteers'] is None
        assert not corrected.consolidated and ConsolidatedReport.query.count() == 0
        assert director.post(preview_url, data=dict(selection, report_id=[quarterly.id])).status_code == 400
        selection['report_id'] = [corrected.id, report_u.id]
        disjoint = director.post(preview_url, data=selection).json
        assert disjoint['overlaps'] == []
        stale_selection = director.post('/hub/reports/consolidate', data={
            'report_id': [str(quarterly.id)], 'year': str(YEAR), 'quarter': str(reports.quarter_for(
                end_start))})
        assert stale_selection.status_code == 400
        merged = director.post('/hub/reports/consolidate', data={
            'report_id': [str(corrected.id), str(report_u.id)], 'year': str(YEAR),
            'quarter': str(reports.quarter_for(end_start))})
        assert merged.status_code == 302, merged.get_data(as_text=True)[:400]
        consolidation = ConsolidatedReport.query.first()
        assert consolidation is not None
        assert set(consolidation.selected_report_ids) == {corrected.id, report_u.id}
        assert consolidation.frozen['overall_count'] == 2
        for key in ('overall_count', 'attendance_verified', 'reported_volunteers', 'beneficiary_encounters'):
            assert disjoint[key] == consolidation.frozen[key]
        assert len(consolidation.frozen['sources']) == 2

        from io import BytesIO
        from zipfile import ZipFile
        bundle = director.get(f'/hub/reports/consolidation/{consolidation.id}/export/zip')
        assert bundle.status_code == 200
        with ZipFile(BytesIO(bundle.data)) as archive:
            assert set(archive.namelist()) == {'summary.pdf', 'report.xlsx', 'activities.csv'}
            assert archive.read('summary.pdf').startswith(b'%PDF')
            assert archive.read('report.xlsx').startswith(b'PK')
            assert archive.read('activities.csv') == reports.export_consolidation_csv(consolidation.frozen).getvalue()

        # Frozen PDF/XLSX exports for both a campus report and the consolidation.
        for path in (f'/hub/reports/{corrected.id}/export/pdf',
                     f'/hub/reports/{corrected.id}/export/xlsx',
                     f'/hub/reports/consolidation/{consolidation.id}/export/pdf',
                     f'/hub/reports/consolidation/{consolidation.id}/export/xlsx'):
            exported = director.get(path)
            assert exported.status_code == 200, path
            assert exported.data[:4] == (b'%PDF' if path.endswith('pdf') else b'PK\x03\x04')
        assert ReportExport.query.filter_by(report_id=corrected.id).count() == 2

        # OVPREI reporting now happens outside the system; annual reuse remains available.
        assert director.post(f'/hub/reports/{corrected.id}/ovprei', data={
            'submission_reference': 'OVPREI-E2E-01',
            'submitted_at': '2026-11-25'}).status_code == 410
        assert director.post(f'/hub/reports/{corrected.id}/receipt', data={
            'receipt_reference': 'RECEIPT-E2E-01', 'received_at': '2026-11-26',
            'receipt_document': pdf('receipt.pdf')},
            content_type='multipart/form-data').status_code == 410
        receipt = OvpreiReceipt.query.filter_by(submission_id=corrected.id).first()
        assert receipt is None
        assert corrected.ovprei_reference is None
        coord_l = login(coord_l, hub, 'coordinator_l')
        coordinator_reuse = coord_l.post('/hub/reports/annual/new', data={
            'title': f'{YEAR} Lingayen annual accomplishments', 'year': str(YEAR),
            'source_report_id': [str(corrected.id)]})
        assert coordinator_reuse.status_code == 302
        annual = HubReport.query.filter_by(campus_id=hub.extra['campuses']['Lingayen'].id,
                                           scope='annual').first()
        assert annual.activity_ids == [row['activity_id'] for row in corrected.frozen['activities']]
        assert excluded_id not in annual.activity_ids
        assert {item.activity_id for item in annual.items} == set(annual.activity_ids)

        # 9. Analytics: three views, no double count, explicit source links.
        filters = hub_analytics.parse_filters({'year': str(YEAR), 'campus_id': str(
            hub.extra['campuses']['Lingayen'].id)})
        views = hub_analytics.analytics_views(filters, hub.extra['campuses']['Lingayen'].id)
        assert set(views) == {'overview', 'comparisons', 'needs_attention'}
        assert views['overview']['overall_count'] == 2
        # Quarter scope isolates the category-bearing version from overlapping
        # project reports whose frozen rows have no codes (reported defect).
        filters_q4 = hub_analytics.parse_filters({'year': str(YEAR), 'quarter': '4',
            'campus_id': str(hub.extra['campuses']['Lingayen'].id)})
        views_q4 = hub_analytics.analytics_views(filters_q4,
                                                 hub.extra['campuses']['Lingayen'].id)
        assert [row['code'] for row in
                views_q4['overview']['endorsed']['category_totals']] == ['69-1', '82-2']
        assert any(row['label'] == f'{quarterly.reference} v1' for row in
                   views['needs_attention']['superseded'])
        assert views['comparisons']['target']['value'] == 12
        assert views['comparisons']['planning']['configured'] is False
        for metric in views['overview']['headline']:
            assert metric['url']
        for view in ('overview', 'comparisons', 'needs_attention'):
            page = login(hub.test_client(), hub, 'director').get(
                f'/hub/analytics?view={view}&year={YEAR}', follow_redirects=True)
            assert page.status_code == 200
            assert f'view={view}' in page.request.url
            assert 'id="analytics-root"' in page.get_data(as_text=True)


def test_access_control_and_document_boundaries(hub):
    """Step 10: role/campus boundaries, unendorsed privacy and document parity."""
    with hub.app_context():
        memo = create_published_call(hub)
        calls = open_calls(hub, memo)
        proposal = public_submit(hub, calls['coordinator_l'], 'Lingayen private proposal')
        draft_report = HubReport(reference='QR-PRIVATE', year=YEAR, quarter=4, scope='quarterly',
                                 campus_id=hub.extra['campuses']['Lingayen'].id,
                                 title='Private draft report', status='draft', activity_ids=[])
        db.session.add(draft_report)
        db.session.commit()

        volunteer = login(hub.test_client(), hub, 'volunteer')
        for path in ('/hub/calls', '/hub/proposals', '/hub/masterlists', '/hub/activities',
                     '/hub/reports', '/hub/analytics', '/workspaces/annual',
                     f'/hub/proposals/{proposal.id}', f'/hub/reports/{draft_report.id}'):
            assert volunteer.get(path).status_code == 403, path
        staff = login(hub.test_client(), hub, 'coordinator_l')
        for path in ('/workspaces/home', '/workspaces/annual', '/workspaces/activities',
                     '/workspaces/reports'):
            body = staff.get(path).get_data(as_text=True)
            assert staff.get(path).status_code == 200 and '/workspaces/' in body

        outsider = login(hub.test_client(), hub, 'coordinator_u')
        assert outsider.get(f'/hub/proposals/{proposal.id}').status_code == 403
        assert outsider.post(f'/hub/proposals/{proposal.id}/accept').status_code == 403
        assert outsider.get('/hub/masterlists/999999').status_code == 404
        assert anon(hub).get('/public/proposals/not-a-token').status_code == 404
        assert anon(hub).get('/public/proposals/status/not-a-token').status_code == 404

        director = login(hub.test_client(), hub, 'director')
        assert director.get(f'/hub/proposals/{proposal.id}').status_code == 403
        assert director.get(f'/hub/reports/{draft_report.id}').status_code == 403
        direct_user = db.session.get(User, hub.extra['users']['director'])
        feed = tracking.visible_records(direct_user)
        assert all(item['reference'] not in (proposal.reference, draft_report.reference)
                   for item in feed)

        # Preview and download use the same signed token; role and tampering are enforced.
        token = docs.make_token('proposal', proposal)
        preview = login(hub.test_client(), hub, 'coordinator_l').get(
            f'/hub/documents/view/{token}')
        download = login(hub.test_client(), hub, 'coordinator_l').get(
            f'/hub/documents/file/{token}/download')
        assert preview.status_code == 200 and download.status_code == 200
        assert download.headers['Content-Disposition'].startswith('attachment')
        assert login(hub.test_client(), hub, 'coordinator_u').get(
            f'/hub/documents/view/{token}').status_code == 403
        assert login(hub.test_client(), hub, 'director').get(
            f'/hub/documents/file/{token}').status_code == 403
        assert login(volunteer, hub, 'volunteer').get(
            f'/hub/documents/view/{token}').status_code == 403
        assert anon(hub).get('/hub/documents/view/tampered-token').status_code == 404
        public_token = docs.make_token('proposal', proposal, public=True)
        assert anon(hub).get(f'/hub/documents/view/{public_token}').status_code == 200
        assert anon(hub).get(f'/hub/documents/file/{public_token}/download').status_code == 200
        assert docs.safe_return('https://example.org').endswith('/hub/tracking')


def test_evidence_categories_and_report_deadline_states(hub):
    """Category codes, distinct-person totals and explicit deadline states."""
    with hub.app_context():
        assert reports.UNCONFIGURED_DEADLINE == 'Reporting deadline not configured'
        assert reports.deadline_for(hub.extra['campuses']['Lingayen'].id, YEAR, None)[
            'configured'] is False
        director = login(hub.test_client(), hub, 'director')
        assert director.post('/hub/reports/deadline/new', data={
            'reference': 'MEMO-2026-11-DEADLINES', 'year': str(YEAR), 'quarter': '4',
            'campus_id': str(hub.extra['campuses']['Lingayen'].id),
            'endorsement_due': '2026-12-05', 'submission_due': '2026-12-10'}).status_code == 302
        state = reports.deadline_for(hub.extra['campuses']['Lingayen'].id, YEAR, 4)
        assert state['configured'] and state['reference'] == 'MEMO-2026-11-DEADLINES'
        assert ReportingDeadline.query.count() == 1
        assert hub_categories.LABELS['69-1'] == 'Health, nutrition and well-being'
        assert hub_categories.LABELS['82-3'] == 'Public health'
        event = Event(title='Category counting session', description='Category totals check',
                      date=datetime.utcnow() + timedelta(days=3),
                      slots=5, category='Health', campus_id=hub.extra['campuses']['Lingayen'].id,
                      lifecycle_status='draft')
        db.session.add(event)
        db.session.flush()
        hub_categories.set_categories(event.id, ['69-1', '69-2', '82-3', '69-1'])
        assert hub_categories.codes_for(event.id) == ['69-1', '69-2', '82-3']
        assert HubActivityCategory.query.filter_by(activity_id=event.id).count() == 3
        totals = hub_categories.category_totals([event.id, event.id])
        assert totals == {'69-1': 1, '69-2': 1, '82-3': 1}


def test_volunteer_registration_and_attendance_rules(hub):
    """Volunteer signup, duplicate guard, ongoing attendance and ended lock."""
    with hub.app_context():
        memo = CallMemorandum(reference='MEM-E2E-ATT', title='Call', year=YEAR,
                              target_campuses=[hub.extra['campuses']['Lingayen'].id],
                              document={'path': 'evidence.pdf', 'name': 'call.pdf'},
                              status='released')
        call = ProposalCall(reference='CALL-E2E-ATT', memorandum_id=memo.id, year=YEAR,
                            campus_id=hub.extra['campuses']['Lingayen'].id,
                            public_token='e2e-att-token', is_open=True,
                            opens_at=datetime.utcnow() - timedelta(days=1),
                            deadline_at=datetime.utcnow() + timedelta(days=5))
        db.session.add_all([memo, call])
        db.session.flush()
        proposal = DepartmentProposal(reference='DP-E2E-ATT', version=1, status='confirmed',
            call_id=call.id, campus_id=call.campus_id, department_name='Unit',
            proponent='Juan', contact='123', email='a@psu.edu', receipt_token='e2e-att-receipt',
            document={'path': 'evidence.pdf', 'name': 'proposal.pdf'})
        db.session.add(proposal)
        db.session.commit()
        link = make_activity(hub, proposal, 'Ongoing outreach',
                             start=datetime.utcnow() + timedelta(days=1))
        coord = login(hub.test_client(), hub, 'coordinator_l')
        assert coord.post(f'/hub/activities/{link.id}/publish').status_code == 302
        volunteer = login(hub.test_client(), hub, 'volunteer')
        detail = volunteer.get(f'/opportunities/{link.event_id}')
        assert detail.status_code == 200
        signup = volunteer.post(f'/opportunities/register/{link.event_id}',
                                data={'review_version': review_version(volunteer, f'/opportunities/register/{link.event_id}'), 'accept_agreement': 'yes'})
        assert signup.status_code == 302
        registration = Registration.query.filter_by(event_id=link.event_id).one()
        assert registration.status == 'confirmed'
        assert volunteer.post(f'/opportunities/register/{link.event_id}',
                              data={'accept_agreement': 'yes'}).status_code == 302
        assert Registration.query.filter_by(event_id=link.event_id).count() == 1
        assert reports.attendance_gaps(link.event_id)
        # After registration, move the published activity into its ongoing window.
        link.event.date = local_now() - timedelta(hours=1)
        link.event.end_date = local_now() + timedelta(hours=2)
        db.session.commit()
        coord = login(coord, hub, 'coordinator_l')
        marked = coord.post('/attendance', data={
            'event_id': str(link.event_id), 'registration_id': [str(registration.id)],
            'status': ['present']})
        assert marked.status_code in (302, 200)
        db.session.expire_all()
        assert registration.attendance_record is not None
        assert registration.attendance_record.status == 'present'
        assert not reports.attendance_gaps(link.event_id)
        link.event.end_date = local_now().replace(microsecond=0)
        db.session.commit()
        coord = login(coord, hub, 'coordinator_l')
        after_end = coord.post('/attendance', data={
            'event_id': str(link.event_id), 'registration_id': [str(registration.id)],
            'status': ['absent'], 'original_status': ['present']})
        assert after_end.status_code in (302, 200)
        db.session.expire_all()
        assert registration.attendance_record.status == 'absent'
