"""Read-only JSON DTOs for the compact prototype's volunteer journeys."""
from flask import Blueprint, jsonify, request, url_for
from flask_login import current_user
from sqlalchemy import func

from app.models import db
from app.models.event import Attendance, Campus, Event, Registration, capacity_query
from app.models.user import User
from app.services.activity_workflow import local_now

api_v1_volunteer_bp = Blueprint('api_v1_volunteer', __name__, url_prefix='/api/v1/volunteer')


def _error(message, status):
    response = jsonify(error=message, sign_in_url=url_for('auth.login') if status == 401 else None)
    response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    return response


def _guard():
    if not current_user.is_authenticated:
        return _error('Sign in to view this workspace.', 401)
    if current_user.role != 'volunteer':
        return _error('This workspace is only available for volunteer accounts.', 403)
    return None


def _event_row(event, registration=None, state=None):
    from app.routes.events import _opportunity_state
    state = state or _opportunity_state(event, registration)
    campus = db.session.get(Campus, event.campus_id)
    return dict(id=event.id, reference=f'EVT-{event.id:04d}', title=event.title,
                date=event.date.isoformat() if event.date else None,
                campus=campus.name if campus else 'Unassigned',
                location=event.location or '', category=event.category or '',
                slots=event.slots, remaining=state['remaining'], capacity=f"{event.slots - state['remaining']} / {event.slots}",
                state=state['label'], state_code=state['code'],
                detail_url=url_for('events.opportunity_detail', event_id=event.id),
                register_url=url_for('events.register_for_event', event_id=event.id))


@api_v1_volunteer_bp.get('/dashboard')
def dashboard():
    error = _guard()
    if error:
        return error
    now = local_now()
    registrations = Registration.query.filter_by(user_id=current_user.id).all()
    verified = db.session.query(func.count(Attendance.id)).join(
        Registration, Attendance.registration_id == Registration.id).filter(
        Registration.user_id == current_user.id, Attendance.status == 'present').scalar() or 0
    upcoming = [r for r in registrations if r.event and r.event.date and r.event.date > now
                and r.status in ('confirmed', 'pending')]
    candidates = capacity_query(Event.query).filter(
        Event.lifecycle_status == 'approved', Event.date >= now, Event.slots > 0)
    if current_user.campus_id:
        candidates = candidates.order_by((Event.campus_id == current_user.campus_id).desc())
    recommended = candidates.order_by(Event.date.asc(), Event.id.asc()).limit(3).all()
    response = jsonify(
        identity=dict(name=current_user.name, role=current_user.role,
                      campus=current_user.campus.name if current_user.campus else None,
                      sex=current_user.sex),
        account_label='Active' if registrations else 'New Account',
        registration_count=len(registrations), verified_count=verified,
        upcoming_count=len(upcoming),
        calendar=[_event_row(r.event, r) for r in upcoming[:6] if r.event],
        recommended=[_event_row(e) for e in recommended])
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_volunteer_bp.get('/opportunities')
def opportunities():
    error = _guard()
    if error:
        return error
    now = local_now()
    campus = request.args.get('campus', '').strip()
    category = request.args.get('category', '').strip()
    query = capacity_query(Event.query).filter(
        Event.lifecycle_status == 'approved', Event.date >= now, Event.slots > 0)
    if campus.isdigit():
        query = query.filter(Event.campus_id == int(campus))
    if category:
        query = query.filter(Event.category == category)
    events = query.order_by(Event.date.asc(), Event.id.asc()).limit(50).all()
    served = db.session.query(func.count(Attendance.id)).filter(
        Attendance.status == 'present').scalar() or 0
    selected_id = request.args.get('event', type=int)
    selected = next((e for e in events if e.id == selected_id), None)
    response = jsonify(
        open_count=len(events), served=served,
        campuses=[dict(id=c.id, name=c.name) for c in Campus.query.order_by(Campus.name).all()],
        categories=sorted({e.category for e in events if e.category}),
        activities=[_event_row(e) for e in events],
        selected=_event_row(selected) if selected else None,
        sign_in_url=url_for('auth.login'))
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_volunteer_bp.get('/registrations')
def registrations():
    error = _guard()
    if error:
        return error
    from app.routes.events import _cancellation_state
    rows = Registration.query.filter_by(user_id=current_user.id).order_by(
        Registration.registered_at.desc(), Registration.id.desc()).all()
    selected_id = request.args.get('id', type=int)
    selected = next((r for r in rows if r.id == selected_id), None)
    def row_data(r):
        event = r.event
        state = _cancellation_state(r)
        attendance = r.attendance_record
        return dict(id=r.id, reference=f'REG-{r.id:04d}', title=event.title if event else 'Activity unavailable',
                    date=event.date.isoformat() if event and event.date else None,
                    campus=db.session.get(Campus, event.campus_id).name if event and db.session.get(Campus, event.campus_id) else None,
                    status=r.status, attendance=attendance.status if attendance else 'Not recorded',
                    can_withdraw=state['can_request'], withdrawal_message=state['message'],
                    withdraw_url=url_for('events.cancel_registration', registration_id=r.id),
                    detail_url=url_for('workspace.registration', registration_id=r.id))
    response = jsonify(registrations=[row_data(r) for r in rows],
                       selected=row_data(selected) if selected else None)
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_volunteer_bp.post('/profile/sex')
def update_sex():
    error = _guard()
    if error:
        return error
    sex = (request.get_json(silent=True) or {}).get('sex') or request.form.get('sex', '')
    sex = str(sex).strip().lower()
    if sex not in ('male', 'female', 'prefer_not_to_say'):
        return _error('Select a valid sex response.', 400)
    current_user.sex = sex
    db.session.commit()
    response = jsonify(ok=True, sex=sex)
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_volunteer_bp.get('/profile')
def profile():
    error = _guard()
    if error:
        return error
    response = jsonify(
        name=current_user.name, email=current_user.email, sex=current_user.sex,
        campus=current_user.campus.name if current_user.campus else None,
        campus_id=current_user.campus_id,
        college=current_user.college_affiliation or '',
        interests=[i.name for i in current_user.interests],
        skills=[s.name for s in current_user.skills],
        sex_url=url_for('api_v1_volunteer.update_sex'),
        name_url=url_for('volunteer.change_name'),
        campus_url=url_for('volunteer.change_campus'),
        profile_url=url_for('volunteer.profile_page'))
    response.headers['Cache-Control'] = 'no-store'
    return response
