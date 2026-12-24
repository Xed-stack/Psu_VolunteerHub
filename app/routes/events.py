"""
Events Routes for PSU Volunteer Hub
=====================================
Manages event listings, registrations, and the volunteer dashboard.
"""
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, current_app, jsonify)
from flask_login import login_required, current_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import func
from sqlalchemy.orm import joinedload, selectinload, with_expression
from sqlalchemy.exc import SQLAlchemyError
from app.models import db
from app.campuses import campus_query
from app.models.event import (Event, Registration, Campus,
                             ExternalParticipant, capacity_query, occupied_slots)
from app.models.policy import ParticipationAgreementRevision
from app.recommendation.engine import get_recommendations, bootstrap_from_event
from app.utils.decorators import role_required
from app.models.notification import Notification, notify_campus_coordinators
from app.utils.audit import log_activity
from app.ui import internal_path
from datetime import datetime
from app.services.activity_workflow import local_now
from app.services import volunteer_schedule
from calendar import Calendar

events_bp = Blueprint('events', __name__, url_prefix='')

EXTERNAL_LINK_MAX_AGE = 60 * 60 * 24 * 30


def _listing_query():
    """Preserve allowed multi-value listing filters in internal return links.

    Return context is displayed only through the validated shared Back helper.
    """
    values = {key: request.args.getlist(key)
              for key in ('page', 'search', 'category', 'campus', 'campus_mode', 'available') if key in request.args}
    destination = internal_path(request.args.get('return_to'))
    if destination:
        values['return_to'] = destination
    return values


def volunteer_suggestions(now, commit=False):
    matches, _ = _volunteer_choices(now, commit)
    return matches


def _volunteer_choices(now, commit):
    joined = Registration.query.filter(Registration.user_id == current_user.id,
        Registration.status != 'cancelled').with_entities(Registration.event_id)
    candidates = capacity_query(Event.query).filter(
        Event.date > now, Event.lifecycle_status == 'approved', Event.slots > 0,
        ~Event.id.in_(joined)).options(joinedload(Event.campus),
        selectinload(Event.required_skills_rel)).order_by(Event.date, Event.id).all()
    available = [event for event in candidates if event.slots_remaining() > 0]
    matches = get_recommendations(current_user.profile, available, top_n=3,
                                  campus_id=current_user.campus_id, commit=commit)
    return matches, available[:3] if not matches else []


def _reserve_registration_write():
    # SQLite ignores row locks. Reserve its writer before testing capacity.
    if request.method == 'POST' and db.engine.dialect.name == 'sqlite':
        conn = db.session.connection()
        if not conn.connection.driver_connection.in_transaction:
            conn.exec_driver_sql('BEGIN IMMEDIATE')


@events_bp.app_template_global()
def volunteer_status(registration):
    if registration.event and registration.event.lifecycle_status == 'cancelled':
        return 'Activity cancelled'
    if registration.status == 'cancelled':
        return 'Withdrawn'
    if registration.certificate_eligible:
        return 'Completed'
    return 'Confirmed' if registration.status == 'completed' else (registration.status or 'pending').title()


def _review_version(event, registration, action):
    from app.models.audit import AuditLog
    from app.services.activity_workflow import schedule_version
    from itsdangerous import URLSafeSerializer

    identity = None
    if registration:
        acceptance = db.session.query(func.max(AuditLog.id)).filter_by(
            action='participation_agreement_accepted', target_type='Registration',
            target_id=registration.id).scalar()
        identity = [registration.id, registration.status, str(registration.policy_accepted_at), acceptance]
    signer = URLSafeSerializer(current_app.secret_key, salt='volunteer-review')
    review = [action, current_user.get_id(), schedule_version(event), identity]
    if action == 'join':
        review.append((event.location or '').strip())
    return signer.dumps(review)


def _withdrawal_review(registration_id, **scope):
    query = Registration.query.filter_by(id=registration_id, **scope)
    if request.method == 'POST':
        event_id = query.with_entities(Registration.event_id).first_or_404()[0]
        Event.query.filter_by(id=event_id).populate_existing().with_for_update().first_or_404()
        query = query.populate_existing().with_for_update()
    registration = query.first_or_404()
    version = _review_version(registration.event, registration, 'withdraw')
    if request.method == 'POST' and request.form.get('review_version') != version:
        abort(409, description='The registration or schedule changed. Review it again before withdrawing.')
    return registration, version


def _cancellation_state(registration, now=None):
    from app.services.activity_workflow import local_now
    deadline = registration.event.cancellation_deadline or registration.event.date
    available = (registration.status in ('pending', 'confirmed') and not registration.attendance_record
                 and registration.event.lifecycle_status == 'approved' and (now or local_now()) < deadline)
    message = 'You may withdraw directly before the deadline.'
    if not available:
        message = ('This activity has been cancelled.' if registration.event.lifecycle_status == 'cancelled' else
                   'You have already withdrawn from this activity.' if registration.status == 'cancelled' else
                   'Withdrawal is unavailable after attendance is recorded.' if registration.attendance_record else
                   'The withdrawal deadline has passed.' if (now or local_now()) >= deadline else
                   'This registration is no longer eligible for withdrawal.')
    return {'can_request': available, 'code': 'available' if available else 'unavailable',
            'message': message, 'deadline': deadline}


def _opportunity_state(event, registration=None, now=None, registration_status=None):
    """Choose opportunity label: existing signup, started, full, or available.

    Any supplied non-cancelled status shows registered before date/capacity
    checks. Display status is not authorization; join route rechecks on POST.
    """
    remaining = event.slots_remaining()
    if registration is not None:
        registration_status = registration.status or 'pending'
    if event.lifecycle_status == 'cancelled':
        code, label = 'closed', 'Activity cancelled'
    elif registration_status is not None and registration_status != 'cancelled':
        code, label = 'registered', 'Registered'
    elif event.date <= (now or local_now()):
        code, label = 'closed', 'Registration closed'
    elif event.slots > 0 and remaining <= 0:
        code, label = 'full', 'Full'
    else:
        code, label = 'available', 'Registration open'
    return {'code': code, 'label': label, 'remaining': remaining}


def _agreement_for(event):
    """Choose event-specific consent text, latest active policy, or default text.

    Return version alongside body so registration can record accepted wording.
    """
    if event.participation_agreement_text:
        return {'title': 'Event Participation Agreement',
                'body': event.participation_agreement_text,
                'version': event.participation_agreement_version or 'event'}
    revision = ParticipationAgreementRevision.query.filter_by(
        is_active=True).order_by(ParticipationAgreementRevision.published_at.desc()).first()
    return ({'title': revision.title, 'body': revision.body, 'version': revision.version}
            if revision else {
                'title': 'Event Participation Agreement',
                'version': 'system-default',
                'body': ('By joining this activity, I commit to participate, follow PSU '
                         'guidelines, and withdraw before the withdrawal deadline if I cannot attend.'),
            })


def _external_token(registration):
    """Sign registration ID for guest management with external-registration salt.

    Signature detects tampering; payload is not encrypted. Possession grants
    access to that registration without a PSU account, so treat link as private.
    """
    serializer = URLSafeTimedSerializer(
        current_app.config['SECRET_KEY'], salt='external-registration')
    return serializer.dumps({'registration_id': registration.id})


def _external_registration_from_token(token):
    """Verify guest link signature/30-day age, then require an external signup.

    Invalid, expired, deleted, or non-external registration links are rejected;
    caller converts signature errors to unavailable-page response.
    """
    serializer = URLSafeTimedSerializer(
        current_app.config['SECRET_KEY'], salt='external-registration')
    payload = serializer.loads(token, max_age=EXTERNAL_LINK_MAX_AGE)
    registration_id = payload.get('registration_id') if isinstance(payload, dict) else None
    registration = db.session.get(Registration, registration_id)
    if registration is None or not registration.is_external:
        raise BadSignature('Unknown external registration')
    return registration


def _external_cancellation_available(registration):
    return _cancellation_state(registration)['can_request']


def _upsert_external_participant(id_number, campus_id, name=None, contact_number=None,
                                 address=None, email=None, sex=None):
    """Find guest by ID number under row lock, or create one without committing.

    Reuse existing guest only if prior registrations belong exclusively to
    requesting campus, preventing cross-campus personal-data changes. Fill
    missing optional fields only; never overwrite existing values or clear
    them with blanks. Flush assigns ID; caller creates signup and commits.
    """
    id_number = (id_number or '').strip()
    participant = ExternalParticipant.query.filter_by(
        id_number=id_number).with_for_update().first()
    if not campus_id:
        abort(403)
    if participant is not None:
        registrations = Registration.query.join(Event).filter(
            Registration.external_participant_id == participant.id)
        if (not registrations.filter(Event.campus_id == campus_id).first()
                or registrations.filter(db.or_(
                    Event.campus_id != campus_id, Event.campus_id.is_(None))).first()):
            abort(403)
    if participant is None:
        participant = ExternalParticipant(id_number=id_number)
        db.session.add(participant)
    # Optional fields: populate when provided, never overwrite with blanks.
    if name and not participant.name:
        participant.name = name.strip()
    if contact_number and not participant.contact_number:
        participant.contact_number = contact_number.strip()
    if address and not participant.address:
        participant.address = address.strip()
    if email and not participant.email:
        participant.email = email.strip()
    if sex and not participant.sex:
        participant.sex = sex
    db.session.flush()
    return participant


@events_bp.route('/opportunities')
def opportunities():
    try:
        return _opportunities()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Could not load opportunities')
        return render_template('events/unavailable.html', retry=True), 503


def _opportunities():
    """List upcoming positive-capacity activities, nine per page, soonest first.

    Validate official campus include/exclude choices; invalid scope returns
    no rows and HTTP 400. Exclude mode retains unassigned-campus activities.
    Apply category/title/description search; full activities can still appear
    with their full label. Fetch counts and viewer signup state in SQL to avoid
    per-card queries. Listing filters do not authorize registration writes.
    """
    page = request.args.get('page', 1, type=int)
    per_page = 9
    query, upcoming_query, filters = opportunity_filters()
    filter_error = filters['filter_error']
    upcoming_count, filtered_count = db.session.query(
        upcoming_query.with_entities(func.count(Event.id)).scalar_subquery(),
        query.with_entities(func.count(Event.id)).scalar_subquery()).one()
    query = capacity_query(query).options(joinedload(Event.campus))
    if current_user.is_authenticated and current_user.role == 'volunteer':
        query = query.order_by((Event.campus_id == current_user.campus_id).desc())
    query = query.order_by(Event.date.asc(), Event.id.asc())
    if current_user.is_authenticated and current_user.role == 'volunteer':
        status = db.select(func.coalesce(Registration.status, 'pending')).where(
            Registration.user_id == current_user.id, Registration.event_id == Event.id).correlate(Event).scalar_subquery()
        query = query.options(with_expression(Event.viewer_registration_status, status),
                              with_expression(Event.viewer_schedule_conflict,
                                              volunteer_schedule.listing_conflict(current_user.id)))
    pagination = query.paginate(page=page, per_page=per_page, error_out=False, count=False)
    pagination.total = filtered_count
    events = pagination.items
    # Categories come from all stored events, independently of current filters.
    categories = [row[0] for row in db.session.query(
        Event.category).distinct().order_by(Event.category).all() if row[0]]
    registered_event_ids = {event.id for event in events
                            if event.viewer_registration_status not in (None, 'cancelled')}
    return render_template('volunteer/Volunteer_opportunities.html',
                           events=events, **filters,
                           categories=categories,
                           current_page=pagination.page,
                           total_pages=pagination.pages,
                           total_count=pagination.total,
                           selected_status='upcoming',
                           registered_event_ids=registered_event_ids,
                           opportunity_states={event.id: _opportunity_state(
                               event, now=filters['now'], registration_status=event.viewer_registration_status)
                               for event in events},
                           listing_query=_listing_query(), upcoming_count=upcoming_count,
                           first_result=(pagination.page - 1) * per_page + 1 if pagination.total else 0,
                           last_result=min(pagination.page * per_page, pagination.total)), 400 if filter_error else 200


@events_bp.route('/opportunities/<int:event_id>')
def opportunity_detail(event_id):
    """Show one activity with capacity and signed-in volunteer's signup state.

    Public read access; authenticated registration remains a separate route.
    """
    event = capacity_query(Event.query).options(joinedload(Event.campus)).filter(
        Event.id == event_id, Event.lifecycle_status.in_(('approved', 'cancelled'))).first()
    if event is None:
        return render_template('events/unavailable.html'), 404
    registration = None
    if current_user.is_authenticated and current_user.role == 'volunteer':
        registration = Registration.query.filter_by(
            user_id=current_user.id, event_id=event.id).first()
    return render_template(
        'events/opportunity_detail.html', event=event, registration=registration,
        opportunity_state=_opportunity_state(event, registration),
        overlaps=(volunteer_schedule.conflicts(event, current_user.id)
                  if current_user.is_authenticated and current_user.role == 'volunteer'
                  and event.lifecycle_status == 'approved' and event.date > local_now() else []),
        listing_query=_listing_query())


@events_bp.get('/registrations/<int:registration_id>/calendar.ics')
@login_required
@role_required('volunteer')
def registration_calendar(registration_id):
    registration = Registration.query.filter_by(
        id=registration_id, user_id=current_user.id, status='confirmed').first_or_404()
    event = registration.event
    if not event or event.lifecycle_status != 'approved' or event.date <= local_now():
        abort(404)
    response = current_app.response_class(volunteer_schedule.calendar_file(event),
                                          mimetype='text/calendar')
    response.headers['Content-Disposition'] = f'attachment; filename="psu-activity-{event.id}.ics"'
    response.headers['Cache-Control'] = 'private, no-store'
    return response


@events_bp.route('/opportunities/register/<int:event_id>', methods=['GET', 'POST'])
@login_required
@role_required('volunteer')
def register_for_event(event_id):
    """Show consent on GET; confirm volunteer signup on validated POST.

    Lock event and existing signup on POST before date/slot checks. Occupied
    slots count confirmed/completed registrations; pending rows do not consume
    this count. Refuse started events and non-cancelled duplicates. A cancelled
    row can be restored instead of inserting a second signup.

    Require participation consent plus NDA consent when configured; store UTC
    acceptance times and exact policy versions. Queue audit, empty-profile
    bootstrap, and campus notifications with signup, then commit together.
    """
    try:
        result = _join(event_id)
        if request.method == 'POST' and request.headers.get('X-Volunteer-Join') == '1':
            if getattr(result, 'location', None):
                return jsonify(destination=result.location)
            flash('Please review the participation requirements and confirm again.', 'error')
            return jsonify(destination=url_for('events.register_for_event', event_id=event_id, **_listing_query()))
        return result
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Registration response unavailable')
        if request.headers.get('X-Volunteer-Join') == '1':
            return jsonify(error='Registration could not be confirmed.'), 503
        flash('We could not confirm the result. Check your registration before joining again.', 'error')
        return redirect(url_for('events.opportunity_detail', event_id=event_id, **_listing_query()))


def _join(event_id):
    _reserve_registration_write()
    event = (Event.query.filter_by(id=event_id).populate_existing().with_for_update().first() if request.method == 'POST'
             else capacity_query(Event.query).options(joinedload(Event.campus)).filter_by(id=event_id).first())
    if event is None:
        return render_template('events/unavailable.html'), 404
    listing_query = _listing_query()
    details_url = url_for('events.opportunity_detail', event_id=event.id, **listing_query)
    if event.lifecycle_status != 'approved' or event.date <= local_now():
        flash('Registration is closed because this activity has started or is no longer available.', 'error')
        return redirect(details_url)
    agreement = _agreement_for(event)
    if agreement is None:
        flash('This activity cannot accept registrations until its participation agreement is published.', 'error')
        return redirect(details_url)
    existing_query = Registration.query.filter_by(user_id=current_user.id, event_id=event_id)
    existing = (existing_query.populate_existing().with_for_update() if request.method == 'POST' else existing_query).first()
    if existing and existing.status != 'cancelled':
        flash('You are already registered for this event.', 'warning')
        return redirect(details_url)
    if request.method == 'POST':
        from app.services.roster_identity import registration_capacity
        duplicate, occupied = registration_capacity(event.id, current_user.email)
        if duplicate:
            flash('This email is already on the roster. Contact the activity coordinator to review your registration.', 'warning')
            return redirect(details_url)
        remaining = event.slots - occupied
    else:
        remaining = event.slots_remaining()
    if event.slots > 0 and remaining <= 0:
        flash('No available slots for this event.', 'error')
        return redirect(details_url)
    errors = {}
    version = _review_version(event, existing, 'join')
    deadline = event.cancellation_deadline or event.date
    accepted_agreement = request.method == 'POST' and request.form.get('accept_agreement') == 'yes'
    accepted_nda = request.method == 'POST' and request.form.get('accept_nda') == 'yes'
    if request.method == 'POST':
        if request.form.get('review_version') != version:
            message = 'Review the current location, schedule and withdrawal deadline before joining.'
            if request.headers.get('X-Volunteer-Join') == '1':
                flash(message, 'error')
                return redirect(url_for('events.register_for_event', event_id=event.id, **_listing_query()))
            errors['accept_agreement'] = message
            accepted_agreement = accepted_nda = False
        elif (request.form.get('agreement_version', agreement['version']) != agreement['version']
                or event.nda_required and request.form.get('nda_version', event.nda_version or '') != (event.nda_version or '')):
            errors['accept_agreement'] = 'Requirements changed. Review the current agreements and confirm again.'
            accepted_agreement = accepted_nda = False
        elif not accepted_agreement:
            errors['accept_agreement'] = 'Accept the Participation Agreement to join.'
        if event.nda_required and not accepted_nda:
            errors['accept_nda'] = 'Accept the Non-Disclosure Agreement to join.'
    if request.method == 'GET' or errors:
        return render_template(
            'events/registration_consent.html', event=event, agreement=agreement,
            overlaps=volunteer_schedule.conflicts(event, current_user.id),
            review_version=version, withdrawal_open=local_now() < deadline,
            external=False, errors=errors, accepted_agreement=accepted_agreement,
            accepted_nda=accepted_nda, listing_query=listing_query), 400 if errors else 200
    if existing:
        existing.status = 'confirmed'
        existing.policy_accepted_at = datetime.utcnow()
        existing.policy_version = agreement['version']
        existing.nda_accepted_at = datetime.utcnow() if event.nda_required else None
        existing.nda_version = event.nda_version if event.nda_required else None
        registration = existing
        success_message = f'Your registration has been restored for {event.title}.'
    else:
        registration = Registration(user_id=current_user.id, event_id=event_id,
            status='confirmed', policy_accepted_at=datetime.utcnow(),
            policy_version=agreement['version'],
            nda_accepted_at=datetime.utcnow() if event.nda_required else None,
            nda_version=event.nda_version if event.nda_required else None)
        db.session.add(registration)
        success_message = f'You have joined {event.title}. Your registration is confirmed.'
    db.session.flush()
    log_activity('participation_agreement_accepted', registration,
                 {'event_id': event.id, 'version': agreement['version']})
    if event.nda_required:
        log_activity('nda_accepted', registration, {'event_id': event.id, 'version': event.nda_version})
    bootstrap_from_event(current_user, event, commit=False)
    notify_campus_coordinators(
        event.campus_id,
        title=f'New registration: {event.title}',
        message=f'{current_user.name or current_user.email} registered for '
                f'"{event.title}".',
        notification_type='registration',
        related_event_id=event.id, commit=False)
    registration_id = registration.id
    db.session.commit()
    flash(success_message, 'success')
    return redirect(url_for('workspace.registration', registration_id=registration_id, **listing_query))


@events_bp.route('/registrations/<int:registration_id>/cancel', methods=['GET', 'POST'])
@login_required
@role_required('volunteer')
def cancel_registration(registration_id):
    _reserve_registration_write()
    registration, version = _withdrawal_review(registration_id, user_id=current_user.id)
    state = _cancellation_state(registration)
    if not state['can_request']:
        flash(state['message'], 'error')
        return render_template('workspace/registration.html', registration=registration,
                               withdrawal=state, can_withdraw=False, now=local_now()), 409
    if request.method == 'GET':
        return render_template('workspace/withdraw.html', registration=registration, review_version=version)
    try:
        registration.status = 'cancelled'
        log_activity('volunteer_withdrawn', registration, {'event_id': registration.event_id})
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash('We could not confirm withdrawal. Check the current status before trying again.', 'error')
        return redirect(url_for('workspace.registration', registration_id=registration_id,
                                return_to=request.args.get('return_to')))
    flash('You have withdrawn. Your place is available to another volunteer.', 'success')
    from app.ui import linked_url
    return redirect(linked_url('workspace.registration', registration_id=registration.id))


@events_bp.route('/volunteer_dash')
@login_required
@role_required('volunteer')
def volunteer_dash():
    from app.routes.notifications import notification_links
    now = local_now()
    try:
        recommendations, open_activities = _volunteer_choices(now, commit=True)
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.exception('Volunteer recommendations unavailable')
        recommendations = None
        open_activities = []
    registrations = Registration.query.filter_by(user_id=current_user.id).join(Event).filter(
        Event.lifecycle_status == 'approved', Registration.status.in_(('pending', 'confirmed')),
        Event.date > now).options(joinedload(Registration.event)).order_by(Event.date, Registration.id)
    upcoming = registrations.limit(5).all()
    updates = Notification.query.filter_by(user_id=current_user.id).options(joinedload(Notification.event)).order_by(
        Notification.is_read, Notification.created_at.desc(), Notification.id.desc()).limit(3).all()
    first_commitment = upcoming[0].event.date if upcoming else now
    year = request.args.get('calendar_year', first_commitment.year, type=int) or first_commitment.year
    month = request.args.get('calendar_month', first_commitment.month, type=int) or first_commitment.month
    if month < 1 or month > 12 or not 1 <= year <= 9998:
        year, month = now.year, now.month
    month_start = datetime(year, month, 1)
    month_end = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)
    active_calendar = registrations.filter(Event.date >= month_start, Event.date < month_end).all()
    events_by_day = {}
    for registration in active_calendar:
        if registration.event.date.year == year and registration.event.date.month == month:
            events_by_day.setdefault(registration.event.date.day, []).append(registration)
    calendar_weeks = Calendar(firstweekday=0).monthdayscalendar(year, month)
    previous_year, previous_month = (year - 1, 12) if month == 1 else (year, month - 1)
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    return render_template('workspace/volunteer.html', upcoming=upcoming, updates=updates,
                           update_links=notification_links(updates),
                           next_withdrawal=_cancellation_state(upcoming[0], now) if upcoming else None,
                           recommendations=recommendations, open_activities=open_activities,
                           calendar_year=year, calendar_month=month,
                           calendar_month_name=datetime(year, month, 1).strftime('%B %Y'),
                           calendar_weeks=calendar_weeks, calendar_events=events_by_day,
                           previous_calendar=(previous_year, previous_month),
                           next_calendar=(next_year, next_month))


def _dismiss_first_use_guide():
    """Save authenticated user's UTC guide-dismissal time, then JSON or role redirect."""
    current_user.first_use_guide_dismissed_at = datetime.utcnow()
    db.session.commit()
    if request.accept_mimetypes.best == 'application/json':
        return {'dismissed': True}
    dashboards = {
        'volunteer': 'events.volunteer_dash',
        'coordinator': 'coordinator.coordinator_dash',
        'director': 'director.director_dash',
        'admin': 'admin.admin_dash',
    }
    return redirect(url_for(dashboards.get(current_user.role, 'events.volunteer_dash')))


@events_bp.route('/guide/dismiss', methods=['POST'])
@login_required
def dismiss_first_use_guide():
    """Persist an authenticated user's decision to skip or finish the guide."""
    return _dismiss_first_use_guide()


@events_bp.route('/volunteer_dash/guide/dismiss', methods=['POST'])
@login_required
@role_required('volunteer')
def dismiss_volunteer_first_use_guide():
    """Compatibility route for the former volunteer-only guide."""
    return _dismiss_first_use_guide()


@events_bp.route('/event/<int:event_id>/join', methods=['GET', 'POST'])
def event_join(event_id):
    """Redirect retired public join links to sign-in, never create a signup here."""
    event = db.session.get(Event, event_id)
    if event is None:
        return render_template('events/unavailable.html'), 404
    return redirect(url_for(
        'auth.login', next=url_for('events.register_for_event', event_id=event.id)))


@events_bp.route('/external/registrations/<token>')
def external_registration_manage(token):
    """Show only guest registration authorized by valid signed management link.

    Invalid/expired links share HTTP 404 response. Compute cancellation
    availability without changing attendance, signup, or request records.
    """
    try:
        registration = _external_registration_from_token(token)
    except (BadSignature, SignatureExpired):
        return render_template('events/external_registration_unavailable.html'), 404
    return render_template(
        'events/external_registration_manage.html',
        registration=registration,
        token=token,
        review_version=_review_version(registration.event, registration, 'withdraw'),
        can_cancel=_external_cancellation_available(registration),
        withdrawal=_cancellation_state(registration),
    )


@events_bp.route('/external/registrations/<token>/cancel', methods=['POST'])
def external_registration_cancel(token):
    try:
        registration = _external_registration_from_token(token)
    except (BadSignature, SignatureExpired):
        return render_template('events/external_registration_unavailable.html'), 404
    _reserve_registration_write()
    registration, _ = _withdrawal_review(registration.id)
    state = _cancellation_state(registration)
    if not state['can_request']:
        return render_template('events/external_registration_manage.html', token=token,
                               registration=registration, withdrawal=state, can_cancel=False), 409
    try:
        registration.status = 'cancelled'
        log_activity('external_withdrawn', registration, {'event_id': registration.event_id})
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash('We could not confirm withdrawal. Check the current status before trying again.', 'error')
        return redirect(url_for('events.external_registration_manage', token=token))
    flash('You have withdrawn from the activity.', 'success')
    return redirect(url_for('events.external_registration_manage', token=token))


def opportunity_filters():
    campuses = campus_query().order_by(func.lower(Campus.name), Campus.name, Campus.id).all()
    available_campuses = {campus.id for campus in campuses}
    raw_campuses = [value.strip() for value in request.args.getlist('campus') if value.strip()]
    requested_campuses = request.args.getlist('campus', type=int)
    selected_campuses = set(requested_campuses) & available_campuses
    campus_mode = request.args.get('campus_mode', 'include')
    filter_error = None
    if len(requested_campuses) != len(raw_campuses) or not set(requested_campuses) <= available_campuses:
        filter_error = 'Some campus choices are unavailable. Choose campuses from the list and apply filters again.'
    if campus_mode not in ('include', 'exclude'):
        filter_error = 'Choose whether to show only or exclude the selected campuses, then apply filters again.'
        campus_mode = 'include'
    category = (request.args.get('category', type=str) or '').strip() or None
    search = (request.args.get('search', type=str) or '').strip()[:200] or None
    now = local_now()
    query = Event.query.filter(Event.date >= now, Event.slots > 0, Event.lifecycle_status == 'approved')
    upcoming_query = query
    if filter_error:
        query = query.filter(db.false())
    elif selected_campuses:
        if campus_mode == 'exclude':
            query = query.filter(db.or_(Event.campus_id.is_(None),
                                       Event.campus_id.notin_(selected_campuses)))
        else:
            query = query.filter(Event.campus_id.in_(selected_campuses))
    if category:
        query = query.filter(Event.category == category)
    if search:
        query = query.filter(Event.title.icontains(search, autoescape=True)
                             | Event.description.icontains(search, autoescape=True))
    available = current_user.is_authenticated and current_user.role == 'volunteer' and request.args.get('available') == '1'
    if available:
        joined = db.select(Registration.id).where(
            Registration.user_id == current_user.id, Registration.event_id == Event.id,
            func.coalesce(Registration.status, 'pending') != 'cancelled').correlate(Event).exists()
        query = query.filter(Event.date > now, Event.slots > occupied_slots(), ~joined,
                             ~volunteer_schedule.listing_conflict(current_user.id))
    return query, upcoming_query, dict(
        campuses=campuses, selected_campuses=sorted(selected_campuses), campus_mode=campus_mode,
        filter_error=filter_error, selected_category=category, search_query=search, now=now,
        available=available, has_filters=bool(search or category or raw_campuses or filter_error or available))
