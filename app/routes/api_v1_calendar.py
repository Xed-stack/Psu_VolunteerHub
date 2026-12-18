"""Role-scoped React calendar DTO and same-origin calendar shell."""
from flask import (Blueprint, abort, jsonify, redirect, render_template,
                   request, url_for)
from flask_login import current_user

from app.models import db
from app.models.event import Campus, Event
from app.services.activity_workflow import local_now
from app.ui import staff_vite_entry


api_v1_calendar_bp = Blueprint('api_v1_calendar', __name__, url_prefix='/api/v1')
calendar_workspace_bp = Blueprint('calendar_workspace', __name__, url_prefix='/workspaces')


def _error(message, status):
    response = jsonify(error=message,
        sign_in_url=url_for('auth.login') if status == 401 else None)
    response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Vary'] = 'Cookie'
    return response


def _workspace_url(year, month, day=None, campus_id=None, category=''):
    values = {'year': year, 'month': month}
    if day:
        values['day'] = day
    if campus_id:
        values['campus_id'] = campus_id
    if category:
        values['category'] = category
    return url_for('calendar_workspace.calendar', **values)


@calendar_workspace_bp.get('/calendar')
def calendar():
    return _calendar_shell()


def _calendar_shell():
    if not current_user.is_authenticated:
        return redirect(url_for('auth.login', next=request.full_path))
    if current_user.role not in ('coordinator', 'director', 'admin'):
        abort(403)
    now = local_now()
    return render_template('workspaces/react_calendar.html',
        ui_page_title='Calendar', vite_entry=staff_vite_entry('ui/calendar/main.tsx'), default_year=now.year,
        default_month=now.month, campus_id=current_user.campus_id if current_user.role == 'coordinator' else None)


@api_v1_calendar_bp.get('/workspaces/calendar')
def workspace_calendar():
    if not current_user.is_authenticated:
        return _error('Sign in to view this calendar.', 401)
    if current_user.role not in ('coordinator', 'director', 'admin'):
        return _error('This calendar is not available for this account.', 403)

    from app.routes.coordinator import _campus_calendar
    from app.routes.director import _director_calendar
    from app.reports import resolve_campus

    role = current_user.role
    now = local_now()
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    day = request.args.get('day', type=int)
    category = request.args.get('category', '').strip()
    if role == 'coordinator':
        campus_id = current_user.campus_id
        if not campus_id:
            return _error('Your account is not assigned to a campus.', 403)
        context = _campus_calendar(campus_id, year, month, day=day, category=category)
        categories = [row[0] for row in db.session.query(Event.category).filter(
            Event.campus_id == campus_id, Event.category.isnot(None)).distinct().order_by(Event.category).all()]
        campuses = []
    else:
        campus_id = resolve_campus(request.args.get('campus_id'))
        context = _director_calendar(year, month, campus_id, category, day=day)
        categories = [row[0] for row in db.session.query(Event.category).filter(
            Event.category.isnot(None)).distinct().order_by(Event.category).all()]
        campuses = [{'id': row.id, 'name': row.name}
                    for row in Campus.query.order_by(Campus.name).all()]

    selected_day = context['calendar_selected_day']
    year, month = context['calendar_year'], context['calendar_number']
    selected_campus_name = (db.session.get(Campus, campus_id).name if campus_id else None)

    from app.models.workspace import FormDraft
    from app.models.simple_hub import DepartmentProposal
    from app.services.hub_activity import posting_url
    draft_query = FormDraft.query.filter(FormDraft.key.startswith('activity:new'))
    if role == 'coordinator':
        draft_query = draft_query.filter_by(campus_id=campus_id)
    drafts = []
    for row in draft_query.order_by(FormDraft.updated_at.desc()).limit(25).all():
        payload = row.payload or {}
        def draft_value(name):
            value = payload.get(name)
            return (value[0] if value else '') if isinstance(value, list) else (value or '')
        proposal_id = payload.get('_hub_proposal_id')
        proposal = db.session.get(DepartmentProposal, proposal_id) if proposal_id else None
        can_resume = role == 'coordinator' and row.user_id == current_user.id
        drafts.append(dict(id=row.id, reference=f'Draft #{row.id}',
            title=draft_value('title') or 'New activity', date=draft_value('date'),
            campus=(db.session.get(Campus, row.campus_id).name if row.campus_id else 'Not assigned'),
            unit=(proposal.department_name if proposal else 'Not recorded'),
            can_resume=can_resume,
            resume_url=((posting_url(payload) if proposal_id
                         else url_for('workspace.create_activity', step=1)) if can_resume else None)))

    # The compact screen starts the week on Sunday; the shared context is Monday-first.
    weeks = [[week[6], *week[:6]] for week in context['calendar_weeks']]

    def event_payload(event, return_day=None):
        return dict(id=event.id, title=event.title,
            date=event.date.isoformat() if event.date else None,
            end_date=event.end_date.isoformat() if event.end_date else None,
            status=event.lifecycle_status, category=event.category,
            location=event.location or None,
            campus=(event.campus.name if event.campus else 'Unassigned Campus'),
            sdgs=[dict(number=goal.number, name=goal.name) for goal in event.sdgs],
            detail_url=url_for('workspace.activity', event_id=event.id,
                return_to=_workspace_url(year, month, return_day, campus_id, category)))

    days = {}
    for day_number, events in context['calendar_events'].items():
        days[str(day_number)] = [event_payload(event, int(day_number)) for event in events]
    selected_events = [event_payload(event, selected_day) for event in context['calendar_selected_events']]
    previous = _month_target(year, month, -1)
    following = _month_target(year, month, 1)

    response = jsonify(role=role,
        scope=dict(campus_id=campus_id,
            campus_name=(selected_campus_name or 'All Campuses') if role in ('director', 'admin')
                        else (current_user.campus.name if current_user.campus else 'Assigned Campus')),
        year=year, month=month, month_label=context['calendar_month'],
        month_short=context['calendar_month_short'], weekdays=['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'],
        weeks=weeks, days=days, selected_day=selected_day, drafts=drafts,
        selected_label=context['calendar_selected_label'], selected_events=selected_events,
        today_day=context['calendar_today_day'], total=context['calendar_event_total'],
        event_days=context['calendar_event_days'], categories=categories, campuses=campuses,
        category=category, campus_filter=campus_id,
        previous_url=_workspace_url(*previous, campus_id=campus_id, category=category) if previous else None,
        next_url=_workspace_url(*following, campus_id=campus_id, category=category) if following else None,
        today_url=_workspace_url(now.year, now.month, campus_id=campus_id, category=category))
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Vary'] = 'Cookie'
    return response


def _month_target(year, month, direction):
    if direction < 0:
        return ((year - 1, 12) if month == 1 else (year, month - 1)) if (year, month) != (1, 1) else None
    return ((year + 1, 1) if month == 12 else (year, month + 1)) if (year, month) != (9999, 12) else None
