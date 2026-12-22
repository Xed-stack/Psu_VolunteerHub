"""End-to-end smoke test for the PSU Volunteer Hub flow.

Walks the full annual cycle with a single user per role and asserts that every
transition succeeds (HTTP 200/302).  The planning reference is uploaded as a
document so ``planning_verified`` is True, which exercises the campus-call-open
gate that previously blocked the whole flow.
"""

from tests.html_helpers import review_version
from datetime import datetime, timedelta

from app.models import db
from app.models.simple_hub import (CallMemorandum, ConsolidatedReport, DepartmentProposal,
                                   HubReport, ProposalCall, ProposalMasterlist)
from app.services import hub_reports as reports

from tests.hub_test_helpers import (YEAR, pdf, login, anon, data_for, make_activity,
                                    complete_event)


def test_e2e_smoke_flow(hub):
    """Director → Coordinator → Department → Volunteer → Report → Director consolidation."""
    with hub.app_context():
        # 1. Director creates a call WITH a planning document → planning_verified=True.
        director = login(hub.test_client(), hub, 'director')
        created = director.post('/hub/calls/new', data={
            'title': f'{YEAR} smoke test call', 'year': str(YEAR),
            'university_target': '12',
            'planning_reference_id': 'EA-SMOKE-01',
            'planning_reference_document': pdf('agenda.pdf'),
        }, content_type='multipart/form-data')
        assert created.status_code == 302, created.get_data(as_text=True)[:400]
        memo = CallMemorandum.query.filter_by(year=YEAR).first()
        assert memo is not None
        assert memo.planning_verified is True, 'planning_verified should be True when a document is uploaded'
        assert memo.status == 'released'

        # 2. Coordinator opens the campus call (gated on planning_verified).
        coord = login(hub.test_client(), hub, 'coordinator_l')
        opened = coord.post(f'/hub/calls/{memo.id}/open', data={
            'memo_confirmed': '1', 'close_in_days': '10', 'campus_commitment': '7'})
        assert opened.status_code == 302, opened.get_data(as_text=True)[:400]
        campus_call = ProposalCall.query.filter_by(
            memorandum_id=memo.id, campus_id=hub.extra['campuses']['Lingayen'].id).one()
        assert campus_call.is_open is True
        assert campus_call.public_token

        # 3. Public department submits a proposal (no account needed).
        client = anon(hub)
        submitted = client.post(f'/public/proposals/{campus_call.public_token}',
                                data=data_for(), content_type='multipart/form-data')
        assert submitted.status_code == 200, submitted.get_data(as_text=True)[:400]
        assert 'Submission Received' in submitted.get_data(as_text=True)
        proposal = DepartmentProposal.query.filter_by(call_id=campus_call.id).first()
        assert proposal is not None
        assert proposal.campus_id == campus_call.campus_id

        # 4. Coordinator accepts the proposal.
        coord = login(hub.test_client(), hub, 'coordinator_l')
        accepted = coord.post(f'/hub/proposals/{proposal.id}/accept')
        assert accepted.status_code == 302, accepted.get_data(as_text=True)[:400]
        db.session.refresh(proposal)
        assert proposal.status == 'accepted'

        # 5. Coordinator creates a masterlist and endorses it.
        ml = coord.post('/hub/masterlists', data={
            'call_id': str(campus_call.id), 'proposal_id': [str(proposal.id)]})
        assert ml.status_code == 302, ml.get_data(as_text=True)[:400]
        master = ProposalMasterlist.query.filter_by(
            campus_id=hub.extra['campuses']['Lingayen'].id).first()
        assert master is not None
        endorsed = coord.post(f'/hub/masterlists/{master.id}/endorse')
        assert endorsed.status_code == 302, endorsed.get_data(as_text=True)[:400]
        assert master.status == 'endorsed'

        # 6. Director approves and confirms the masterlist.
        director = login(hub.test_client(), hub, 'director')
        approval = director.post(f'/hub/masterlists/{master.id}/approval', data={
            'proposal_id': str(proposal.id), 'approving_authority': 'Office of the President',
            'approval_identifier': 'APP-SMOKE-1', 'decision_date': '2026-11-20',
            'covered_revision': '1', 'supporting_document': pdf('authority.pdf')},
            content_type='multipart/form-data')
        assert approval.status_code == 302, approval.get_data(as_text=True)[:400]
        confirmed = director.post(f'/hub/masterlists/{master.id}/confirm',
                                  data={'confirmation_reference': 'CONF-SMOKE-1'})
        assert confirmed.status_code == 302, confirmed.get_data(as_text=True)[:400]
        db.session.refresh(master)
        assert master.status == 'confirmed'
        db.session.refresh(proposal)
        assert proposal.status == 'confirmed'

        # 7. Coordinator creates an activity from the proposal and publishes it.
        coord = login(hub.test_client(), hub, 'coordinator_l')
        link = make_activity(hub, proposal, 'Smoke test activity')
        published = coord.post(f'/hub/activities/{link.id}/publish')
        assert published.status_code == 302, published.get_data(as_text=True)[:400]
        assert link.event.lifecycle_status == 'approved'

        # 8. Volunteer registers for the published activity.
        volunteer = login(hub.test_client(), hub, 'volunteer')
        detail = volunteer.get(f'/opportunities/{link.event_id}')
        assert detail.status_code == 200
        registered = volunteer.post(f'/opportunities/register/{link.event_id}',
                                    data={'review_version': review_version(volunteer, f'/opportunities/register/{link.event_id}'), 'accept_agreement': 'yes'})
        assert registered.status_code in (200, 302), registered.get_data(as_text=True)[:400]

        # 9. Coordinator records attendance + evidence on a past activity for reporting.
        end_start = datetime.utcnow() - timedelta(days=20)
        end_finish = end_start + timedelta(days=1)
        report_link = make_activity(hub, proposal, 'Smoke report activity')
        report_link.event.date = end_start
        report_link.event.end_date = end_finish
        report_link.event.lifecycle_status = 'approved'
        db.session.commit()
        complete_event(hub, report_link.event)
        gaps = reports.incomplete_activities(
            hub.extra['campuses']['Lingayen'].id, YEAR, None)
        assert not any(row['event'].id == report_link.event_id for row in gaps), \
            [(row['event'].id, row['reasons']) for row in gaps]

        # 10. Coordinator creates a quarterly report and endorses it.
        coord = login(hub.test_client(), hub, 'coordinator_l')
        new_report = coord.post('/hub/reports/quarterly/new', data={
            'year': str(YEAR), 'quarter': str(reports.quarter_for(report_link.event.date))})
        assert new_report.status_code == 302, new_report.get_data(as_text=True)[:400]
        quarterly = HubReport.query.filter_by(
            campus_id=hub.extra['campuses']['Lingayen'].id, scope='quarterly').first()
        assert quarterly is not None
        assert quarterly.status == 'draft'
        assert coord.post(f'/hub/reports/{quarterly.id}/results', data={
            'expected.beneficiaries': '25', 'expected.beneficiary_groups': 'Residents',
            'expected.volunteers': '5', 'expected.services': 'Community outreach',
            'expected.outcomes': 'Service delivered',
            'actual.beneficiaries': '25', 'actual.beneficiary_groups': 'Residents',
            'actual.reported_volunteers': '5', 'actual.services': 'Community outreach',
            'actual.outcomes': 'Service delivered'}).status_code == 302
        assert coord.post(f'/hub/reports/{quarterly.id}/endorse').status_code == 409
        forms = {}
        for kind in reports.FORM_KINDS:
            forms[f'forms.{kind}.status'] = 'not_applicable'
            forms[f'forms.{kind}.reason'] = 'Only a terminal report applies to this activity.'
        forms['forms.terminal_report.status'] = 'required'
        forms['forms.terminal_report.reason'] = 'Documents delivery and attendance.'
        forms['forms.terminal_report.document'] = pdf('terminal.pdf')
        assert coord.post(f'/hub/reports/{quarterly.id}/forms', data=forms).status_code == 302
        endorsed_report = coord.post(f'/hub/reports/{quarterly.id}/endorse')
        assert endorsed_report.status_code == 302, endorsed_report.get_data(as_text=True)[:400]
        db.session.refresh(quarterly)
        assert quarterly.status == 'endorsed'

        # 11. Director consolidates the endorsed campus report.
        director = login(hub.test_client(), hub, 'director')
        merged = director.post('/hub/reports/consolidate', data={
            'report_id': [str(quarterly.id)], 'year': str(YEAR),
            'quarter': str(reports.quarter_for(report_link.event.date))})
        assert merged.status_code == 302, merged.get_data(as_text=True)[:400]
        consolidation = ConsolidatedReport.query.first()
        assert consolidation is not None
        assert quarterly.id in consolidation.selected_report_ids
