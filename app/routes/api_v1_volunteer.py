"""Read-only JSON DTOs for the compact prototype's volunteer journeys."""
from flask import Blueprint, jsonify, request, url_for
from flask_login import current_user
from sqlalchemy import func
from sqlalchemy.orm import joinedload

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
                registration_url=url_for('workspace.registration', registration_id=registration.id)
                if registration and state['code'] == 'registered' else None,
                register_url=url_for('events.register_for_event', event_id=event.id)
                if state['code'] == 'available' else None)


@api_v1_volunteer_bp.get('/dashboard')
def dashboard():
    error = _guard()
    if error:
        return error
    now = local_now()
    registrations = Registration.query.filter_by(user_id=current_user.id).all()
    verified = db.session.query(func.count(Attendance.id)).join(
        Registration, Attendance.registration_id == Registration.id).join(
        Event, Event.id == Registration.event_id).filter(
        Registration.user_id == current_user.id, Registration.status.in_(('confirmed', 'completed')),
        Attendance.event_id == Event.id, Attendance.status == 'present',
        Event.lifecycle_status == 'approved').scalar() or 0
    upcoming = [r for r in registrations if r.event and r.event.date and r.event.date > now
                and r.event.lifecycle_status == 'approved' and r.status in ('confirmed', 'pending')]
    upcoming.sort(key=lambda row: (row.event.date, row.id))
    from app.routes.events import volunteer_suggestions
    from sqlalchemy.exc import SQLAlchemyError
    try:
        recommended = volunteer_suggestions(now)
    except SQLAlchemyError:
        db.session.rollback()
        recommended = None
    response = jsonify(
        identity=dict(name=current_user.name, role=current_user.role,
                      campus=current_user.campus.name if current_user.campus else None,
                      sex=current_user.sex),
        account_label='Active' if registrations else 'New Account',
        registration_count=len(registrations), verified_count=verified,
        upcoming_count=len(upcoming),
        calendar=[_event_row(r.event, r) for r in upcoming[:5] if r.event],
        recommendations_available=recommended is not None,
        recommended=[_event_row(item['event']) for item in recommended or []])
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_volunteer_bp.get('/opportunities')
def opportunities():
    error = _guard()
    if error:
        return error
    from app.routes.events import opportunity_filters
    query, _, filters = opportunity_filters()
    error = filters['filter_error']
    if error:
        return _error(error, 400)
    query = capacity_query(query)
    if current_user.campus_id:
        query = query.order_by((Event.campus_id == current_user.campus_id).desc())
    events = query.order_by(Event.date.asc(), Event.id.asc()).limit(50).all()
    joined = {r.event_id: r for r in Registration.query.filter(
        Registration.user_id == current_user.id, Registration.event_id.in_([e.id for e in events]))}
    served = db.session.query(func.count(Attendance.id)).join(
        Registration, Attendance.registration_id == Registration.id).join(
        Event, Event.id == Registration.event_id).filter(
        Registration.status != 'cancelled', Attendance.event_id == Event.id,
        Event.lifecycle_status == 'approved', Attendance.status == 'present').scalar() or 0
    selected_id = request.args.get('event', type=int)
    selected = next((e for e in events if e.id == selected_id), None)
    response = jsonify(
        open_count=len(events), served=served,
        campuses=[dict(id=c.id, name=c.name) for c in filters['campuses']],
        categories=sorted({e.category for e in events if e.category}),
        activities=[_event_row(e, joined.get(e.id)) for e in events],
        selected=_event_row(selected, joined.get(selected.id)) if selected else None,
        sign_in_url=url_for('auth.login'))
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_volunteer_bp.get('/registrations')
def registrations():
    error = _guard()
    if error:
        return error
    from app.routes.events import _cancellation_state, volunteer_status
    query = Registration.query.filter_by(user_id=current_user.id)
    if 'event_id' in request.args:
        event_id = request.args.get('event_id', type=int)
        if not event_id:
            return _error('Choose an activity.', 400)
        query = query.filter_by(event_id=event_id)
    rows = query.options(joinedload(Registration.event).joinedload(Event.campus),
                         joinedload(Registration.attendance_record)).order_by(
        Registration.registered_at.desc(), Registration.id.desc()).all()
    selected_id = request.args.get('id', type=int)
    selected = next((r for r in rows if r.id == selected_id), None)
    def row_data(r):
        event = r.event
        state = _cancellation_state(r)
        attendance = r.attendance_record
        return dict(id=r.id, reference=f'REG-{r.id:04d}', title=event.title if event else 'Activity unavailable',
                    date=event.date.isoformat() if event and event.date else None,
                    campus=event.campus.name if event and event.campus else None,
                    event_id=r.event_id, activity_cancelled=event.lifecycle_status == 'cancelled',
                    status=r.status, status_label=volunteer_status(r), attendance=attendance.status if attendance else 'Not recorded',
                    can_withdraw=state['can_request'], withdrawal_message=state['message'],
                    withdraw_url=url_for('events.cancel_registration', registration_id=r.id) if state['can_request'] else None,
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
