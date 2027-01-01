"""Staff React workspaces served inside the PSU navigation shell."""
from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.models import db
from app.models.simple_hub import HubActivityLink
from app.services.activity_workflow import local_now
from app.ui import staff_vite_entry
from app.utils.decorators import roles_required


workspaces_bp = Blueprint('workspaces', __name__, url_prefix='/workspaces')


@workspaces_bp.route('/compact-preview')
@login_required
@roles_required('director', 'admin', 'coordinator')
def compact_preview():
    """Isolated React port of the approved compact shell while parity work continues."""
    _campus_scope()
    response = render_template('workspaces/compact_preview.html',
        vite_entry=staff_vite_entry('ui/compact/main.tsx'))
    return response


def _campus_scope():
    if current_user.role == 'coordinator':
        return current_user.campus_id or abort(403)
    return None


def _home_context(year, campus_id, quarter=0):
    """Real records behind the Stitch-style Home template; no invented states."""
    from app.models.event import Campus
    from app.models.user import User
    from app.models.simple_hub import ProposalCall, DepartmentProposal, ProposalMasterlist
    from app.services import hub_analytics, hub_reports, hub_tracking

    filters = hub_analytics.parse_filters({'year': str(year), 'quarter': str(quarter)})
    live = hub_analytics.live_metrics(filters, campus_id, include_views=False)
    endorsed = hub_analytics.endorsed_metrics(filters, campus_id)
    comparison = hub_analytics.comparison_metrics(filters, campus_id, live, endorsed)
    needs = hub_analytics.needs_attention_metrics(filters, campus_id, live, endorsed)
    feed = hub_tracking.feed(current_user, limit=50)
    queues = feed[:6]

    proposals = DepartmentProposal.query.join(ProposalCall).filter(
        hub_tracking.call_cycle() == year).all()
    masterlists = ProposalMasterlist.query.join(ProposalCall).filter(
        hub_tracking.call_cycle() == year).all()
    coordinators = {row.campus_id: row.name for row in User.query.filter_by(
        role='coordinator').all() if row.campus_id}
    commitments = {row['campus']: row['note'] for row in comparison['commitments']}
    reporting = {row['campus']: row['value'] for row in needs['reporting_completeness']}
    pending = {}
    for item in feed:
        name = item['state']['campus']
        if name and name != 'University' and name not in pending:
            pending[name] = item['state']['next_action']

    campus_rows = []
    for campus in Campus.query.order_by(Campus.name).all():
        records = [row for row in proposals if row.campus_id == campus.id]
        units = {row.college or row.department or row.department_name or row.raw_unit_name
                 for row in records}
        masters = [row for row in masterlists if row.campus_id == campus.id]
        master = max(masters, key=lambda row: (row.version, row.id), default=None)
        campus_rows.append(dict(
            campus=campus.name,
            coordinator=coordinators.get(campus.id, 'Not recorded'),
            submission=commitments.get(campus.name, 'Not recorded'),
            unit_coverage=f'{len(units)} unit(s) recorded' if units else 'Not recorded',
            proposals=len(records),
            accepted=sum(row.status == 'accepted' for row in records),
            masterlist=master.status.replace('_', ' ').title() if master else 'Not recorded',
            reporting=reporting.get(campus.name, 'Not recorded'),
            next_action=pending.get(campus.name, 'No pending action')))
    own_name = (db.session.get(Campus, campus_id).name if campus_id else None)
    own_row = next((row for row in campus_rows if row['campus'] == own_name), None)
    # Campus-scoped roles see only their campus; the Director sees every campus.
    visible_rows = ([own_row] if own_row else []) if campus_id else campus_rows
    return dict(comparison=comparison, queues=queues, campus_rows=campus_rows,
                own_row=own_row, visible_rows=visible_rows,
                incomplete_count=len(needs.get('incomplete', [])),
                deadline=hub_reports.deadline_for(campus_id, year, quarter or None),
                campuses=[{'id': row.id, 'name': row.name} for row in
                          Campus.query.order_by(Campus.name).all()],
                campus_name=(db.session.get(Campus, campus_id).name
                             if campus_id else 'University-Wide'))


@workspaces_bp.route('/home')
@login_required
@roles_required('director', 'admin', 'coordinator')
def home():
    from app.models.event import Campus
    campus_id = _campus_scope()
    year = request.args.get('year', local_now().year, type=int)
    if current_user.role == 'director' and not 2000 <= year <= 9998:
        abort(400, description='Choose a year from 2000 to 9998.')
    quarter = request.args.get('quarter', 0, type=int)
    if current_user.role == 'director' and 'quarter' not in request.args:
        quarter = (local_now().month - 1) // 3 + 1
    if quarter not in (0, 1, 2, 3, 4):
        quarter = 0
    is_director = current_user.role in ('director', 'admin')
    if campus_id is None and is_director:
        requested = request.args.get('campus_id', type=int)
        if current_user.role == 'director' and request.args.get('campus_id') and (
                not requested or not db.session.get(Campus, requested)):
            abort(400, description='Choose a listed campus.')
        if requested and db.session.get(Campus, requested):
            campus_id = requested
    context = _home_context(year, campus_id, quarter)
    if not is_director:
        from app.services.coordinator_home import overview
        context['coordinator_home'] = overview(campus_id, year, quarter)
    elif current_user.role == 'director':
        from app.services.director_home import overview, replacement_updates
        context['replacement_updates'] = list(replacement_updates(current_user.id, campus_id, year, quarter))
        context['director_home'] = overview(campus_id, year, quarter, context['comparison'])
    elif current_user.role == 'admin':
        from app.services import hub_reports, hub_tracking
        context.update(cycle_years=hub_reports.reporting_years(year, local_now().year, campus_id),
                       call_published=hub_tracking.call_published(year))
    order = request.args.get('task_order')
    if current_user.role in ('director', 'coordinator'):
        queue = context[current_user.role + '_home']['queue']
        queue.sort(key=lambda item: item['created_at'], reverse=order != 'oldest')
    template = ('workspaces/director_home.html' if current_user.role == 'director' else
                'workspaces/home.html' if is_director else 'workspaces/coordinator_home.html')
    return render_template(template, ui_page_title='Home',
        campus_id=campus_id, year=year, quarter=quarter, is_director=is_director,
        **context)


@workspaces_bp.route('/annual')
@login_required
@roles_required('director', 'admin', 'coordinator')
def annual():
    campus_id = _campus_scope()
    default_tab = 'call'
    tab = request.args.get('tab', default_tab)
    if tab not in ('call', 'submissions', 'masterlist'):
        abort(400, description='Choose a listed proposal workspace.')
    return render_template('workspaces/react_annual.html', ui_page_title='Annual Proposals',
        vite_entry=staff_vite_entry('ui/proposals/main.tsx'), initial_tab=tab,
        initial_record=request.args.get('record', type=int),
        default_year=request.args.get('year', local_now().year, type=int))


@workspaces_bp.route('/activities')
@login_required
@roles_required('director', 'admin', 'coordinator')
def activities():
    campus_id = _campus_scope()
    detail_tabs = {'details', 'participants', 'attendance', 'documents', 'results'}
    tab = request.args.get('tab')
    if request.args.get('view') != 'react' and tab in detail_tabs and request.args.get('record'):
        link = db.get_or_404(HubActivityLink, request.args.get('record', type=int))
        if campus_id is not None and link.campus_id != campus_id:
            abort(403)
        if link.event is None:
            abort(404)
        return redirect(url_for('workspaces.activities', tab='all', record=link.event_id,
            year=link.event.date.year, detail='summary' if tab == 'details' else tab))

    return_to = request.args.get('return_to', '')
    if (len(return_to) > 2048 or '\\' in return_to or any(ord(char) < 32 for char in return_to)
            or not return_to.startswith(url_for('calendar_workspace.calendar') + '?')):
        return_to = ''
    return render_template('workspaces/react_activities.html', ui_page_title='Activities',
        vite_entry=staff_vite_entry('ui/activities/main.tsx'), calendar_return=return_to,
        default_year=request.args.get('year', local_now().year, type=int))


@workspaces_bp.route('/reports')
@login_required
@roles_required('director', 'admin', 'coordinator')
def reports():
    campus_id = _campus_scope()
    tab = request.args.get('tab', 'reports')
    if tab == 'consolidation' and campus_id is not None:
        abort(403)
    now = local_now()
    year = request.args.get('year', now.year, type=int)
    quarter = request.args.get('quarter', (now.month - 1) // 3 + 1, type=int)
    if tab in ('analytics', 'brief'):
        if not 2000 <= year <= 9998:
            year = now.year
        if quarter not in range(5):
            quarter = (now.month - 1) // 3 + 1
        return render_template('workspaces/react_analytics.html',
            activity_nav_year=year,
            ui_page_title='Executive Brief' if tab == 'brief' else 'Analytics',
            vite_entry=staff_vite_entry('ui/analytics/main.tsx'), year=year, quarter=quarter)
    if tab not in ('reports', 'consolidation'):
        abort(400, description='Choose a listed reports workspace.')
    return render_template('workspaces/react_reports.html', ui_page_title='Reports',
        vite_entry=staff_vite_entry('ui/reports/main.tsx'), year=year, quarter=quarter)
