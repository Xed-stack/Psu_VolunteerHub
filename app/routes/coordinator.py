"""
Coordinator Routes for PSU Volunteer Hub
==========================================
Manages event creation, attendance tracking, and coordinator dashboard.
"""
import os
import uuid
import zipfile
from calendar import Calendar, monthrange
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app, Response, abort, send_from_directory, jsonify
from flask_login import login_required, current_user
from sqlalchemy.orm import selectinload, joinedload
from sqlalchemy import insert, update, case, or_
from sqlalchemy.exc import SQLAlchemyError
from app.pagination import paginate, report_page
from app.models import db
from app.models.event import (ActivityCategory, Event, EventAnnouncement,
                              Registration, Attendance, Campus, Milestone,
                              CancellationRequest, SdgGoal, capacity_query, ExternalParticipant)
from app.utils.decorators import role_required, roles_required
from app.models.notification import Notification, notify_campus_coordinators
from app.models.notification import notify
from app.utils.audit import log_activity
from app.models.user import SystemSetting, User, Skill
from app.recommendation.analytics import AnalyticsAggregator
from app.dashboard import summarize_report, resolve_period, dashboard_evidence, consolidate_attention, annual_plan_summary
from app.reports import (
    build_events_report, batched_events_report, render_csv, render_pdf, ReportError, parse_date_range)
from datetime import datetime, timedelta
from app.services.roster_identity import occupied_slots
from app.services.activity_workflow import (activity_edit_version, ATTENDANCE_HOURS, attendance_close, attendance_open,
                                            attendance_start, external_registration_open, local_now)

coordinator_bp = Blueprint('coordinator', __name__, url_prefix='')

EVENT_COVER_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp'}
EVENT_COVER_MAX_BYTES = 5 * 1024 * 1024
MILESTONE_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp', 'pdf', 'docx'}


def _max_event_slots():
    """Read configured slot ceiling, clamp to at least one; default to 100 if invalid."""
    setting = SystemSetting.query.filter_by(key='max_slots_per_event').first()
    try:
        return max(1, int(setting.value)) if setting else 100
    except (TypeError, ValueError):
        return 100


def _activity_categories():
    from app.catalogue import category_choices
    return category_choices()



def _selected_sdgs(form):
    """Resolve numeric submitted SDG IDs against stored catalogue, ordered by number.

    Ignore nonnumeric/unknown IDs; create/edit routes require at least one
    resolved selection when catalogue exists.
    """
    ids = [int(value) for value in form.getlist('sdg_ids') if value.isdigit()]
    return SdgGoal.query.filter(SdgGoal.id.in_(ids)).order_by(SdgGoal.number).all() if ids else []


def _activity_form_context(event=None, **context):
    """Supply category/SDG choices and slot ceiling without replacing caller overrides."""
    from app.catalogue import category_choices, skill_choices
    context.setdefault('categories', category_choices(event.category if event else None))
    context.setdefault('archived_category', event.category if event and event.category not in category_choices() else None)
    context.setdefault('skill_choices', skill_choices(event.required_skills_rel if event else ()))
    context.setdefault('sdgs', SdgGoal.query.order_by(SdgGoal.number).all())
    context.setdefault('max_slots', _max_event_slots())
    from app.routes.workspace import audience_departments
    context.setdefault('departments',audience_departments())
    from app.services.aop_goals import choices, linked_goal_ids, activity_link_version
    context.setdefault('aop_goals',choices(current_user.campus_id))
    context.setdefault('selected_aop_goals',linked_goal_ids(event) if event else [])
    if event:
        context['schedule_version'] = activity_edit_version(event)
        context['aop_version'] = activity_link_version(event, context['selected_aop_goals'])
    return context


def _attendance_state(event, now):
    if event.end_date is None:
        return {'kind': 'locked', 'label': 'End time not recorded · read-only', 'time': event.date}
    if event.lifecycle_status == 'cancelled':
        return {'kind': 'locked', 'label': 'Activity cancelled · read-only', 'time': event.date}
    if event.lifecycle_status != 'approved' or event.end_date <= event.date:
        return {'kind': 'locked', 'label': 'Attendance unavailable', 'time': event.date}
    if now < attendance_start(event):
        return {'kind': 'locked', 'label': 'Attendance opens', 'time': attendance_start(event)}
    if not attendance_open(event, now):
        return {'kind': 'closed', 'label': 'Attendance locked', 'time': attendance_close(event)}
    return {'kind': 'active', 'label': 'Attendance open', 'time': attendance_close(event)}


def _save_event_cover(file):
    """Validate cover extension, real image format, and 5 MB limit before saving.

    Store UUID filename under public event uploads; keep sanitized original
    name as metadata. Return relative path, or None for no file. This saves
    disk content only; caller separately saves event reference in database.
    """
    if not file or not file.filename:
        return None
    extension = secure_filename(file.filename).rsplit('.', 1)[-1].lower()
    if extension not in EVENT_COVER_EXTENSIONS:
        raise ValueError('Cover image must be JPEG, PNG, or WebP.')
    file.stream.seek(0, os.SEEK_END)
    size = file.stream.tell()
    file.stream.seek(0)
    if size > EVENT_COVER_MAX_BYTES:
        raise ValueError('Cover image must be 5 MB or smaller.')
    try:
        with Image.open(file.stream) as image:
            detected = (image.format or '').lower()
            image.verify()
    except (UnidentifiedImageError, OSError):
        raise ValueError('Cover image is not a valid image file.')
    finally:
        file.stream.seek(0)
    valid_formats = {'jpeg': {'jpg', 'jpeg'}, 'png': {'png'}, 'webp': {'webp'}}
    if extension not in valid_formats.get(detected, set()):
        raise ValueError('Cover image extension does not match its contents.')
    upload_dir = os.path.join(current_app.static_folder, 'uploads', 'events')
    os.makedirs(upload_dir, exist_ok=True)
    filename = f'{uuid.uuid4().hex}.{extension}'
    file.save(os.path.join(upload_dir, filename))
    return {
        'path': f'uploads/events/{filename}',
        'original_name': secure_filename(file.filename),
    }


def _validate_milestone(file):
    """Validate milestone size/type before private storage; rewind stream after checks.

    Images must decode and match extension. PDF check verifies %PDF- prefix;
    DOCX check verifies ZIP structure only, not full document contents.
    These format checks are not malware scanning. Return allowed extension.
    """
    extension = secure_filename(file.filename).rsplit('.', 1)[-1].lower()
    if extension not in MILESTONE_EXTENSIONS:
        raise ValueError('Milestones must be JPEG, PNG, WebP, PDF, or DOCX files.')
    file.stream.seek(0, os.SEEK_END)
    if file.stream.tell() > current_app.config['MILESTONE_MAX_BYTES']:
        raise ValueError('Milestone files must be 10 MB or smaller.')
    file.stream.seek(0)
    if extension in {'jpg', 'jpeg', 'png', 'webp'}:
        try:
            with Image.open(file.stream) as image:
                detected = (image.format or '').lower()
                image.verify()
        except (UnidentifiedImageError, OSError):
            raise ValueError('Milestone image is not valid.')
        allowed_extensions = {'jpg', 'jpeg'} if detected == 'jpeg' else {detected}
        if extension not in allowed_extensions:
            raise ValueError('Milestone filename does not match its image content.')
    elif extension == 'pdf' and not file.stream.read(5).startswith(b'%PDF-'):
        raise ValueError('Milestone file is not a valid PDF.')
    elif extension == 'docx' and not zipfile.is_zipfile(file.stream):
        raise ValueError('Milestone file is not a valid DOCX.')
    file.stream.seek(0)
    return extension


def _coordinator_campus_id():
    """Coordinator campus scope is always derived server-side, never from the
    request, so a forged ?campus_id= parameter cannot leak another campus."""
    campus_id = current_user.campus_id
    if not campus_id:
        abort(403)
    return campus_id


def _parse_event_schedule(form):
    """Parse start/optional end and derive cancellation deadline from whole days.

    Accept 0-365 days before start, default 2. End must follow start when
    supplied. Return (schedule, None) or (None, error); caller displays errors
    before writes. Start must be in the future and an end time is required.
    """
    try:
        start = datetime.fromisoformat(form.get('date', '').strip())
        end_raw = form.get('end_date', '').strip()
        end = datetime.fromisoformat(end_raw) if end_raw else None
    except ValueError:
        return None, 'Enter valid activity dates and times.'
    days_raw = form.get('cancellation_days', '2').strip()
    try:
        cancellation_days = int(days_raw)
    except ValueError:
        return None, 'Enter whole days before the activity for cancellations.'
    if not 0 <= cancellation_days <= 365:
        return None, 'Cancellation must close from 0 to 365 days before the activity.'
    deadline = start - timedelta(days=cancellation_days)
    if start.tzinfo or (end and end.tzinfo):
        return None, 'Use Philippine local time without a timezone suffix.'
    if start <= local_now() or end is None:
        return None, 'A future start and an end date/time are required.'
    if end and end <= start:
        return None, 'The end date and time must be after the start.'
    return (start, end, deadline), None


def _campus_calendar(campus_id, year=None, month=None, dashboard=False, day=None, category=''):
    """Group campus activities by start day in selected calendar month.

    Calendar scope is independent of performance-period selector. Invalid
    year/month falls back to current month; stop navigation at supported year
    limits. Dashboard links preserve query state and point to calendar anchor.
    """
    now = local_now()
    year, month = year or now.year, month or now.month
    if not 1 <= year <= 9999 or not 1 <= month <= 12:
        year, month = now.year, now.month
    end = datetime.max if (year, month) == (9999, 12) else (
        datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1))
    query = capacity_query(Event.query.options(joinedload(Event.campus), selectinload(Event.sdgs)).filter_by(
        campus_id=campus_id).filter(
        Event.date >= datetime(year, month, 1), Event.date <= end if end == datetime.max else Event.date < end))
    if category:
        query = query.filter(Event.category == category)
    by_day, links = {}, {}
    for event in query.order_by(Event.date, Event.id).all():
        by_day.setdefault(event.date.day, []).append(event)
        links[event.id] = url_for('workspace.activity', event_id=event.id,
                                  return_to=request.full_path.rstrip('?'))
    previous = ((year - 1, 12) if month == 1 else (year, month - 1)) if (year, month) != (1, 1) else None
    following = ((year + 1, 1) if month == 12 else (year, month + 1)) if (year, month) != (9999, 12) else None

    def month_url(value):
        """Build internal previous/next month link, or None at calendar boundary."""
        if value is None:
            return None
        query = request.args.to_dict(flat=False) if dashboard else {}
        query.update({'calendar_year' if dashboard else 'year': value[0],
                      'calendar_month' if dashboard else 'month': value[1]})
        if not dashboard and category:
            query['category'] = category
        if dashboard:
            query['_anchor'] = 'activity-calendar'
        return url_for('coordinator.coordinator_dash' if dashboard else 'coordinator.activity_calendar', **query)

    selected = day if day and 1 <= day <= monthrange(year, month)[1] else None
    return dict(calendar_weeks=Calendar(firstweekday=0).monthdayscalendar(year, month),
                calendar_events=by_day, calendar_month=datetime(year, month, 1).strftime('%B %Y'),
                calendar_year=year, calendar_number=month,
                previous_calendar_url=month_url(previous), next_calendar_url=month_url(following),
                calendar_event_links=links,
                calendar_selected_day=selected,
                calendar_selected_events=by_day.get(selected, []) if selected else [],
                calendar_today_day=now.day if (year, month) == (now.year, now.month) else None,
                calendar_today_url=url_for('coordinator.activity_calendar', year=now.year, month=now.month,
                                           category=category),
                calendar_now=now,
                calendar_month_short=datetime(year, month, 1).strftime('%b %Y'),
                calendar_selected_label=datetime(year, month, selected).strftime('%A, %B %d, %Y') if selected else '',
                calendar_event_total=sum(len(items) for items in by_day.values()),
                calendar_event_days=len(by_day))


@coordinator_bp.route('/coordinator_dash')
@login_required
@role_required('coordinator')
def coordinator_dash():
    _coordinator_campus_id()
    from app.ui import vite_entry
    if not request.args and vite_entry('ui/overview/main.tsx'):
        return redirect(url_for('workspaces.home'))
    from app.services.workspace_reports import legacy_report_url
    return redirect(legacy_report_url(dashboard=True))


@coordinator_bp.route('/coordinator/calendar')
@login_required
@role_required('coordinator')
def activity_calendar():
    """Render assigned-campus calendar through shared month-boundary rules."""
    campus_id = _coordinator_campus_id()
    category = request.args.get('category', '').strip()
    categories = [row[0] for row in db.session.query(Event.category).filter(
        Event.campus_id == campus_id, Event.category.isnot(None)).distinct().order_by(Event.category).all()]
    return render_template('coordinator/activity_calendar.html',
                           **_campus_calendar(campus_id, request.args.get('year', type=int),
                                              request.args.get('month', type=int),
                                              day=request.args.get('day', type=int), category=category),
                           selected_category=category, categories=categories,
                           campus_name=db.session.get(Campus, campus_id).name if campus_id else 'Assigned Campus')


@coordinator_bp.route('/coordinator/cancellation-requests', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def cancellation_requests():
    return redirect(url_for("workspace.activities"))


@coordinator_bp.route('/create_activity', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def create_activity():
    return redirect(url_for("workspace.create_activity", step=1))


@coordinator_bp.route('/coordinator/events/<int:event_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def edit_activity(event_id):
    """Edit only activity matching signed-in user's campus; campus stays unchanged.

    Revalidate category, SDGs, dates, slots and targets before
    saving. Capacity follows the same occupied-slot rule as signup.
    Save new cover reference, commit, then remove replaced cover from disk.
    Ownership check is server-side; submitted campus_id cannot move activity.
    """
    if request.method == 'POST':
        from app.services.hub_tracking import reserve_sqlite_writer
        reserve_sqlite_writer()
    event = Event.query.filter_by(id=event_id).populate_existing().with_for_update().first()
    if event is None:
        abort(404)
    if event.campus_id != current_user.campus_id:
        abort(403)

    if event.lifecycle_status != 'approved' or event.date <= local_now():
        abort(409, description='Started or cancelled activities cannot be edited.')

    from app.catalogue import category_choices, skill_choices
    categories = category_choices(event.category)

    def edit_error(message):
        if request.accept_mimetypes.best == 'application/json':
            db.session.rollback()
            return jsonify(error=message), 400
        flash(message, 'error')
        return render_template('coordinator/edit_activity.html', event=event, **_activity_form_context(event=event))

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        date_str = request.form.get('date', '').strip()
        location = request.form.get('location', '').strip()
        available_skills = {skill.name: skill for skill in skill_choices(event.required_skills_rel)}
        if not set(request.form.getlist('required_skills')) <= available_skills.keys():
            return edit_error('Select available skills from the list.')
        category = request.form.get('category', 'General').strip()
        slots = request.form.get('slots', 0, type=int)
        target_participants = request.form.get('target_participants', type=int)
        from app.services.activity_fields import partner_count,primary_agency,department_error
        from app.routes.workspace import audience_departments
        conducting_department=request.form.get('conducting_department',event.conducting_department or '').strip()
        department_problem=department_error(conducting_department,audience_departments(),event.conducting_department)
        activity_agency_id=primary_agency(event)
        try:
            expected_partner=partner_count(request.form.get('expected_partner_participants',str((event.audience or {}).get('expected_partner_participants',''))),target_participants,activity_agency_id)
        except ValueError as exc:
            department_problem=str(exc)
        if department_problem:
            return edit_error(department_problem)
        max_slots = _max_event_slots()

        if category not in categories:
            return edit_error('Select a valid activity category.')
        sdgs = _selected_sdgs(request.form)
        if len(sdgs) != len(set(request.form.getlist('sdg_ids'))):
            return edit_error('Select available Sustainable Development Goals from the list.')
        if SdgGoal.query.count() and not sdgs:
            return edit_error('Select at least one Sustainable Development Goal.')
        if not title or not description or not date_str:
            return edit_error('Title, description, and date are required.')
        schedule, error = _parse_event_schedule(request.form)
        if error:
            return edit_error(error)
        date, end_date, cancellation_deadline = schedule
        if slots < 1 or slots > max_slots:
            return edit_error(f'Volunteer slots must be between 1 and {max_slots}.')
        if request.form.get('target_participants') and (target_participants is None or target_participants < 1):
            return edit_error('Total Participant Target must be a positive whole number when provided.')

        version = request.args.get('schedule_version') or request.form.get('schedule_version')
        if version != activity_edit_version(event):
            return edit_error('This activity may have changed. Reload the activity before saving.')
        existing = occupied_slots(event.id)
        if slots < existing:
            return edit_error(f'Enter at least {existing} volunteer slots.')

        from app.services.aop_goals import activity_link_version, validate_links, sync_links, linked_goal_ids
        existing_goals = linked_goal_ids(event)
        editing_goals = 'aop_goals_present' in request.form
        if editing_goals:
            version = request.args.get('aop_version') or request.form.get('aop_version')
            if version != activity_link_version(event, existing_goals):
                return edit_error('Activity links changed. Reload the activity before saving.')
        selected_goals = request.form.getlist('aop_goal_ids') if editing_goals else existing_goals
        try:
            validate_links(selected_goals, event.campus_id, date, end_date, existing=existing_goals)
        except ValueError as exc:
            return edit_error(str(exc))
        if event.date.replace(second=0, microsecond=0) == date:
            date = event.date
        if event.end_date and event.end_date.replace(second=0, microsecond=0) == end_date:
            end_date = event.end_date
        rescheduled = (date, end_date) != (event.date, event.end_date)
        if rescheduled and Attendance.query.filter_by(event_id=event.id).first():
            return edit_error('Attendance is already recorded. Keep the original start and end times.')
        old_start, old_end = event.date, event.end_date
        old_location = (event.location or '').strip()
        location_changed = location != old_location
        old_deadline = event.cancellation_deadline or old_start
        cancellation_deadline += date - schedule[0]
        deadline_changed = cancellation_deadline != old_deadline
        previous_schedule = dict(start=str(event.date), end=str(event.end_date))
        event.title = title
        event.description = description
        event.date = date
        event.end_date = end_date
        event.cancellation_deadline = cancellation_deadline
        event.location = location
        event.category = category
        event.required_skills_rel = [available_skills[name] for name in dict.fromkeys(request.form.getlist('required_skills'))]
        event.sdgs = sdgs
        event.slots = slots
        event.target_participants = target_participants
        event.conducting_department=conducting_department
        audience=dict(event.audience or {})
        if expected_partner is None:
            audience.pop('expected_partner_participants',None)
            audience.pop('expected_partner_agency_id',None)
        else:
            audience.update(expected_partner_participants=expected_partner,expected_partner_agency_id=activity_agency_id)
        event.audience=audience
        old_cover = event.cover_image_path
        try:
            cover = _save_event_cover(request.files.get('cover_image'))
        except ValueError as exc:
            return edit_error(str(exc))
        if cover:
            event.cover_image_path = cover['path']
            event.cover_image_name = cover['original_name']
            event.cover_uploaded_by_id = current_user.id
            event.cover_uploaded_at = datetime.utcnow()
        # campus_id is intentionally left unchanged (server-side ownership).
        try:
            if editing_goals:
                sync_links(event, selected_goals)
        except ValueError as exc:
            db.session.rollback()
            return edit_error(str(exc))
        if rescheduled or deadline_changed or location_changed:
            recipients = db.session.query(Registration.user_id).filter(
                Registration.event_id == event.id, Registration.user_id.isnot(None),
                Registration.status.in_(('pending', 'confirmed'))).distinct()
            fmt = '%d %b %Y, %I:%M %p'
            if rescheduled:
                title = 'Activity schedule and location changed' if location_changed else 'Activity rescheduled'
                kind = 'activity_rescheduled'
            elif location_changed:
                title = 'Activity location and withdrawal deadline changed' if deadline_changed else 'Activity location changed'
                kind = 'activity_location_changed'
            else:
                title = 'Withdrawal deadline changed'
                kind = 'withdrawal_deadline_changed'
            message = f'{event.title} · '
            if location_changed:
                message += (f'Previous location: {old_location or "Location not provided"}. '
                            f'New location: {location or "Location not provided"}. ')
                if not location:
                    message += 'Contact the campus coordinator for the location. '
            if rescheduled:
                previous = old_start.strftime(fmt) + (f' to {old_end.strftime(fmt)}' if old_end else '')
                message += (f'Previous schedule: {previous}. '
                            f'New schedule: {date.strftime(fmt)} to {end_date.strftime(fmt)}. ')
            if deadline_changed:
                message += f'Previous withdrawal deadline: {old_deadline.strftime(fmt)}. '
            message += f'Withdrawal deadline: {cancellation_deadline.strftime(fmt)} (Philippine time).'
            if cancellation_deadline <= local_now():
                message += ' Withdrawal is closed.'
            for user_id, in recipients:
                notify(user_id, title, message, kind, event.id, commit=False)
        changes = dict(previous_schedule=previous_schedule,
                       schedule=dict(start=str(event.date), end=str(event.end_date)), aop_goal_ids=selected_goals)
        if location_changed:
            changes.update(previous_location=old_location, location=location)
        log_activity('activity_updated', event, changes)
        db.session.commit()
        if cover and old_cover:
            old_path = os.path.join(current_app.static_folder, old_cover)
            if os.path.isfile(old_path):
                os.remove(old_path)
        flash('Activity updated successfully!', 'success')
        if request.accept_mimetypes.best == 'application/json':
            return jsonify(redirect_url=url_for('workspaces.activities', year=event.date.year, record=event.id))
        return redirect(url_for('workspace.activity',event_id=event.id))

    if not request.args.get('resume'):
        return redirect(url_for('workspaces.activities', year=event.date.year, record=event.id, edit=1))
    return render_template('coordinator/edit_activity.html', event=event, **_activity_form_context(event=event))


@coordinator_bp.route('/coordinator/events/<int:event_id>/delete', methods=['POST'])
@login_required
@role_required('coordinator')
def delete_activity(event_id):
    abort(405, description="Activities are preserved. Cancel an activity with a reason instead.")


@coordinator_bp.route('/coordinator/events/<int:event_id>/announcements',
                      methods=['POST'])
@login_required
@role_required('coordinator')
def publish_announcement(event_id):
    """Save typed campus-owned activity announcement and notify pending/confirmed users.

    Require allowed type and 1-1000 characters. Save announcement/notifications
    in one transaction; external and completed/cancelled signups are not notified.
    Cancelled/postponed announcement type does not itself change event/signups.
    """
    event = db.session.get(Event, event_id)
    if event is None:
        abort(404)
    if event.campus_id != current_user.campus_id:
        abort(403)
    from app.services.activity_workflow import activity_ended
    if activity_ended(event):
        abort(409, description='Activity announcements are locked after the activity ends.')
    from app.services.activity_documents import form_context,form_failure,consume_draft,form_success
    form_context(event,'announcement')
    announcement_type = request.form.get('announcement_type', '').strip()
    message = request.form.get('message', '').strip()
    allowed = {'last_call', 'event_update', 'cancelled_postponed'}
    errors={}
    if announcement_type not in allowed:errors['announcement_type']='Select an available announcement type.'
    if not message:errors['message']='Enter a message.'
    elif len(message)>1000:errors['message']='Use 1,000 characters or fewer.'
    if errors:return form_failure(event,'announcement',errors)

    announcement=EventAnnouncement(
        event_id=event.id,
        author_id=current_user.id,
        announcement_type=announcement_type,
        message=message,
    )
    registrations = Registration.query.filter(
        Registration.event_id == event.id,
        Registration.user_id.isnot(None),
        Registration.status.in_(('pending', 'confirmed')),
    ).all()
    db.session.add(announcement)
    for registration in registrations:
        db.session.add(Notification(
            user_id=registration.user_id,
            title=f'Activity update: {event.title}',
            message=message,
            notification_type=announcement_type,
            related_event_id=event.id,
        ))
    try:
        consume_draft(event,'announcement')
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        current_app.logger.error('Activity announcement transaction failed for event %s.',event.id)
        return form_failure(event,'announcement',{'message':'The announcement could not be published. No notifications were saved. Your entered message is shown below. Try again.'},500)
    return form_success(event, 'announcements', f'Announcement published to {len(registrations)} volunteer(s).',
                        f'announcement-{announcement.id}')


@coordinator_bp.route('/attendance', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def attendance():
    """Search/page campus roster and save only submitted attendance choices.

    Internal non-cancelled registrations are alphabetical, 15 per page.
    Writes require an open attendance window and are rechecked before
    commit. Blank choices leave evidence unchanged. Participation completion
    is derived from recorded presence after the event. Attendance locks at
    midnight following the scheduled end date in Philippine time.
    """
    now = local_now()
    selected_event_id = request.args.get('event_id', type=int)
    if request.method == 'GET' and selected_event_id:
        selected = Event.query.filter_by(id=selected_event_id,
            campus_id=current_user.campus_id).first()
        if selected is None:
            abort(403)
        from app.ui import vite_entry, roster_workspace_url
        if vite_entry('ui/activities/main.tsx'):
            return redirect(roster_workspace_url(selected, 'attendance'))
    volunteer_search = request.args.get('volunteer_search', '').strip()
    attendance_filter = request.args.get('attendance_status', '')
    if attendance_filter not in ('', 'present', 'absent', 'excused', 'unmarked'):
        attendance_filter = ''
    campus_events = Event.query.filter_by(campus_id=current_user.campus_id)
    search = request.args.get('activity_search', '').strip()
    choices = campus_events
    if search:
        choices = choices.filter(Event.title.icontains(search, autoescape=True))
    events = choices.order_by(Event.date.desc(), Event.id.desc()).limit(25).all() if request.method == 'GET' else []
    tomorrow = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    today_events = campus_events.filter(Event.date >= tomorrow - timedelta(days=1), Event.date < tomorrow).order_by(Event.date, Event.id).limit(6).all() if request.method == 'GET' else []
    future_events = campus_events.filter(Event.date >= tomorrow).order_by(Event.date, Event.id).limit(3).all() if request.method == 'GET' else []
    quick_activities = [
        {'event': event, 'state': _attendance_state(event, now)}
        for event in [*today_events, *future_events]
    ]
    selected_event = None
    registrations = []
    pagination = None
    if selected_event_id and request.method == 'GET':
        selected_event = Event.query.filter_by(
            id=selected_event_id, campus_id=current_user.campus_id).first()
        if selected_event is None:
            abort(403)
        if selected_event not in events:
            events.append(selected_event)
        roster = Registration.query.filter(
            Registration.event_id == selected_event.id,
            Registration.user_id.isnot(None),
            Registration.status != 'cancelled',
        )
        if volunteer_search:
            roster = roster.filter(or_(
                Registration.user.has(or_(
                    User.name.icontains(volunteer_search, autoescape=True),
                    User.email.icontains(volunteer_search, autoescape=True),
                    User.id_number.icontains(volunteer_search, autoescape=True))),
                Registration.external_participant.has(or_(
                    ExternalParticipant.name.icontains(volunteer_search, autoescape=True),
                    ExternalParticipant.email.icontains(volunteer_search, autoescape=True),
                    ExternalParticipant.id_number.icontains(volunteer_search, autoescape=True))),
            ))
        from app.services.attendance_state import roster_filter
        roster=roster_filter(roster,attendance_filter,selected_event,now)
        pagination = paginate(roster.join(User, User.id == Registration.user_id).options(
            joinedload(Registration.user), joinedload(Registration.external_participant),
            joinedload(Registration.attendance_record)).order_by(User.name, Registration.id), per_page=15)
        registrations = pagination.items
    if request.method == 'POST':
        event_id = request.form.get('event_id', type=int)
        from app.services.activity_workflow import attendance_changes, attendance_conflict
        from app.services import hub_tracking, roster_identity
        reg_ids, statuses, expected = attendance_changes(request.form)
        hub_tracking.reserve_sqlite_writer()
        selected_event = Event.query.filter_by(
            id=event_id, campus_id=current_user.campus_id).populate_existing().with_for_update().first()
        if selected_event is None:
            abort(403)
        mixed = request.form.get('roster') == 'all' and 'attendance_changes' in request.form
        scope = () if mixed else (Registration.user_id.isnot(None), Registration.external_participant_id.is_(None))
        registrations_by_id = {
            registration.id: registration
            for registration in Registration.query.filter(
                Registration.id.in_(reg_ids or [-1]), *scope,
                Registration.event_id == selected_event.id,
                Registration.status != 'cancelled',
            ).options(joinedload(Registration.attendance_record)).populate_existing().with_for_update().all()
        }
        if len(registrations_by_id) != len(reg_ids):
            abort(403)
        if attendance_conflict(registrations_by_id.values(), expected):
            return jsonify(error='Attendance changed elsewhere. Reload the roster and review your marks. Nothing was saved.'), 409
        now = local_now()
        if not attendance_open(selected_event, now):
            if request.accept_mimetypes.best == 'application/json':
                return jsonify(error=ATTENDANCE_HOURS), 409
            flash(ATTENDANCE_HOURS, 'error')
            from app.ui import roster_link
            return redirect(roster_link('coordinator.attendance', selected_event.id))
        if roster_identity.repeated_presence(selected_event.id, dict(zip(reg_ids, statuses))):
            return jsonify(error='Two attended entries share an email. Review the roster. No marks saved.'), 409
        registration_updates, attendance_updates, attendance_inserts = [], [], []
        for i, reg_id in enumerate(reg_ids):
            reg = registrations_by_id[int(reg_id)]
            status = statuses[i] if i < len(statuses) else ''
            if not status:
                continue
            if status=='excused' and reg.attendance_record and reg.attendance_record.status=='excused':
                continue
            if status not in {'present', 'absent'}:
                abort(400)
            if reg.external_participant_id is None:
                registration_updates.append(dict(id=reg.id, status='confirmed'))
            existing = reg.attendance_record
            if existing:
                attendance_updates.append(dict(id=existing.id, status=status))
            else:
                attendance_inserts.append(dict(registration_id=reg.id, user_id=None if reg.external_participant_id else reg.user_id,
                                              event_id=reg.event_id, status=status))
        for model, changes in ((Registration, registration_updates), (Attendance, attendance_updates)):
            if changes:
                values = {change['id']: change['status'] for change in changes}
                db.session.execute(update(model).where(model.id.in_(list(values))).values(
                    status=case(values, value=model.id)), execution_options={'synchronize_session': False})
        if attendance_inserts:
            db.session.execute(insert(Attendance).values(attendance_inserts))
        if not attendance_open(selected_event):
            db.session.rollback()
            abort(409, description='Attendance closed before your changes were saved.')
        db.session.commit()
        flash('Attendance saved. Recorded presence confirms participation when the activity ends.', 'success')
        from app.ui import roster_workspace_url, vite_entry
        destination = roster_workspace_url(selected_event, 'attendance')
        if request.accept_mimetypes.best == 'application/json':
            return jsonify(redirect_url=destination)
        if vite_entry('ui/activities/main.tsx'):
            return redirect(destination)
        from app.ui import roster_link
        return redirect(roster_link('coordinator.attendance', event_id, activity_search=search))
    attendance_opens_at = attendance_start(selected_event) if selected_event else None
    attendance_counts = {'registered': len(registrations), 'present': 0,
                         'absent': 0, 'excused': 0, 'unmarked': 0}
    from app.services.attendance_state import state
    for registration in registrations:
        status = state(registration,now)['status'] or 'unmarked'
        attendance_counts[status] += 1
    return render_template('workspace/attendance.html', events=events, now=now,
                           pagination=pagination, activity_search=search,
                           volunteer_search=volunteer_search, attendance_filter=attendance_filter,
                           registrations=registrations, selected_event=selected_event,
                           quick_activities=quick_activities,
                           attendance_state=(_attendance_state(selected_event, now)
                                             if selected_event else None),
                           attendance_counts=attendance_counts,
                           attendance_opens_at=attendance_opens_at,
                           attendance_locked=bool(selected_event and not attendance_open(selected_event, now)),
                           external_registration_available=bool(selected_event and external_registration_open(selected_event, now)),
                           activity_ended=bool(selected_event and now >= (selected_event.end_date or selected_event.date)))


@coordinator_bp.route('/events/<int:event_id>/milestones', methods=['POST'])
@login_required
@role_required('coordinator')
def upload_milestone(event_id):
    """Validate and store owned activity evidence under private UUID file path.

    Keep sanitized original filename in database for download. File save
    precedes database commit; validation and private download checks are separate.
    """
    evidence_kind = request.form.get('evidence_kind', '').strip()
    first_terminal_pdf = request.form.get('first_terminal_pdf') == '1'
    from app.services.activity_workflow import POST_ACTIVITY_FORMS
    post_activity = evidence_kind in POST_ACTIVITY_FORMS
    verify_proposal = request.form.get('verify_proposal') == '1'
    if verify_proposal and (evidence_kind != 'proposal' or request.form.get('reuse_proposal') != '1'):
        abort(400)
    if post_activity or verify_proposal:
        from app.services.hub_tracking import reserve_sqlite_writer
        reserve_sqlite_writer()
    event = db.session.get(Event, event_id, with_for_update=post_activity or verify_proposal)
    if event is None:
        abort(404)
    if event.campus_id != current_user.campus_id:
        abort(403)
    from app.services.activity_workflow import activity_ended
    from app.models.simple_hub import ActivityEvidenceDecision
    from app.services.hub_reports import FORM_KINDS
    from app.services.activity_documents import form_context,form_failure,consume_draft,form_success
    first_terminal = first_terminal_pdf or request.form.get('first_terminal_document') == '1'
    if first_terminal:
        if evidence_kind != 'terminal_report':
            return form_failure(event, 'upload', {'file': 'Choose a terminal report PDF or DOCX.'})
        decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind=evidence_kind).first()
        if (event.lifecycle_status == 'cancelled' or
                (decision and (decision.document or decision.status == 'not_applicable')) or
                Milestone.query.filter_by(event_id=event.id, category=evidence_kind).first()):
            return form_failure(event, 'upload', {
                'file': 'The terminal report is no longer a first upload. Refresh documents to check its current status.'
            }, 409)
    if 'impact_analysis' in (evidence_kind, request.form.get('category')):
        abort(400)
    if activity_ended(event):
        if event.lifecycle_status == 'cancelled' or evidence_kind not in FORM_KINDS:
            abort(409, description='Choose a missing evidence requirement for an ended activity.')
        existing = ActivityEvidenceDecision.query.filter_by(
            activity_id=event.id, kind=evidence_kind).first()
        if (existing and (existing.status != 'required' or
                (existing.document and not existing.document.get('correction_requested_at'))) or
                existing is None and (not post_activity or event.lifecycle_status != 'approved' or
                    Milestone.query.filter_by(event_id=event.id, category=evidence_kind).first())):
            abort(409, description='Only a missing required document can be uploaded after the activity ends.')
    form_context(event,'upload')
    file = request.files.get('file')
    if request.form.get('reuse_proposal') == '1':
        from io import BytesIO
        from werkzeug.datastructures import FileStorage
        from app.services.hub_documents import private_file
        proposal = event.proposal_document or {}
        if verify_proposal:
            from app.services.hub_activity import proposal_attachment_key
            existing = ActivityEvidenceDecision.query.filter_by(
                activity_id=event.id, kind='proposal').with_for_update().first()
            if (event.lifecycle_status != 'approved' or activity_ended(event)
                    or request.form.get('proposal_key') != proposal_attachment_key(event)
                    or existing and (existing.status != 'required' or existing.document)):
                abort(409, description='Refresh Documents and review the current proposal before verifying.')
        if evidence_kind != 'proposal' or request.form.get('category') != 'proposal' or file:
            abort(400, description='Use the attached proposal only for proposal evidence.')
        path = private_file(proposal.get('path'))
        if not path or not proposal.get('name'):
            abort(409, description='The attached proposal is unavailable. Upload a file instead.')
        file = FileStorage(BytesIO(path.read_bytes()), filename=proposal['name'])
    if not file:
        return form_failure(event,'upload',{'file':'Select a supporting evidence file.'})
    category = request.form.get('category', 'photo')
    if activity_ended(event) and category != evidence_kind:
        abort(409, description='The upload must match the missing evidence requirement.')
    if evidence_kind in FORM_KINDS and category != evidence_kind:
        abort(400, description='Choose the matching evidence form.')
    try:
        ext = _validate_milestone(file)
    except ValueError as exc:
        return form_failure(event,'upload',{'file':str(exc)})
    if first_terminal and ext not in (('pdf',) if first_terminal_pdf else ('pdf', 'docx')):
        return form_failure(event, 'upload', {'file': 'Choose a PDF or DOCX for immediate upload.'})
    upload_dir = os.path.join(current_app.config['PRIVATE_UPLOAD_FOLDER'], 'milestones')
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(upload_dir, filename)
    milestone = Milestone(
        event_id=event.id,
        filename=secure_filename(file.filename),
        upload_path=f'milestones/{filename}',
        category=category,
        uploaded_by_id=current_user.id,
    )
    try:
        os.makedirs(upload_dir, exist_ok=True)
        file.save(filepath)
        db.session.add(milestone)
        if evidence_kind in FORM_KINDS:
            from app.models.simple_hub import ActivityEvidenceDecision
            decision = ActivityEvidenceDecision.query.filter_by(
                activity_id=event.id, kind=evidence_kind).first()
            if decision is None:
                decision = ActivityEvidenceDecision(activity_id=event.id, kind=evidence_kind)
                db.session.add(decision)
            if decision.status != 'required':
                decision.reason = None
            decision.status = 'required'
            decision.decided_by_id = current_user.id
            db.session.flush()
            previous = decision.document or {}
            document = {'name': secure_filename(file.filename), 'milestone_id': milestone.id}
            if verify_proposal:
                document.update(verified_at=datetime.utcnow().isoformat(), verified_by_id=current_user.id)
            if previous.get('correction_requested_at') or previous.get('replaces_milestone_id'):
                document['replaces_milestone_id'] = previous.get('milestone_id')
                requester = previous.get('correction_requested_by_id')
                if requester:
                    document['replacement_requested_by_id'] = requester
                    from app.models.notification import notify, workflow_message
                    from app.services.hub_reports import FORM_LABELS
                    notify(requester, 'Replacement evidence uploaded',
                           workflow_message(f'{event.title} · {FORM_LABELS[evidence_kind]} · {milestone.filename}', 'evidence',
                                            decision.id, event.campus_id),
                           'workflow', event.id, commit=False)
            decision.document = document
        consumed=consume_draft(event,'upload')
        db.session.commit()
    except (OSError,SQLAlchemyError):
        db.session.rollback()
        try:
            if os.path.isfile(filepath):os.remove(filepath)
        except OSError:
            current_app.logger.warning('An unsuccessful activity upload could not be removed.')
        current_app.logger.exception('Activity evidence transaction failed for event %s.',event.id)
        return form_failure(event,'upload',{'file':'The evidence could not be uploaded. Retry with the saved attachment shown below, or select the file again.'},500)
    from app.routes.workspace import remove_staged_files
    remove_staged_files(consumed)
    return form_success(event, 'documents', 'Evidence uploaded.', f'document-{milestone.id}',
                        milestone_id=milestone.id)


@coordinator_bp.route('/milestones/<int:milestone_id>/download')
@login_required
@roles_required('coordinator', 'director', 'admin')
def download_milestone(milestone_id):
    """Download private milestone for permitted internal role and campus scope.

    Coordinators must own event campus; director/admin can read across campuses.
    Retired uploads/ paths return 410. Serve attachment from private folder,
    using original filename for download rather than exposing stored UUID path.
    """
    milestone = db.session.get(Milestone, milestone_id)
    if milestone is None:
        abort(404)
    if current_user.role == 'coordinator' and milestone.event.campus_id != current_user.campus_id:
        abort(403)
    if milestone.upload_path.startswith('uploads/'):
        abort(410)
    directory, filename = os.path.split(milestone.upload_path)
    inline = request.args.get('inline') == '1' and os.path.splitext(milestone.filename)[1].lower() in {
        '.pdf', '.jpg', '.jpeg', '.png', '.webp'}
    return send_from_directory(
        os.path.join(current_app.config['PRIVATE_UPLOAD_FOLDER'], directory),
        filename, as_attachment=not inline, download_name=milestone.filename)


@coordinator_bp.route('/reports/events.csv')
@login_required
@role_required('coordinator')
def export_events_csv():
    """Export all filtered campus activity rows, independent of screen page.

    Derive campus from account, validate report period/attention scope, fetch
    batches, and pass unchanged rows/totals to shared CSV renderer. Default
    export period is all dates unless supplied dates/preset narrow it.
    """
    category = request.args.get('category', '').strip()
    try:
        export_period = resolve_period(dict(request.args, period=request.args.get('period', 'all')))
        start_date, end_date = export_period['start'], export_period['end']
        rows, summary = batched_events_report(
            campus_id=_coordinator_campus_id(), start_date=start_date,
            end_date=end_date, category=category,
            activity_name=request.args.get('activity_name', ''),
            attention=request.args.get('attention', ''), event_id=request.args.get('event_id'))
    except ReportError:
        abort(400)
    campus_name = current_user.campus.name if current_user.campus else 'Campus'
    meta = {
        'title': f'{campus_name} Campus Activity Report',
        'scope': f'{campus_name} Campus (Coordinator)',
        'date_range': _date_range_label(start_date, end_date),
        'category': category or 'All Categories',
        'generated': datetime.now().strftime('%Y-%m-%d %H:%M'),
        'role_label': 'Coordinator',
    }
    meta['activity_name'] = request.args.get('activity_name', '').strip()
    if request.args.get('attention'):
        from app.dashboard import ATTENTION_LABELS
        meta['scope'] += ' / ' + ATTENTION_LABELS[request.args['attention']]
    csv_data = render_csv(rows, summary, meta)
    return Response(csv_data.encode('utf-8-sig'), mimetype='text/csv', headers={
        'Content-Disposition': 'attachment;filename=campus_events.csv'})


@coordinator_bp.route('/reports/events.pdf')
@login_required
@role_required('coordinator')
def export_events_pdf():
    """Export same campus-scoped report source as CSV, formatted as PDF.

    Preserve dates/category/title/attention/event filters and full totals;
    never accept requested campus as replacement for account campus.
    """
    from app.reports import _build_meta
    category = request.args.get('category', '').strip()
    try:
        export_period = resolve_period(dict(request.args, period=request.args.get('period', 'all')))
        start_date, end_date = export_period['start'], export_period['end']
        rows, summary = batched_events_report(
            campus_id=_coordinator_campus_id(), start_date=start_date,
            end_date=end_date, category=category,
            activity_name=request.args.get('activity_name', ''),
            attention=request.args.get('attention', ''), event_id=request.args.get('event_id'))
    except ReportError:
        abort(400)
    campus_name = current_user.campus.name if current_user.campus else 'Campus'
    meta = _build_meta(
        title=f'{campus_name} Campus Activity Report',
        scope=f'{campus_name} Campus (Coordinator)',
        start_date=start_date, end_date=end_date, category=category,
        role_label='Coordinator')
    meta['activity_name'] = request.args.get('activity_name', '').strip()
    if request.args.get('attention'):
        from app.dashboard import ATTENTION_LABELS
        meta['scope'] += ' / ' + ATTENTION_LABELS[request.args['attention']]
    pdf_data = render_pdf(rows, summary, meta)
    return Response(pdf_data, mimetype='application/pdf', headers={
        'Content-Disposition': 'attachment;filename=campus_events.pdf'})


def _date_range_label(start_date, end_date):
    """Reuse shared export date label so coordinator downloads use same wording."""
    from app.reports import _date_range_label as _lbl
    return _lbl(start_date, end_date)


@coordinator_bp.route('/coordinator_analytics')
@login_required
@role_required('coordinator')
def analytics():
    _coordinator_campus_id()
    from app.services.workspace_reports import legacy_report_url
    return redirect(legacy_report_url())


# ── Outsider (External Volunteer) manual encoding ───────────────────────────────

@coordinator_bp.route('/coordinator/events/<int:event_id>/external', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def add_external_participant(event_id):
    if request.method == 'POST':
        abort(405, description='Use the named external roster in the activity workspace.')
    return redirect(url_for('workspace.external', event_id=event_id))
