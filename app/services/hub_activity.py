"""Approval checks for creating and publishing activities from confirmed proposals."""
from flask_login import current_user

from app.models import db
from app.models.simple_hub import DepartmentProposal, HubActivityLink
from app.services import hub_tracking as tracking


def approved_proposal(proposal_id, campus_id, version=None, lock=False):
    """Only a confirmed proposal for this campus can produce an activity."""
    query = DepartmentProposal.query.filter_by(id=proposal_id, status='confirmed',
                                               campus_id=campus_id)
    if version is not None:
        query = query.filter_by(version=version)
    if lock:
        query = query.with_for_update()
    return query.first()


def validate_draft(payload):
    """Recheck approval before a posting draft is saved."""
    raw = payload.get('_hub_proposal_id')
    if not raw:
        raise ValueError('Create this activity from a confirmed proposal in the annual workspace.')
    try:
        proposal_id = int(raw)
        version = int(payload.get('_hub_proposal_version') or 0) or None
    except (TypeError, ValueError):
        raise ValueError('The linked proposal reference is invalid.') from None
    proposal = approved_proposal(proposal_id, current_user.campus_id, version)
    if proposal is None:
        raise ValueError('This proposal is not approved for your campus. Create an activity from an approved proposal.')
    return proposal


def create_link(event, payload, proposal):
    """Carry the confirmed proposal's planning context into the activity record."""
    from app.models.event import Campus
    from app.services import hub_calendar
    campus = db.session.get(Campus, proposal.campus_id)
    call = proposal.call
    cycle_year = (call.year if call else None) or (
        call.memorandum.year if call and call.memorandum else None)
    calendar = hub_calendar.configured()
    link = HubActivityLink(reference=tracking.next_reference(HubActivityLink, 'ACT'),
        event_id=event.id, proposal_id=proposal.id, proposal_version=proposal.version,
        campus_id=proposal.campus_id,
        campus=campus.name if campus else None,
        unit=(proposal.department or proposal.college or proposal.raw_unit_name
              or proposal.department_name), unit_id=proposal.unit_id,
        annual_cycle=cycle_year, planning_alignment=proposal.planning_alignment,
        calendar_reference=calendar.reference if calendar else None)
    db.session.add(link)
    db.session.flush()
    tracking.record_action(link.reference, 1, 'activity_draft',
        'Created activity draft from confirmed proposal ' + proposal.reference,
        actor_id=current_user.id)
    return link


def validate_publication(link, event, campus_id):
    """Re-check approval, ownership and schedule in the publishing transaction."""
    if link is None or event is None or event.campus_id != campus_id:
        raise ValueError('This activity is not owned by your campus.')
    proposal = approved_proposal(link.proposal_id, campus_id, link.proposal_version, lock=True)
    if proposal is None:
        raise ValueError('The linked proposal is no longer approved. Recheck the masterlist.')
    if event.lifecycle_status != 'draft':
        raise ValueError('Only a draft activity can be published here.')
    return proposal
