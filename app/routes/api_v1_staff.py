"""Role-scoped support screens for the prototype-mapped staff workspace."""
from flask import Blueprint, abort, jsonify, request, url_for
from flask_login import current_user, login_required

from app.models import db
from app.models.event import Campus
from app.models.workspace import PartnerAgency
from app.services.activity_workflow import local_now


api_v1_staff_bp = Blueprint('api_v1_staff', __name__, url_prefix='/api/v1')


def _response(**payload):
    response = jsonify(payload)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Vary'] = 'Cookie'
    return response


@api_v1_staff_bp.get('/workspaces/staff/partners')
@login_required
def partners():
    if current_user.role != 'coordinator' or not current_user.campus_id:
        abort(403)
    from app.routes.workspace import describe_agency

    today = local_now().date()
    search = request.args.get('q', '').strip()[:200]
    status = request.args.get('moa_status', '').strip()
    if status not in ('', 'active', 'pending', 'none'):
        abort(400, description='Choose a listed MOA status.')
    directory = [describe_agency(row, today) for row in PartnerAgency.query.filter_by(
        campus_id=current_user.campus_id).order_by(PartnerAgency.name, PartnerAgency.id).all()]
    summary = dict(total=len(directory), active=sum(row.moa_status == 'active' for row in directory),
                   pending=sum(row.moa_status != 'active' for row in directory))
    agencies = [row for row in directory if not status or row.moa_status == status]
    if search:
        needle = search.casefold()
        agencies = [row for row in agencies if needle in (row.name + ' ' + row.contact_name + ' ' +
                    (row.email or '')).casefold()]
    selected = None
    record = request.args.get('record', type=int)
    if request.args.get('record') and not record:
        abort(400, description='Choose a valid partner record.')
    if record:
        agency = next((row for row in directory if row.id == record), None)
        if agency is None:
            abort(404)
        selected = dict(id=agency.id, name=agency.name, contact_name=agency.contact_name,
            email=agency.email, phone=agency.phone, status=agency.status_label,
            agreements=[dict(id=item.id, reference=item.reference,
                valid_from=item.valid_from.isoformat(), valid_until=item.valid_until.isoformat(),
                state=('Active' if item.valid_from <= today <= item.valid_until else
                       'Upcoming' if item.valid_from > today else 'Expired'),
                document_url=url_for('workspace.moa', agency_id=agency.id,
                                     agreement_id=item.id))
                for item in sorted(agency.agreements, key=lambda row: (row.valid_until, row.id), reverse=True)],
            edit_url=url_for('workspace.partner_new', agency_id=agency.id),
            agreement_url=url_for('workspace.agreement_new', agency_id=agency.id))
    page = max(1, request.args.get('page', 1, type=int))
    total = len(agencies)
    pages = max(1, (total + 24) // 25)
    page = min(page, pages)
    campus = db.session.get(Campus, current_user.campus_id)
    return _response(role=current_user.role, campus=campus.name if campus else 'Campus',
        search=search, status=status, page=page, pages=pages, total=total,
        summary=summary,
        agencies=[dict(id=row.id, name=row.name, contact_name=row.contact_name,
            status=row.status_label, moa_status=row.moa_status,
            active_reference=row.active_reference, agreement_count=row.agreement_count,
            validity=getattr(row, 'validity', None),
            url=url_for('workspace.partners', record=row.id))
            for row in agencies[(page - 1) * 25:page * 25]],
        selected=selected, create_url=url_for('workspace.partner_new'))


@api_v1_staff_bp.get('/workspaces/staff/aop')
@login_required
def aop_workspace():
    if current_user.role not in ('coordinator', 'director', 'admin'):
        abort(403)
    from app.annual_goals import selected_year
    from app.models.annual_plan import AnnualGoalProposal, AnnualTarget
    from app.routes.goals import campus_scope
    from app.services import aop_goals

    from app.reports import ReportError
    try:
        year = selected_year(request.args.get('year'))
    except ReportError as exc:
        abort(400, description=str(exc))
    campus_id = campus_scope()
    if current_user.role == 'coordinator' and not campus_id:
        abort(403)
    parents, children = aop_goals.dataset(year)
    campuses = Campus.query.order_by(Campus.name).all() if current_user.role in ('director', 'admin') else []
    q = request.args.get('q', '').strip()[:200]
    progress_status = request.args.get('progress_status', '').strip()
    record = request.args.get('record', type=int)
    if request.args.get('record') and (record is None or record < 1):
        abort(400, description='Choose a valid AOP goal.')
    rows = []
    summary = dict(target=0, completed=0, remaining=0, committed=0, campuses=0)
    if current_user.role == 'director':
        from app.services.aop_presentation import director_list, STATUSES
        cards, totals, _ = director_list(parents, children, campus_id)
        if progress_status not in ('', *STATUSES):
            abort(400, description='Choose a listed progress status.')
        for card in cards:
            goal = card['goal']
            if q and q.casefold() not in (goal.indicator.name + ' ' +
                    (goal.indicator.definition or '')).casefold():
                continue
            if progress_status and card['status'] != progress_status:
                continue
            result = card['result']
            rows.append(dict(id=goal.id, code=goal.indicator.code,
                title=goal.indicator.name, description=goal.indicator.definition or '',
                target=result['target'], completed=result['completed'], remaining=result['remaining'],
                committed=card['committed'], status=STATUSES[card['status']],
                rate=card['rate'], url=url_for('goals.workspace', year=year,
                    campus=campus_id or '', record=goal.id)))
        summary = totals
    else:
        rows = [dict(id=goal.id, code=goal.indicator.code, title=goal.indicator.name,
            description=goal.indicator.definition or '', target=(goal.target_value if campus_id is None
                else aop_goals.progress(goal, children, campus_id)['target']),
            completed=aop_goals.progress(goal, children, campus_id)['completed'],
            remaining=aop_goals.progress(goal, children, campus_id)['remaining'],
            committed=sum(int(child.target_value) for child in children
                if child.director_target_id == goal.id and
                (campus_id is None or child.campus_id == campus_id)),
            status=('Target Met' if not aop_goals.progress(goal, children, campus_id)['remaining']
                    else 'Activities Remaining'),
            rate=(round(aop_goals.progress(goal, children, campus_id)['completed'] * 100 /
                        aop_goals.progress(goal, children, campus_id)['target'], 1)
                  if aop_goals.progress(goal, children, campus_id)['target'] else None),
            url=url_for('goals.workspace', year=year, campus=campus_id or '', record=goal.id))
            for goal in parents if not q or q.casefold() in
                (goal.indicator.name + ' ' + (goal.indicator.definition or '')).casefold()]
        summary = dict(target=sum(row['target'] for row in rows),
            completed=sum(row['completed'] for row in rows),
            remaining=sum(row['remaining'] for row in rows),
            committed=sum(row['committed'] for row in rows), campuses=len(campuses))
    campus = db.session.get(Campus, campus_id) if campus_id else None
    editor = None
    drafts = []
    if current_user.role == 'director':
        draft_rows = AnnualGoalProposal.query.filter_by(workflow_kind='director_goal',
            status='draft', campus_id=None).order_by(AnnualGoalProposal.created_at.desc()).all()
        drafts = [dict(id=item.id, title=item.payload.get('title') or 'Untitled goal',
            url=url_for('goals.workspace', year=year, goal_draft=item.id)) for item in draft_rows]
        requested_draft = request.args.get('goal_draft', type=int)
        if request.args.get('goal_draft'):
            draft = next((item for item in draft_rows if item.id == requested_draft), None)
            if draft is None:
                abort(404)
            target = db.session.get(AnnualTarget, draft.published_target_id) if draft.published_target_id else None
            editor = dict(url=url_for('goals.edit', proposal_id=draft.id), version=draft.version,
                target_version=target.version if target else None,
                values=draft.payload)
        elif request.args.get('edit_goal') == '1' and not record:
            editor = dict(url=url_for('goals.edit'), version=None, target_version=None, values=dict(year=year))
    elif request.args.get('goal_draft') or request.args.get('edit_goal'):
        abort(403)
    selected = next((row for row in rows if row['id'] == record), None) if record else None
    if record and selected is None:
        abort(404)
    if selected:
        goal = next(goal for goal in parents if goal.id == record)
        progress = aop_goals.progress(goal, children, campus_id)
        selected.update(
            starts=goal.start_date.isoformat() if goal.start_date else None,
            ends=goal.end_date.isoformat() if goal.end_date else None,
            activities=[dict(id=item['event'].id, title=item['event'].title,
                state=item['state'], url=url_for('workspace.activity', event_id=item['event'].id))
                for item in progress['activities']],
            commitments=[dict(id=child.id, campus=child.campus.name, target=child.target_value,
                link_url=url_for('goals.workspace', year=year, campus=campus_id or '',
                    record=record, link_campus=child.campus_id)
                    if current_user.role in ('coordinator', 'director') else None)
                for child in progress['commitments']],
            edit_url=url_for('goals.workspace', year=year, campus=campus_id or '', record=record,
                edit_goal=1) if current_user.role == 'director' else None,
            commitment_form=None)
        if current_user.role == 'director' and request.args.get('edit_goal') == '1':
            proposal = AnnualGoalProposal.query.filter_by(published_target_id=goal.id,
                workflow_kind='director_goal').one()
            values = proposal.payload if proposal.status == 'draft' else dict(year=year,
                title=goal.indicator.name, description=goal.indicator.definition or '',
                target_value=int(goal.target_value), start_date=goal.start_date.isoformat(),
                end_date=goal.end_date.isoformat())
            editor = dict(url=url_for('goals.edit', target_id=goal.id), version=proposal.version,
                target_version=goal.version, values=values)
        if current_user.role == 'coordinator':
            draft = AnnualGoalProposal.query.filter_by(workflow_kind='campus_commitment',
                director_target_id=record, campus_id=campus_id).first()
            selected['commitment_form'] = dict(
                url=url_for('goals.commitment', target_id=record),
                goal_version=goal.version, version=draft.version if draft else None,
                target=draft.payload.get('target_value') if draft else None,
                note=draft.payload.get('note') if draft else None)
        if request.args.get('link_campus'):
            if current_user.role not in ('coordinator', 'director'):
                abort(403)
            from app.models.event import Event
            from app.pagination import paginate
            link_campus = request.args.get('link_campus', type=int)
            child = next((item for item in progress['commitments'] if item.campus_id == link_campus), None)
            if not child:
                abort(404)
            version = AnnualGoalProposal.query.filter_by(published_target_id=child.id,
                workflow_kind='campus_commitment').one().version
            candidates = paginate(Event.query.filter_by(campus_id=child.campus_id).order_by(
                Event.date.desc(), Event.id.desc()), parameter='link_page')
            linked = {item.event_id for item in child.activity_mappings}
            def link_option(item):
                state = aop_goals.activity_state(item, goal)
                return dict(id=item.id, title=item.title, state=state, linked=item.id in linked,
                            allowed=item.id in linked or state in ('Completed', 'Not Yet Completed'))
            def link_page(page):
                return url_for('goals.workspace', year=year, campus=campus_id or '', record=record,
                               link_campus=child.campus_id, link_page=page)
            selected['link_form'] = dict(
                campus=child.campus.name, goal_version=goal.version, version=version,
                url=url_for('goals.link_activities', target_id=record, campus=child.campus_id,
                            page=candidates.page),
                items=[link_option(item) for item in candidates.items],
                previous_url=link_page(candidates.prev_num) if candidates.has_prev else None,
                next_url=link_page(candidates.next_num) if candidates.has_next else None)
    return _response(role=current_user.role, year=year, campus_id=campus_id,
        campus_name=campus.name if campus else None, campuses=[dict(id=row.id, name=row.name) for row in campuses],
        q=q, progress_status=progress_status, rows=rows, selected_goal=selected, summary=summary,
        goal_editor=editor, goal_drafts=drafts,
        create_url=url_for('goals.workspace', year=year, edit_goal=1) if current_user.role == 'director' else None,
        history_url=url_for('goals.details', history=1, year=year, campus=campus_id or ''),
        csv_url=url_for('goals.details', year=year, campus=campus_id or '', export='csv'),
        pdf_url=url_for('goals.details', year=year, campus=campus_id or '', export='pdf'))


@api_v1_staff_bp.get('/workspaces/staff/management')
@login_required
def management():
    if current_user.role not in ('director', 'admin'):
        abort(403)
    from app.models.simple_hub import CallMemorandum, ImplementingUnit
    from app.services.hub_calendar import configured
    from app.services.hub_reports import deadline_for
    configuration = []
    now = local_now()
    try:
        db.session.execute(db.text('SELECT 1'))
        status = 'Connected'
        memo = CallMemorandum.query.filter_by(year=now.year, status='released').order_by(
            CallMemorandum.id.desc()).first()
        calendar = configured()
        deadline = deadline_for(None, now.year, (now.month - 1) // 3 + 1)
        configuration = [
            dict(label='Extension Agenda', value=(memo.planning_reference_id
                if memo and memo.planning_verified else 'Planning reference not configured')),
            dict(label='Implementing unit directory', value=f'{ImplementingUnit.query.count()} recorded units'),
            dict(label='Reporting deadline', value=deadline['label']),
            dict(label='University calendar', value=calendar.reference if calendar else 'University calendar not configured'),
        ]
    except Exception:
        db.session.rollback()
        status = 'Unavailable'
    return _response(role=current_user.role, database_status=status, configuration=configuration, actions=[
        dict(label='Manage accounts', url=url_for('admin.admin_dash')),
        dict(label='Skills and activity categories', url=url_for('catalogue.index')),
        dict(label='Imports', url=url_for('workspace.imports')),
        dict(label='System settings', url=url_for('admin.settings')),
    ])


@api_v1_staff_bp.get('/workspaces/staff/help')
@login_required
def help_workspace():
    if current_user.role not in ('coordinator', 'director', 'admin'):
        abort(403)
    from app.help_center import help_context
    context = help_context(request.args.get('slug'))
    return _response(role=context['help_role'], query=context['help_query'],
        groups=context['help_groups'], total=context['help_total'],
        article=context['article'], actions=context['help_actions'],
        related=context['related_topics'])
