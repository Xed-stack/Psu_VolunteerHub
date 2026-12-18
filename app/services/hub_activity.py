"""Approval checks for creating and publishing activities from confirmed proposals."""
from flask_login import current_user

from app.models import db
from app.models.simple_hub import DepartmentProposal, HubActivityLink
from app.services import hub_tracking as tracking


def proposal_attachment_key(event):
    """Bind the review action to this event's current private attachment."""
    from hashlib import sha256
    source = event.proposal_document or {}
    return sha256(f"{event.id}:{source.get('path')}:{source.get('name')}".encode()).hexdigest()


def posting_key(proposal):
    return f'activity:new:{proposal.id}:{proposal.version}'


def posting_drafts():
    from app.models.workspace import FormDraft
    rows = FormDraft.query.filter_by(user_id=current_user.id, campus_id=current_user.campus_id).filter(
        FormDraft.key.startswith('activity:new')).all()
    drafts = {row.key: row for row in rows}
    legacy = drafts.pop('activity:new', None)
    if legacy:
        data = legacy.payload or {}
        if data.get('_hub_proposal_id') and data.get('_hub_proposal_version'):
            drafts.setdefault(f"activity:new:{data['_hub_proposal_id']}:{data['_hub_proposal_version']}", legacy)
    return drafts


def posting_url(payload):
    from flask import url_for
    return url_for('workspaces.activities', compose=payload['_hub_proposal_id'],
                   revision=payload.get('_hub_proposal_version'), year=payload.get('_hub_annual_cycle'))


def posting_defaults(proposal):
    import json
    from app.models.event import SdgGoal
    from app.services.hub_documents import private_file
    from app.services.proposal_record import capture_proposal

    document = proposal.document or {}
    path = private_file(document.get('path'))
    if not path:
        return {}
    try:
        record, fields, _, _ = capture_proposal(path.read_bytes(), document['name'], posting=True)
    except (OSError, ValueError, KeyError):
        return {}
    numbers = fields.pop('sdg_numbers', [])
    category = fields.pop('category', '')
    if category:
        from app.catalogue import category_choices
        matches = [name for name in category_choices() if name.casefold() == category.casefold()]
        if len(matches) == 1:
            fields['category'] = matches[0]
    defaults = {key: [value] for key, value in fields.items()}
    if proposal.title:
        defaults['title'] = [proposal.title]
    if numbers:
        defaults['sdg_ids'] = [str(goal.id) for goal in SdgGoal.query.filter(
            SdgGoal.number.in_([int(n) for n in numbers if 1 <= int(n) <= 17])).all()]
    planned = {key: record[key] for key in ('beneficiary_count', 'volunteer_count',
               'beneficiary_groups', 'outcomes', 'expected_services', 'general_objectives') if record.get(key)}
    if planned:
        defaults['proposal_record'] = [json.dumps(planned)]
    return defaults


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
        raise ValueError('Prepare this activity from a confirmed proposal in the annual workspace.')
    try:
        proposal_id = int(raw)
        version = int(payload.get('_hub_proposal_version') or 0) or None
    except (TypeError, ValueError):
        raise ValueError('The linked proposal reference is invalid.') from None
    proposal = approved_proposal(proposal_id, current_user.campus_id, version)
    if proposal is None:
        raise ValueError('This proposal is not approved for your campus. Prepare an activity from an approved proposal.')
    return proposal


def create_link(event, payload, proposal):
    """Carry the confirmed proposal's planning context into the activity record."""
    from app.models.event import Campus
    from app.services import hub_calendar
    campus = db.session.get(Campus, proposal.campus_id)
    call = proposal.call
    cycle_year = tracking.cycle_for(call) if call else None
    calendar = hub_calendar.configured()
    link = HubActivityLink(reference=tracking.next_reference(HubActivityLink, 'ACT', year=cycle_year),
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
