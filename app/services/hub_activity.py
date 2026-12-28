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


def posting_snapshot(proposal, draft):
    # After conversion the form disappears. Its latest activity distinguishes a
    # fresh start from a retry of the previous blank form.
    if draft and draft.id:
        return f'{posting_key(proposal)}:{draft.id}:{draft.updated_at.isoformat()}'
    latest = db.session.query(db.func.max(HubActivityLink.id)).filter(
        HubActivityLink.proposal_id == proposal.id, HubActivityLink.proposal_version == proposal.version).scalar()
    return f'{posting_key(proposal)}:new:{latest or 0}'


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


def recurring_templates(campus_id, now, categories, max_slots, agencies):
    """Offer only reusable settings from the campus's recent past activities."""
    from sqlalchemy.orm import load_only, selectinload
    from app.models.event import Event, SdgGoal
    from app.models.workspace import ActivityProposal

    rows = (Event.query.outerjoin(ActivityProposal, ActivityProposal.event_id == Event.id)
            .add_columns(ActivityProposal.agency_id)
            .options(load_only(Event.title, Event.date, Event.location, Event.category,
                               Event.participant_type, Event.slots),
                     selectinload(Event.sdgs).load_only(SdgGoal.id))
            .filter(Event.campus_id == campus_id, Event.lifecycle_status == 'approved',
                    db.func.coalesce(Event.end_date, Event.date) < now)
            .order_by(Event.date.desc(), Event.id.desc()).limit(50).all())
    allowed = {agency.id for agency in agencies}
    templates = []
    for event, agency_id in rows:
        templates.append(dict(
            title=event.title, date=event.date.date().isoformat(), location=(event.location or '').strip(),
            category=event.category if event.category in categories else None,
            participant_type=event.participant_type if event.participant_type in ('Volunteer', 'Mixed', 'External') else None,
            slots=event.slots if 0 < (event.slots or 0) <= max_slots else None,
            sdg_ids=sorted(goal.id for goal in event.sdgs),
            agency_id=agency_id if agency_id in allowed else None))
    return templates


def _posting_suggestions(title, record, hints, defaults):
    """Keep inferred choices separate from values explicitly supplied by the unit."""
    import re
    from app.catalogue import category_choices
    from app.models.event import SdgGoal

    labeled = hints.get('labeled', set())
    suggestions = {}

    def suggest(key, value):
        if key not in defaults and key not in labeled:
            suggestions[key] = [str(value)]

    estimate = hints.get('estimate', '')
    if re.fullmatch(r'[1-9][0-9]{0,8}', estimate):
        suggest('slots', estimate)
        suggest('participant_type', 'Volunteer')
    if hints.get('partnership_status'):
        suggestions['pr.partnership_status'] = [hints['partnership_status']]

    # Use fixed public wording. Never copy free text from internal work plans.
    topics = [
        (r'reading (?:workshops?|day|clinics?)|literacy (?:program|workshops?)',
         'Education & Literacy', 4, 'Help participants practice reading and build literacy skills.'),
        (r'tree planting|reforestation', 'Environment', 15,
         'Help plant trees and restore local green spaces.'),
        (r'health screening|medical mission', 'Health & Wellness', 3,
         'Support the team during a community health activity.'),
    ]
    text = f"{title or ''} {record.get('expected_services', '')}"
    matches = [topic for topic in topics if re.search(r'\b(?:' + topic[0] + r')\b', text, re.I)]
    if len(matches) == 1:
        _, category, number, description = matches[0]
        if defaults.get('category', [category]) == [category] and (
                'category' not in labeled or 'category' in defaults):
            if category in category_choices():
                suggest('category', category)
            goal = SdgGoal.query.filter_by(number=number).first()
            if goal:
                suggest('sdg_ids', goal.id)
            suggest('description', description)
    if title and not matches and (estimate or record.get('expected_services')):
        suggest('description', f'Join the volunteer team for {title}.')
    return suggestions


def posting_defaults(proposal, *, suggestions=None):
    import json
    from app.models.event import SdgGoal
    from app.services.hub_documents import private_file
    from app.services.proposal_record import capture_proposal

    document = proposal.document or {}
    path = private_file(document.get('path'))
    if not path:
        return {}
    try:
        hints = {}
        record, fields, _, readable = capture_proposal(
            path.read_bytes(), document['name'], posting=True, posting_hints=hints)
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
    if readable and suggestions is not None:
        suggestions.update(_posting_suggestions(proposal.title, record, hints, defaults))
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


def published_activity(proposal):
    from app.models.event import Event
    return db.session.query(HubActivityLink.id).join(Event, Event.id == HubActivityLink.event_id).filter(
        HubActivityLink.proposal_id == proposal.id, HubActivityLink.proposal_version == proposal.version,
        HubActivityLink.campus_id == proposal.campus_id, Event.lifecycle_status == 'approved')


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
    proposal = approved_proposal(proposal_id, current_user.campus_id, version, lock=True)
    if proposal is None:
        raise ValueError('This proposal is not approved for your campus. Prepare an activity from an approved proposal.')
    if published_activity(proposal).first():
        raise ValueError('An activity is already posted for this proposal. Open it in Activities.')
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
    if published_activity(proposal).first():
        raise ValueError('An activity is already posted for this proposal. Open it in Activities.')
    return proposal
