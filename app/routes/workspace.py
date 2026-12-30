"""Connected, role-scoped activity and reporting screens."""
import csv
import io
import json
import uuid
from types import SimpleNamespace
from calendar import monthrange
from datetime import date, datetime
from pathlib import Path
from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import case, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload, lazyload
from werkzeug.datastructures import MultiDict
from app.models import db
from app.models.user import User, Skill
from app.models.event import Event, Registration, Attendance, Campus, ExternalParticipant, SdgGoal
from app.models.workspace import FormDraft, PartnerAgency, PartnerAgreement, ExternalGroup
from app.models.notification import notify
from app.services.activity_workflow import schedule_version, ATTENDANCE_HOURS, attendance_open, external_registration_open, local_now, save_document
from app.utils.decorators import roles_required, role_required
from app.utils.audit import log_activity

workspace_bp = Blueprint('workspace', __name__, url_prefix='/workspace')
ACTIVITY_FIELDS = {'title', 'description', 'date', 'end_date', 'location', 'category', 'slots',
                   'cancellation_days', 'required_skills', 'sdg_ids', 'target_participants',
                   'conducting_department', 'participant_type', 'departments', 'agreement_id', 'proposal_record', 'expected_partner_participants', 'aop_goal_ids', 'aop_goals_present'}
REMOVED_ACTIVITY_FIELDS = {'participation_agreement_text', 'participation_agreement_version',
                           'nda_required', 'nda_text', 'nda_version', 'volunteer_ids'}
# Only these form fields can ever be persisted by browser autosave.
FORM_FIELDS = ACTIVITY_FIELDS | {'name', 'full_name', 'email', 'phone', 'contact_name', 'role',
    'campus', 'campus_id', 'college_affiliation', 'volunteer_type', 'sex', 'id_number',
    'interest_ids', 'skill_ids', 'reference', 'valid_from', 'valid_until', 'notes',
    'program', 'indicator', 'definition', 'unit', 'target_value', 'deadline', 'evidence_basis',
    'source_document', 'coverage_note', 'actual_value', 'year', 'plan_type', 'title', 'description', 'first_name', 'last_name', 'skills', 'interests', 'responsible_office', 'comparison_rule', 'coverage_start', 'coverage_end', 'note', 'code', 'unit', 'program', 'college_affiliation_add', 'college_affiliation_remove', 'default_password_length', 'max_slots_per_event', 'nda_text', 'nda_version', 'nda_required', 'participation_agreement_version', 'message', 'announcement_type'}


@workspace_bp.before_app_request
def restore_draft_uploads():
    if request.method != 'POST' or not current_user.is_authenticated:
        return
    key = request.form.get('_draft_key', '')
    if not key.startswith('form:'):
        return
    draft = draft_for(key)
    if not draft:
        return
    from werkzeug.datastructures import FileStorage
    files = MultiDict(request.files)
    folder = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'draft-uploads'
    for name, meta in draft.payload.get('_files', {}).items():
        if files.get(name) and files[name].filename:
            continue
        path = folder / Path(meta['path']).name
        if path.is_file():
            files[name] = FileStorage(io.BytesIO(path.read_bytes()), filename=meta['name'])
    request.files = files


@workspace_bp.after_app_request
def clear_submitted_draft(response):
    from flask import g
    if getattr(g,'activity_document_draft_handled',False):
        return response
    if request.method == 'POST' and current_user.is_authenticated and response.status_code in (302, 303):
        key = request.form.get('_draft_key', '')
        from flask import session, g
        failed = any(category in ('error', 'warning', 'danger') for category, _ in session.get('_flashes', []))
        if key.startswith('form:') and not failed:
            if request.endpoint == 'volunteer.change_campus' and hasattr(g,'profile_previous_campus_id'):
                # The successful save changed campus before this cleanup runs.
                draft = FormDraft.query.filter_by(user_id=current_user.id,key=key).populate_existing().with_for_update().first()
                if draft and draft.campus_id != g.profile_previous_campus_id:
                    abort(403)
            else:
                draft = draft_for(key)
            if draft:
                files = draft.payload.get('_files', {})
                db.session.delete(draft)
                db.session.commit()
                remove_staged_files(files)
    return response


@workspace_bp.route('/draft-uploads/<path:key>', methods=['POST'])
@login_required
def draft_upload(key):
    if len(key) > 160 or (not key.startswith('form:/') and key != 'activity:new') or key.startswith('form://') or '\\' in key:
        abort(400)
    if key == 'activity:new' and current_user.role != 'coordinator':
        abort(403)
    name = request.form.get('field')
    file = request.files.get('upload')
    if name not in ('document', 'file', 'profile_image', 'cover_image', 'evidence_file') or not file or not file.filename:
        abort(400)
    from app.services.activity_documents import draft_identity
    identity=draft_identity(key)
    if name=='file' and identity:
        if current_user.role!='coordinator':abort(403)
        owned_event(identity[0])
        if identity[1]=='announcement':abort(400)
        from app.routes.coordinator import _validate_milestone
        try:_validate_milestone(file)
        except ValueError as exc:abort(400,description=str(exc))
    from werkzeug.utils import secure_filename
    import uuid
    filename = secure_filename(file.filename)
    if Path(filename).suffix.lower() not in ('.pdf', '.docx', '.png', '.jpg', '.jpeg', '.webp'):
        abort(400)
    content = file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        abort(413)
    if name == 'cover_image':
        from app.services.activity_workflow import validate_cover
        try:
            validate_cover(content,filename)
        except ValueError as exc:
            abort(400,description=str(exc))
    folder = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'draft-uploads'
    folder.mkdir(parents=True, exist_ok=True)
    path = uuid.uuid4().hex
    (folder / path).write_bytes(content)
    draft = draft_for(key, create=True)
    saved = dict(draft.payload.get('_files', {}))
    previous = saved.get(name)
    saved[name] = {'path': path, 'name': filename}
    draft.payload = dict(draft.payload, _files=saved)
    db.session.commit()
    if previous:
        remove_staged_files({name: previous})
    return jsonify(name=filename)


def remove_staged_files(files):
    folder = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'draft-uploads'
    for document in files.values():
        try:
            (folder / Path(document['path']).name).unlink(missing_ok=True)
        except OSError:
            current_app.logger.warning('A discarded draft attachment could not be removed.')


def scoped_events():
    query = Event.query
    if current_user.role == 'coordinator':
        if not current_user.campus_id:
            abort(403)
        query = query.filter_by(campus_id=current_user.campus_id)
    elif current_user.role not in ('director', 'admin'):
        abort(403)
    return query


def owned_event(event_id, lock=False):
    query = scoped_events().filter_by(id=event_id)
    if lock:
        query = query.populate_existing().with_for_update()
    return query.first_or_404()


def draft_for(key, create=False):
    query = FormDraft.query.filter_by(user_id=current_user.id, key=key)
    if request.method in ('PUT', 'POST', 'DELETE'):
        query = query.populate_existing().with_for_update()
    draft = query.first()
    if draft and draft.campus_id != current_user.campus_id:
        abort(403)
    if draft is None and create:
        draft = FormDraft(user_id=current_user.id, campus_id=current_user.campus_id, key=key, payload={})
        db.session.add(draft)
    return draft


def activity_draft_key(key):
    path = key.split('?', 1)[0]
    prefix = 'form:/coordinator/events/'
    return key == 'activity:new' or (path.startswith(prefix) and path.endswith('/edit')
                                   and path[len(prefix):-len('/edit')].isdigit())


def clean_activity_draft(draft):
    if draft and activity_draft_key(draft.key) and REMOVED_ACTIVITY_FIELDS.intersection(draft.payload):
        draft.payload = {key: value for key, value in draft.payload.items() if key not in REMOVED_ACTIVITY_FIELDS}
        return True
    return False


@workspace_bp.route('/drafts/<path:key>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def drafts(key):
    if len(key) > 160 or not key.startswith(('form:', 'activity:')):
        abort(400)
    if key.startswith('form:') and (not key[5:].startswith('/') or key[5:].startswith('//') or '\\' in key or any(ord(c) < 32 for c in key)):
        abort(400)
    if key.startswith('activity:') and current_user.role != 'coordinator':
        abort(403)
    if key.startswith('activity:new:') and request.method == 'PUT':
        abort(400)
    draft = draft_for(key, create=request.method == 'PUT')
    if clean_activity_draft(draft):
        db.session.commit()
    if request.method == 'DELETE':
        if draft:
            if 'draft_id' in request.args and (
                    request.args.get('draft_id', type=int) != draft.id
                    or request.args.get('proposal', type=int) != draft.payload.get('_hub_proposal_id')
                    or request.args.get('revision', type=int) != draft.payload.get('_hub_proposal_version')):
                abort(409)
            files = draft.payload.get('_files', {})
            proposal_files = [None if draft.payload.get('_hub_proposal_id') else draft.payload.get('_proposal'),
                              draft.payload.get('_partnership_document'),
                              draft.payload.get('_proposal_replacement',{}).get('document')]
            db.session.delete(draft)
            db.session.commit()
            remove_staged_files(files)
            from app.routes.proposal import _remove_proposal
            for document in proposal_files:
                _remove_proposal(document)
        return '', 204
    if request.method == 'PUT':
        data = request.get_json(silent=True)
        full = key == 'activity:new' and draft.payload.get('_full_proposal') == 1
        if not isinstance(data, dict) or len(json.dumps(data).encode()) > (2*256*1024+60000 if full else 60000):
            abort(400)
        clean = {}
        for name, value in data.items():
            if name not in (ACTIVITY_FIELDS if key == 'activity:new' else FORM_FIELDS):
                continue
            if activity_draft_key(key) and name in REMOVED_ACTIVITY_FIELDS:
                continue
            values = value if isinstance(value, list) else [value]
            if name == 'proposal_record':
                if not full or len(values) != 1 or not isinstance(values[0],str):
                    abort(400)
                from app.services.proposal_record import normalize_record
                try:
                    record=normalize_record(values[0])
                    from app.services.activity_fields import additional_agency_error
                    error=additional_agency_error(record,current_user.campus_id)
                    if error:raise ValueError(error)
                    clean[name] = [json.dumps(record,ensure_ascii=False)]
                except ValueError as exc:
                    abort(400,description=str(exc))
                continue
            if len(values) > 200 or any(not isinstance(v, str) or len(v) > 10000 for v in values):
                abort(400)
            clean[name] = values
        # Upload metadata is written only by the authenticated upload route.
        draft.payload = dict(draft.payload, **clean)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return jsonify(error='Another tab saved this draft. Reload before continuing.'), 409
    return jsonify(payload=draft.payload if draft else {}, updated_at=draft.updated_at.isoformat() if draft else None)


@workspace_bp.route('/drafts')
@login_required
def draft_list():
    from app.ui import staff_vite_entry
    entry = staff_vite_entry('ui/staff/main.tsx')
    if entry and current_user.role != 'volunteer':
        return render_template('workspaces/react_staff.html',
                               ui_page_title='Saved Drafts', staff_title='Saved Drafts',
                               staff_screen='drafts',
                               staff_api_url=url_for('api_v1_drafts.workspace'),
                               vite_entry=entry)
    rows = FormDraft.query.filter_by(user_id=current_user.id, campus_id=current_user.campus_id).filter(
        ~FormDraft.key.startswith('report-recovery:')).order_by(FormDraft.updated_at.desc()).all()
    from urllib.parse import urlsplit
    from werkzeug.exceptions import HTTPException
    labels = {'volunteer.profile_page':'Profile Preferences', 'volunteer.change_name':'Name Changes',
        'admin.settings':'System Settings', 'workspace.partners':'New Partner Agency',
        'workspace.partner':'New MOA', 'workspace.activity_documents':'Activity Documents and Announcement', 'coordinator.edit_activity':'Activity Changes',
        'admin.create_user':'New Account', 'admin.edit_user':'Account Changes',
        'goals.edit':'Annual Goal Proposal', 'goals.evidence':'Annual Goal Evidence',
        'workspace.document_upload':'Activity Evidence Upload','workspace.announcement_new':'Activity Announcement'}
    for draft in rows:
        draft.resume_url = url_for('workspace.create_activity', step=1) if draft.key == 'activity:new' else draft.key.removeprefix('form:')
        draft.label = 'New Activity' if draft.key == 'activity:new' else 'Unfinished Form'
        if draft.key.startswith('activity:new') and draft.payload.get('_hub_proposal_id'):
            from app.services.hub_activity import posting_url
            draft.resume_url = posting_url(draft.payload)
            title = draft.payload.get('title') or 'New Activity'
            draft.label = title[0] if isinstance(title, list) else title
        if draft.key.startswith('form:'):
            try:
                endpoint, values = current_app.url_map.bind('').match(urlsplit(draft.key[5:]).path, method='GET')
                draft.label = labels.get(endpoint, 'Unfinished Form')
                if endpoint in ('workspace.partners','workspace.partner'):
                    draft.resume_url = url_for('workspace.partner_new' if endpoint == 'workspace.partners' else
                        'workspace.agreement_new', resume=draft.key, **values)
                elif endpoint in ('workspace.partner_new','workspace.agreement_new'):
                    draft.label = 'Agency Details' if endpoint == 'workspace.partner_new' else 'New MOA'
                elif endpoint=='workspace.activity_documents':
                    draft.resume_url=url_for('workspace.activity_documents',resume=draft.key,**values)
            except HTTPException:
                pass
    return render_template('workspace/drafts.html', drafts=rows)


@workspace_bp.route('/activities')
@login_required
@roles_required('coordinator', 'director', 'admin')
def activities():
    base = scoped_events()
    state = request.args.get('state', 'upcoming')
    now = local_now()
    conditions = {
        'upcoming': (Event.date > now) & (Event.lifecycle_status == 'approved'),
        'ongoing': (Event.date <= now) & (Event.end_date > now) & (Event.lifecycle_status == 'approved'),
        'past': func.coalesce(Event.end_date, Event.date) <= now,
        'cancelled': Event.lifecycle_status == 'cancelled',
    }
    if state == 'all':
        query = base
    elif state in conditions:
        query = base.filter(conditions[state])
    else:
        abort(400)
    search = request.args.get('q', '').strip()[:200]
    if search:
        search_filter = or_(Event.title.icontains(search, autoescape=True),
                            Event.description.icontains(search, autoescape=True),
                            Event.conducting_department.icontains(search, autoescape=True))
        query = query.filter(search_filter)
    category = request.args.get('category', '').strip()
    if category:
        query = query.filter_by(category=category)
    campus = request.args.get('campus_id', type=int)
    coordinator = current_user.role == 'coordinator'
    if campus and not coordinator:
        query = query.filter_by(campus_id=campus)
    director = current_user.role == 'director'
    campuses = Campus.query.order_by(Campus.name).all() if director else []
    selected_campus = next((item for item in campuses if item.id == campus),None)
    if director and request.args.get('campus_id') and not selected_campus:
        abort(400,description='Choose a listed campus.')
    counts = {}
    if coordinator or director:
        scoped = base
        if search:
            scoped = scoped.filter(search_filter)
        if category:
            scoped = scoped.filter_by(category=category)
        if campus and director:
            scoped = scoped.filter_by(campus_id=campus)
        counts = {key: scoped.filter(condition).count() for key, condition in conditions.items() if key != 'all'}
        counts['all'] = scoped.count()
    per_page = 5 if coordinator or director else 15
    pagination = db.paginate(query.order_by(Event.date.asc() if state in ('upcoming', 'ongoing') else Event.date.desc(), Event.id).statement,
                             per_page=per_page, max_per_page=per_page, error_out=False)
    categories = [row[0] for row in base.with_entities(Event.category).filter(Event.category.isnot(None)).distinct().order_by(Event.category)]
    if coordinator or director:
        from app.services.director_activities import attention_counts
        findings = attention_counts(pagination.items, current_user, now) if director else {}
        ids = [event.id for event in pagination.items]
        registered = dict(db.session.query(Registration.event_id, func.count(Registration.id)).filter(
            Registration.event_id.in_(ids), Registration.status.in_(('confirmed', 'completed'))).group_by(Registration.event_id).all()) if ids else {}
        cards = []
        for event in pagination.items:
            target = int(event.target_participants or 0)
            count = registered.get(event.id, 0)
            percent = round(count * 100 / target) if target else None
            if event.lifecycle_status == 'cancelled':
                status, tone = 'Cancelled', 'neutral'
            elif director and event.lifecycle_status != 'approved':
                status, tone = event.lifecycle_status.title(), 'neutral'
            elif director and not event.end_date:
                status, tone = 'End Time Missing', 'gold'
            elif event.date > now:
                status, tone = 'Upcoming', 'blue'
            elif event.end_date and event.end_date > now:
                status, tone = 'Ongoing', 'green'
            elif event.end_date and event.end_date <= now:
                status, tone = 'Completed', 'neutral'
            else:
                status, tone = 'Scheduled', 'neutral'
            cards.append(dict(event=event, registered=count, target=target, percent=percent,
                              status=status, tone=tone,
                              low=not director and state == 'upcoming' and percent is not None and percent < 50,
                              finding_count=findings.get(event.id,0),
                              open_url=url_for('workspace.open_activity',event_id=event.id,return_to=request.full_path.rstrip('?')) if director else None))
        campus_name = selected_campus.name if selected_campus else 'All Campuses'
        if coordinator:
            campus_name = current_user.campus.name if current_user.campus else 'Campus Not Assigned'
        return render_template('workspace/activities.html' if director else 'workspace/coordinator_activities.html', cards=cards, pagination=pagination,
                               state=state, search=search, now=now, categories=categories, counts=counts,
                               campuses=campuses,campus_name=campus_name)
    return render_template('workspace/activities.html', pagination=pagination, state=state, search=search, now=now,
                           categories=categories, campuses=Campus.query.order_by(Campus.name).all())


@workspace_bp.route('/activities/<int:event_id>/open')
@login_required
@role_required('director')
def open_activity(event_id):
    from app.ui import back_url
    from app.services.director_activities import attention_counts
    event = owned_event(event_id)
    if attention_counts([event], current_user, local_now()).get(event.id):
        return redirect(url_for('workspace.follow_up',event_id=event.id,period='all',year=event.date.year,
                                review_tab='active',page=1,return_to=back_url('workspace.activities')))
    return redirect(url_for('workspace.activity',event_id=event.id,return_to=back_url('workspace.activities')))


@workspace_bp.route('/activities/<int:event_id>')
@login_required
@roles_required('coordinator', 'director', 'admin')
def activity(event_id):
    event = owned_event(event_id)
    from app.ui import vite_entry
    entry = vite_entry('ui/activities/main.tsx')
    if entry and request.args.get('legacy') != '1':
        return redirect(url_for('workspaces.activities', tab='all', year=event.date.year,
                                record=event.id, view='react', return_to=request.args.get('return_to')))
    counts = dict(db.session.query(Registration.status, func.count(Registration.id)).filter_by(
        event_id=event.id).group_by(Registration.status).all())
    from app.services.attendance_state import default_condition
    unrecorded = db.session.query(Registration).join(Event, Registration.event_id == Event.id).outerjoin(
        Attendance, Attendance.registration_id == Registration.id).filter(
            Registration.event_id == event.id, Registration.status != 'cancelled',
            Attendance.id.is_(None), ~default_condition()).count()
    actual_present = db.session.query(func.count(Attendance.id)).join(
        Registration, Registration.id == Attendance.registration_id).filter(
            Registration.event_id == event.id, Registration.status != 'cancelled',
            Attendance.status == 'present').scalar()
    return render_template('workspace/activity.html', event=event, counts=counts, schedule_version=schedule_version(event),
        unrecorded=unrecorded, now=local_now(), editable=attendance_open(event),
        actual_present=actual_present)


@workspace_bp.route('/activities/<int:event_id>/cancel', methods=['POST'])
@login_required
@role_required('coordinator')
def cancel_activity(event_id):
    from app.services.hub_tracking import reserve_sqlite_writer
    reserve_sqlite_writer()
    event = owned_event(event_id, lock=True)
    if request.args.get('schedule_version') != schedule_version(event):
        abort(409, description='Reload the current activity schedule before cancelling.')
    reason = request.form.get('reason', '').strip()
    from app.services.activity_workflow import activity_ended
    if not 3 <= len(reason) <= 2000 or event.lifecycle_status != 'approved' or activity_ended(event):
        abort(400, description='Provide a reason for cancelling an upcoming or ongoing approved activity.')
    event.lifecycle_status = 'cancelled'
    event.cancellation_reason = reason
    event.cancelled_at = datetime.utcnow()
    registrations = Registration.query.filter(Registration.event_id == event.id, Registration.status.in_(('pending', 'confirmed'))).all()
    for registration in registrations:
        registration.status = 'cancelled'
        if registration.user_id:
            notify(registration.user_id, 'Activity cancelled',
                   f"{event.title} · {event.date:%d %b %Y, %I:%M %p} Philippine time. {reason}",
                   'activity_cancelled', event.id, commit=False)
    log_activity('activity_cancelled', event, {'reason': reason})
    db.session.commit()
    flash('Activity cancelled. Its records have been preserved.', 'success')
    return redirect(url_for('workspace.activity', event_id=event.id))


@workspace_bp.route('/create/<int:step>', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def create_activity(step):
    if step not in (1, 2, 3, 4) or not current_user.campus_id:
        abort(404 if step not in (1, 2, 3, 4) else 403)
    draft = draft_for('activity:new')
    if draft is None:
        draft = draft_for('activity:new', create=True)
        draft.payload = {'_full_proposal':1}
        db.session.commit()
    if request.method == 'POST' and request.form.get('upgrade_proposal') == 'yes':
        draft.payload = dict(draft.payload, _full_proposal=1)
        db.session.commit()
    if clean_activity_draft(draft):
        db.session.commit()
    if draft.payload.get('_full_proposal') == 1:
        from app.routes.proposal import create_proposal
        return create_proposal(step, draft)
    from copy import deepcopy
    data = deepcopy(draft.payload or {})
    errors = []
    if step > 1 and not data.get('_proposal'):
        return redirect(url_for('workspace.create_activity', step=1))
    if request.method == 'POST':
        if step == 1:
            try:
                file = request.files.get('proposal')
                if file and file.filename or (not data.get('_proposal') and not request.form.get('save_draft')):
                    document, extracted = save_document(file)
                    data = dict(data, _proposal=document)
                    for key, value in extracted.items():
                        if not data.get(key):
                            data[key] = [value]
                    flash('Proposal saved. Review extracted details before publishing.' if document['readable'] else
                          'Proposal saved. Its text could not be extracted; enter the activity details manually.', 'info')
            except ValueError as exc:
                errors.append(str(exc))
        else:
            for key in ACTIVITY_FIELDS:
                if key in request.form:
                    data[key] = request.form.getlist(key)
            if step == 2:
                data['required_skills'] = request.form.getlist('required_skills')
                data['sdg_ids'] = request.form.getlist('sdg_ids')
                file = request.files.get('cover_image')
                if file and file.filename:
                    from app.services.activity_workflow import stage_cover
                    try:
                        metadata = stage_cover(file)
                        saved = dict(data.get('_files',{}))
                        previous = saved.get('cover_image')
                        saved['cover_image'] = metadata
                        data['_files'] = saved
                        if previous:
                            remove_staged_files({'cover_image':previous})
                    except ValueError as exc:
                        errors.append(str(exc))
            if step == 3:
                data['departments'] = request.form.getlist('departments')
        draft.payload = dict(data)
        target=request.form.get('save_step',type=int)
        if target is not None and target not in (1,2,3,4):abort(400)
        if not errors and step in (2,3) and not request.form.get('save_draft') and (target is None or target>step):
            from app.services.activity_fields import stage_errors
            errors.extend(stage_errors(data,step).values())
        if not errors and step == 4 and not request.form.get('save_step') and not request.form.get('save_draft'):
            event, errors = publish_draft(data)
            if not errors:
                db.session.add(event)
                db.session.flush()
                notify_audience(event)
                log_activity('activity_created', event, {'proposal': True})
                staged = data.get('_files',{})
                db.session.delete(draft)
                db.session.commit()
                remove_staged_files(staged)
                flash('Approved activity published.', 'success')
                return redirect(url_for('workspace.activity', event_id=event.id))
        db.session.commit()
        if not errors:
            return redirect(url_for('workspace.create_activity', step=step if request.form.get('save_draft') else request.form.get('save_step',type=int) or step + 1))
    data = MultiDict((key, value) for key, values in data.items() if not key.startswith('_')
                     for value in (values if isinstance(values, list) else [values]))
    from app.routes.coordinator import _activity_categories, _max_event_slots
    if data.get('category') and data.get('category') not in _activity_categories():
        errors.append('The saved category is archived or unavailable. Return to Activity Details and choose an available category.')
    saved_skills=set(data.getlist('required_skills'))
    available_skills={str(row.id) for row in Skill.query.filter_by(is_active=True).all()}
    if saved_skills-available_skills:
        errors.append('A saved required skill is archived or unavailable. Return to Activity Details and remove or replace the unavailable selection.')
    return render_template('workspace/create.html', step=step, data=data, errors=errors,
        proposal=draft.payload.get('_proposal'), saved_cover=draft.payload.get('_files',{}).get('cover_image'), skills=Skill.query.filter_by(is_active=True).order_by(Skill.name).all(),
        sdgs=SdgGoal.query.order_by(SdgGoal.number).all(), categories=_activity_categories(),
        max_slots=_max_event_slots(), now=local_now(),
        agencies=PartnerAgency.query.filter_by(campus_id=current_user.campus_id).all(),
        departments=audience_departments())


def publish_draft(payload, validate_only=False, draft=False):
    form = MultiDict((key, value) for key, values in payload.items() if key in ACTIVITY_FIELDS
                     for value in (values if isinstance(values, list) else [values]))
    from app.routes.coordinator import _activity_categories, _max_event_slots, _parse_event_schedule
    errors = []
    from app.services.hub_activity import validate_draft
    try:
        validate_draft(payload)
    except ValueError as exc:
        errors.append(str(exc))
    schedule, error = _parse_event_schedule(form)
    if error:
        errors.append(error)
    elif not schedule[1] or schedule[0] <= local_now() or schedule[0].tzinfo or schedule[1].tzinfo:
        errors.append('Choose a future start and a later end time in Philippine local time.')
    if not form.get('title', '').strip() or not form.get('description', '').strip():
        errors.append('Title and description are required.')
    if len(form.get('title', '')) > 200:
        errors.append('The title must be 200 characters or fewer.')
    if form.get('category') not in _activity_categories():
        errors.append('Choose an available category.')
    slots = form.get('slots', type=int)
    if slots is None or not 1 <= slots <= _max_event_slots():
        errors.append('Choose a valid number of volunteer slots.')
    target = form.get('target_participants', type=int)
    if form.get('target_participants') and (target is None or target < 1):
        errors.append('Total Participant Target must be positive when provided.')
    skills = Skill.query.filter(Skill.is_active.is_(True),Skill.id.in_(form.getlist('required_skills'))).all()
    sdgs = SdgGoal.query.filter(SdgGoal.id.in_(form.getlist('sdg_ids'))).all()
    if len(skills) != len(set(form.getlist('required_skills'))) or len(sdgs) != len(set(form.getlist('sdg_ids'))):
        errors.append('Choose available skills and goals.')
    if SdgGoal.query.count() and not sdgs:
        errors.append('Select at least one Sustainable Development Goal.')
    agreement = None
    if form.get('agreement_id'):
        agreement = PartnerAgreement.query.join(PartnerAgency).filter(
            PartnerAgreement.id == form.get('agreement_id', type=int), PartnerAgency.campus_id == current_user.campus_id).first()
        if not agreement or (schedule and not agreement.valid_from <= schedule[0].date() <= agreement.valid_until):
            errors.append('Choose a campus MOA valid on the activity date.')
    if not set(form.getlist('departments')) <= set(audience_departments()):
        errors.append('Choose audience departments from the campus list.')
    if not payload.get('_proposal'):
        errors.append('Upload the approved proposal first.')
    from app.services.activity_fields import partner_count,department_error
    partner_agency=agreement.agency if agreement else None
    if payload.get('_full_proposal')==1:
        from app.routes.proposal import stored_record
        agency_id=stored_record(payload).get('agency_id','')
        partner_agency=PartnerAgency.query.filter_by(id=int(agency_id),campus_id=current_user.campus_id).first() if agency_id.isascii() and agency_id.isdigit() and len(agency_id)<11 else None
    try:
        expected_partner=partner_count(form.get('expected_partner_participants'),target,partner_agency.id if partner_agency else None)
    except ValueError as exc:
        errors.append(str(exc));expected_partner=None
    department_problem=department_error(form.get('conducting_department',''),audience_departments())
    if department_problem:errors.append(department_problem)
    if errors:
        return None, errors
    from app.services.aop_goals import validate_links
    from app.reports import ReportError
    try:
        validate_links(form.getlist('aop_goal_ids'), current_user.campus_id, schedule[0], schedule[1])
    except ReportError as exc:
        return None, [str(exc)]
    if validate_only:
        return None, []
    event = Event(title=form['title'].strip(), description=form['description'].strip(), date=schedule[0],
        end_date=schedule[1], cancellation_deadline=schedule[2], location=form.get('location', ''),
        category=form['category'], slots=slots, target_participants=target,
        lifecycle_status='draft' if draft else 'approved',
        campus_id=current_user.campus_id, created_by_id=current_user.id, proposal_document=payload['_proposal'],
        conducting_department=form.get('conducting_department', '')[:150], participant_type=form.get('participant_type', '')[:100],
        audience={'departments': form.getlist('departments')},
        agreement_id=agreement.id if agreement else None)
    cover = payload.get('_files',{}).get('cover_image')
    if cover:
        from werkzeug.datastructures import FileStorage
        from app.routes.coordinator import _save_event_cover
        path = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'draft-uploads' / Path(cover['path']).name
        if not path.is_file():
            return None, ['The saved cover is unavailable. Return to Activity Details to upload it again.']
        try:
            saved = _save_event_cover(FileStorage(io.BytesIO(path.read_bytes()),filename=cover['name']))
        except ValueError as exc:
            return None, [str(exc)]
        event.cover_image_path = saved['path']
        event.cover_image_name = saved['original_name']
        event.cover_uploaded_by_id = current_user.id
        event.cover_uploaded_at = datetime.utcnow()
    event.required_skills_rel = skills
    event.sdgs = sdgs
    if expected_partner is not None:
        event.audience=dict(event.audience,expected_partner_participants=expected_partner,
                           expected_partner_agency_id=partner_agency.id if partner_agency else None)
    return event, []


def audience_departments():
    from app.campuses import campus_affiliations
    stored = [row[0] for row in db.session.query(User.college_affiliation).filter(
        User.campus_id == current_user.campus_id, User.college_affiliation.isnot(None)).distinct().all()]
    return sorted(set(campus_affiliations(current_user.campus) + stored))


def notify_audience(event):
    audience = event.audience or {}
    volunteers = User.query.filter_by(role='volunteer', campus_id=event.campus_id, _is_active=True)
    recipients = volunteers.filter(or_(User.id.in_(audience.get('volunteer_ids', [])),
        User.college_affiliation.in_(audience.get('departments', [])))).all()
    for user in recipients:
        notify(user.id, 'An activity for your campus', event.title, 'activity_invitation', event.id, commit=False)


@workspace_bp.route('/activities/<int:event_id>/proposal')
@login_required
@roles_required('coordinator', 'director', 'admin')
def proposal(event_id):
    event = owned_event(event_id)
    document = event.proposal_document
    if not document:
        abort(404)
    return private_document(document)


def private_document(document):
    folder = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
    path = folder / Path(document['path']).name
    if not path.is_file():
        abort(404)
    return send_file(path, as_attachment=True, download_name=document['name'])


def describe_agency(agency, today):
    """Derive MOA status from real agreement dates for campus partner views."""
    agreements = agency.agreements or []
    active, future = [], []
    if not agreements:
        agency.moa_status, agency.status_label, agency.active_reference = 'none', 'No MOA on file', None
    else:
        active = [agreement for agreement in agreements
                  if agreement.valid_from <= today <= agreement.valid_until]
        if active:
            agency.moa_status, agency.status_label = 'active', 'Active Valid'
            agency.active_reference = active[0].reference
        else:
            future = [agreement for agreement in agreements if agreement.valid_from > today]
            agency.moa_status = 'pending'
            agency.status_label = 'Upcoming MOA' if future else 'Pending Renewal'
            agency.active_reference = (future or agreements)[-1].reference
    agency.agreement_count = len(agreements)
    latest = active[0] if active else (future[0] if future else (agreements[-1] if agreements else None))
    agency.validity = (f'{latest.valid_from:%d %b %Y} – {latest.valid_until:%d %b %Y}'
                       if latest is not None else None)
    return agency


@workspace_bp.route('/partners', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def partners():
    if not current_user.campus_id:
        abort(403)
    if request.method == 'POST':
        return partner_new()
    if not request.args.get('activity_context'):
        from app.ui import staff_vite_entry
        return render_template('workspaces/react_staff.html',
            staff_screen='partners', staff_title='Partners & MOAs',
            staff_api_url=url_for('api_v1_staff.partners'), vite_entry=staff_vite_entry('ui/staff/main.tsx'))
    today = local_now().date()
    moa_status = request.args.get('moa_status', '').strip()
    if moa_status not in ('', 'active', 'pending', 'none'):
        abort(400, description='Choose a listed MOA status.')

    directory = [describe_agency(agency, today) for agency in PartnerAgency.query.filter_by(
        campus_id=current_user.campus_id).all()]
    summary = dict(total=len(directory),
                   active=sum(agency.moa_status == 'active' for agency in directory),
                   pending=sum(agency.moa_status != 'active' for agency in directory))
    search = request.args.get('q', '').strip()[:200]
    query = PartnerAgency.query.filter_by(campus_id=current_user.campus_id)
    if search:
        query = query.filter(or_(PartnerAgency.name.icontains(search, autoescape=True),
                                 PartnerAgency.contact_name.icontains(search, autoescape=True),
                                 PartnerAgency.email.icontains(search, autoescape=True)))
    rows = [describe_agency(agency, today) for agency in query.order_by(PartnerAgency.name, PartnerAgency.id).all()]
    if moa_status:
        rows = [agency for agency in rows if agency.moa_status == moa_status]
    per_page = 25
    total = len(rows)
    pages = max(1, (total + per_page - 1) // per_page)
    number = min(max(1, request.args.get('page', 1, type=int)), pages)
    pagination = SimpleNamespace(items=rows[(number-1)*per_page:number*per_page], total=total,
        pages=pages, page=number, per_page=per_page, has_prev=number > 1, has_next=number < pages,
        prev_num=number-1, next_num=number+1)
    return render_template('workspace/partners.html', agencies=pagination.items, pagination=pagination,
                           search=search, moa_status=moa_status, summary=summary, today=today,
                           year=local_now().year)


@workspace_bp.route('/partners/<int:agency_id>', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def partner(agency_id):
    if request.method == 'POST':
        return agreement_new(agency_id)
    agency = partner_agency(agency_id)
    if not request.args.get('activity_context'):
        from app.ui import staff_vite_entry
        return render_template('workspaces/react_staff.html',
            staff_screen='partners', staff_title='Partners & MOAs',
            staff_api_url=url_for('api_v1_staff.partners', record=agency_id),
            vite_entry=staff_vite_entry('ui/staff/main.tsx'))
    today = local_now().date()
    describe_agency(agency, today)
    pagination = db.paginate(PartnerAgreement.query.filter_by(agency_id=agency.id).order_by(
        PartnerAgreement.valid_until.desc(), PartnerAgreement.id.desc()).statement,
        per_page=25, max_per_page=25, error_out=False)
    activity_draft = draft_for('activity:new') if request.args.get('activity_context') == 'create' else None
    return render_template('workspace/partner.html', agency=agency, pagination=pagination,
                           full_proposal_context=bool(activity_draft and activity_draft.payload.get('_full_proposal')==1),
                           today=today, campus_name=current_user.campus.name)


def partner_agency(agency_id):
    if not current_user.campus_id:
        abort(403)
    return PartnerAgency.query.options(lazyload(PartnerAgency.agreements)).filter_by(
        id=agency_id, campus_id=current_user.campus_id).first_or_404()


def partner_url(endpoint, **values):
    from app.ui import linked_url
    if request.args.get('activity_context') == 'create':
        values['activity_context'] = 'create'
    return linked_url(endpoint, **values)


@workspace_bp.app_context_processor
def partner_template_helpers():
    return dict(partner_url=partner_url)


def partner_form_key(endpoint, agency_id=None):
    from urllib.parse import urlsplit
    key = request.args.get('resume') or request.form.get('_draft_key')
    if not key:
        return 'form:' + url_for(endpoint, **({'agency_id': agency_id} if agency_id else {}))
    if not key.startswith('form:/') or len(key) > 160:
        abort(400)
    from werkzeug.exceptions import HTTPException
    try:
        source, values = current_app.url_map.bind('').match(urlsplit(key[5:]).path, method='GET')
    except HTTPException:
        abort(400)
    allowed = {endpoint, 'workspace.partners' if endpoint == 'workspace.partner_new' else
               'workspace.partner' if endpoint == 'workspace.agreement_new' else endpoint}
    if source not in allowed or values.get('agency_id') != agency_id:
        abort(400)
    draft = draft_for(key)
    if request.args.get('resume') and not draft:
        abort(404)
    return key


@workspace_bp.route('/partners/new', methods=['GET', 'POST'])
@workspace_bp.route('/partners/<int:agency_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def partner_new(agency_id=None):
    if not current_user.campus_id:
        abort(403)
    agency = partner_agency(agency_id) if agency_id else None
    key = partner_form_key('workspace.partner_new', agency_id)
    errors = {}
    if request.method == 'POST':
        values = {name: request.form.get(name, '').strip() for name in ('name','contact_name','email','phone')}
        for name, limit in [('name',200),('contact_name',150),('email',120),('phone',50)]:
            if name in ('name','contact_name') and not values[name]:
                errors[name] = 'Complete this required field.'
            elif len(values[name]) > limit:
                errors[name] = f'Use {limit} characters or fewer.'
        if not errors:
            if agency is None:
                agency = PartnerAgency(campus_id=current_user.campus_id)
                db.session.add(agency)
            for name, value in values.items():
                setattr(agency, name, value)
            db.session.commit()
            flash('Agency details saved.', 'success')
            if request.accept_mimetypes.best == 'application/json':
                return jsonify(redirect_url=url_for('workspace.partners', record=agency.id))
            if agency_id:
                from app.ui import back_url
                return redirect(back_url('workspace.partner', agency_id=agency.id))
            return redirect(partner_url('workspace.partner', agency_id=agency.id))
        if request.accept_mimetypes.best == 'application/json':
            return jsonify(errors=errors), 400
    return render_template('workspace/partner_form.html', agency=agency, form_key=key, errors=errors)


@workspace_bp.route('/partners/<int:agency_id>/agreements/new', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def agreement_new(agency_id):
    agency = partner_agency(agency_id)
    key = partner_form_key('workspace.agreement_new', agency_id)
    errors = {}
    if request.method == 'POST':
        dates = {}
        for field in ('valid_from','valid_until'):
            try:
                dates[field] = date.fromisoformat(request.form.get(field, ''))
            except ValueError:
                errors[field] = 'Choose a valid date.'
        reference = request.form.get('reference', '').strip()
        if not reference or len(reference) > 150:
            errors['reference'] = 'Provide an agreement reference of 150 characters or fewer.'
        if len(dates) == 2 and dates['valid_until'] < dates['valid_from']:
            errors['valid_until'] = 'Valid Until must be on or after Valid From.'
        if not errors:
            try:
                document, _ = save_document(request.files.get('document'))
            except ValueError as exc:
                errors['document'] = str(exc)
        if not errors:
            start, end = dates['valid_from'], dates['valid_until']
            agreement = PartnerAgreement(agency_id=agency.id, reference=reference, valid_from=start, valid_until=end, document=document)
            db.session.add(agreement)
            db.session.commit()
            flash('Agreement saved.', 'success')
            if request.accept_mimetypes.best == 'application/json':
                return jsonify(redirect_url=url_for('workspace.partners', record=agency.id))
            return redirect(partner_url('workspace.agreement_detail', agency_id=agency.id, agreement_id=agreement.id))
        if request.accept_mimetypes.best == 'application/json':
            return jsonify(errors=errors), 400
    return render_template('workspace/agreement_form.html', agency=agency, errors=errors, form_key=key)


@workspace_bp.route('/partners/<int:agency_id>/agreements/<int:agreement_id>')
@login_required
@role_required('coordinator')
def agreement_detail(agency_id, agreement_id):
    agency = partner_agency(agency_id)
    agreement = PartnerAgreement.query.filter_by(id=agreement_id, agency_id=agency.id).first_or_404()
    draft = draft_for('activity:new') if request.args.get('activity_context') == 'create' else None
    start = partner_activity_date(draft)
    return render_template('workspace/agreement.html', agency=agency, agreement=agreement,
        today=local_now().date(), draft=draft, activity_date=start,
        applicable=bool(start and agreement.valid_from <= start <= agreement.valid_until))


def partner_activity_date(draft):
    if not draft or not draft.payload.get('_proposal'):
        return None
    try:
        return datetime.fromisoformat(draft.payload['date'][0]).date()
    except (KeyError, IndexError, ValueError, TypeError):
        return None


@workspace_bp.route('/partners/<int:agency_id>/agreements/<int:agreement_id>/use', methods=['POST'])
@login_required
@role_required('coordinator')
def agreement_use(agency_id, agreement_id):
    agency = partner_agency(agency_id)
    agreement = PartnerAgreement.query.filter_by(id=agreement_id, agency_id=agency.id).first_or_404()
    if request.args.get('activity_context') != 'create':
        abort(400)
    draft = draft_for('activity:new')
    start = partner_activity_date(draft)
    if not start or not agreement.valid_from <= start <= agreement.valid_until:
        flash('Choose an agreement covering the saved activity start date. Complete Activity Details first if needed.', 'error')
        return redirect(partner_url('workspace.agreement_detail', agency_id=agency.id, agreement_id=agreement.id))
    draft.payload = dict(draft.payload, agreement_id=[str(agreement.id)])
    if draft.payload.get('_full_proposal') == 1:
        from app.routes.proposal import stored_record
        record = stored_record(draft.payload)
        record.update(agency_id=str(agency.id),partnership_status='existing')
        from app.services.proposal_record import normalize_record
        record=normalize_record(record)
        draft.payload = dict(draft.payload,proposal_record=[json.dumps(record,ensure_ascii=False)])
    db.session.commit()
    flash('MOA selected for your activity draft.', 'success')
    return redirect(url_for('workspace.create_activity', step=3))


@workspace_bp.route('/partners/<int:agency_id>/moa/<int:agreement_id>')
@login_required
@role_required('coordinator')
def moa(agency_id, agreement_id):
    agency = PartnerAgency.query.filter_by(id=agency_id, campus_id=current_user.campus_id).first_or_404()
    agreement = PartnerAgreement.query.filter_by(id=agreement_id, agency_id=agency.id).first_or_404()
    return private_document(agreement.document)


@workspace_bp.route('/activities/<int:event_id>/external/new', methods=['GET', 'POST'], endpoint='external_new')
@workspace_bp.route('/activities/<int:event_id>/external', methods=['GET', 'POST'])
@login_required
@role_required('coordinator')
def external(event_id):
    from app.services import roster_identity, hub_tracking
    if request.method == 'POST':
        hub_tracking.reserve_sqlite_writer()
    event = owned_event(event_id, lock=request.method == 'POST')
    from app.ui import roster_link
    errors = {}
    agencies = PartnerAgency.query.filter_by(campus_id=event.campus_id).order_by(PartnerAgency.name).all()
    adding = request.form.get('action') != 'attendance' if request.method == 'POST' else request.endpoint == 'workspace.external_new'
    values = {key:request.form.get(key,'') for key in ('group_name','roster','mark_present','agency_id')}
    def entry_response(code=200, editable=None):
        if request.method == 'POST' and request.accept_mimetypes.best == 'application/json':
            return jsonify(errors=errors), code
        allowed = external_registration_open(event) if editable is None else editable
        return render_template('workspace/external_form.html',event=event,errors=errors,values=values,agencies=agencies,
                               editable=allowed,attendance_editable=allowed and attendance_open(event),now=local_now()),code
    if request.method == 'POST':
        if adding and not external_registration_open(event):
            errors['roster'] = 'External registration is closed. These participants were not saved.'
            return entry_response(409,editable=False)
        if not adding and not attendance_open(event):
            abort(409, description=ATTENDANCE_HOURS)
        if adding and request.form.get('mark_present') == 'yes' and not attendance_open(event):
            errors['roster'] = ATTENDANCE_HOURS + ' Submit names without marking attendance.'
            return entry_response(409)
        if request.form.get('action') == 'attendance':
            from app.services.activity_workflow import attendance_changes, attendance_conflict
            ids, statuses, expected = attendance_changes(request.form)
            rows = Registration.query.filter(Registration.id.in_(ids), Registration.event_id == event.id,
                Registration.external_participant_id.isnot(None), Registration.status != 'cancelled').populate_existing().with_for_update().all()
            if len(rows) != len(ids):
                abort(403)
            if attendance_conflict(rows, expected):
                return jsonify(error='Attendance changed elsewhere. Reload the roster and review your marks. Nothing was saved.'), 409
            values = dict(zip(ids, statuses))
            if roster_identity.repeated_presence(event.id, values):
                return jsonify(error='Two attended entries share an email. Review the roster. No marks saved.'), 409
            for row in rows:
                status = values[row.id]
                if not status:
                    continue
                if status=='excused' and row.attendance_record and row.attendance_record.status=='excused':
                    continue
                if status not in ('present', 'absent'):
                    abort(400)
                if row.attendance_record:
                    row.attendance_record.status = status
                else:
                    db.session.add(Attendance(registration_id=row.id, event_id=event.id, status=status))
            if not attendance_open(event):
                db.session.rollback()
                abort(409)
            db.session.commit()
            flash('External attendance saved.', 'success')
            if request.form.get('workspace_view') == '1':
                return redirect(url_for('workspaces.activities', tab='all', year=event.date.year,
                    record=event.id, detail='attendance', roster='external'))
            return redirect(roster_link('workspace.external', event.id))
        group_name = request.form.get('group_name', '').strip()[:150]
        agency_id = request.form.get('agency_id', '').strip()
        agency = None
        if agency_id:
            if not agency_id.isdigit() or not any(row.id == int(agency_id) for row in agencies):
                errors['agency_id'] = 'Choose a listed agency for this campus.'
                return entry_response(400)
            agency = next(row for row in agencies if row.id == int(agency_id))
        raw = request.form.get('roster', '')
        upload = request.files.get('roster_file')
        if upload and upload.filename:
            try:
                raw = upload.read(100001).decode('utf-8-sig')
            except UnicodeError:
                errors['roster_file'] = 'Use a UTF-8 CSV file. Select the file again before retrying.'
                raw = ''
        rows = list(csv.reader(io.StringIO(raw))) if len(raw) <= 100000 else []
        if not rows or len(rows) > 100 or any(not r or not r[0].strip() or len(r[0]) > 100 for r in rows):
            errors['roster'] = 'Enter 1–100 named people, one per line: name,email (email optional).'
        elif any(len(row) > 1 and len(row[1].strip()) > 120 for row in rows):
            errors['roster'] = 'Use email addresses of 120 characters or fewer.'
        elif conflict := roster_identity.roster_conflicts(event.id, rows):
            field = 'roster_file' if upload and upload.filename else 'roster'
            errors[field] = conflict
            return entry_response(409)
        else:
            group = ExternalGroup(event_id=event.id, name=group_name or 'Individual volunteers',
                                  agency_id=agency.id if agency else None, unaffiliated=agency is None)
            db.session.add(group)
            db.session.flush()
            import uuid
            for row in rows:
                person = ExternalParticipant(id_number='EXT-' + uuid.uuid4().hex, name=row[0].strip(),
                    email=row[1].strip()[:120] if len(row) > 1 else None, group_id=group.id)
                db.session.add(person)
                db.session.flush()
                registration = Registration(event_id=event.id, external_participant_id=person.id, status='confirmed')
                db.session.add(registration)
                db.session.flush()
                if request.form.get('mark_present') == 'yes':
                    db.session.add(Attendance(registration_id=registration.id, event_id=event.id, status='present'))
            if not external_registration_open(event) or (request.form.get('mark_present') == 'yes' and not attendance_open(event)):
                db.session.rollback()
                errors['roster'] = 'Registration or attendance closed before the roster was saved. No participants were added.'
                return entry_response(409,editable=False)
            db.session.commit()
            flash('Named external roster saved.', 'success')
            if request.accept_mimetypes.best == 'application/json':
                return jsonify(redirect_url=url_for('workspaces.activities', tab='all', year=event.date.year,
                    record=event.id, detail='participants'))
            return redirect(roster_link('workspace.external', event.id))
    if adding:
        return entry_response(400 if 'roster_file' in errors else 200)
    groups = ExternalGroup.query.filter_by(event_id=event.id).all()
    query = Registration.query.join(ExternalParticipant).filter(Registration.event_id == event.id,
        Registration.external_participant_id.isnot(None), Registration.status != 'cancelled')
    search = request.args.get('q', '').strip()[:200]
    if search:
        query = query.filter(or_(ExternalParticipant.name.icontains(search, autoescape=True),
                                 ExternalParticipant.email.icontains(search, autoescape=True)))
    attendance_status = request.args.get('attendance_status', '')
    if attendance_status not in ('','unmarked','present','absent','excused'):
        abort(400)
    from app.services.attendance_state import roster_filter
    query=roster_filter(query,attendance_status,event)
    from app.pagination import paginate
    pagination = paginate(query.order_by(ExternalParticipant.name, Registration.id), per_page=25)
    return render_template('workspace/external.html', event=event, groups=groups, registrations=pagination.items,
                           pagination=pagination, errors=errors, editable=attendance_open(event), agencies=agencies,
                           can_register=external_registration_open(event),now=local_now())


def external_agency_summary(event_ids):
    """Count external registrations by the agency on their roster group."""
    if not event_ids:
        return []
    rows = db.session.query(ExternalGroup.agency_id, ExternalGroup.unaffiliated,
                            PartnerAgency.name, func.count(Registration.id)).join(
        ExternalParticipant, ExternalParticipant.group_id == ExternalGroup.id).join(
        Registration, Registration.external_participant_id == ExternalParticipant.id).outerjoin(
        PartnerAgency, PartnerAgency.id == ExternalGroup.agency_id).filter(
        Registration.event_id.in_(event_ids), Registration.status != 'cancelled').group_by(
        ExternalGroup.agency_id, ExternalGroup.unaffiliated, PartnerAgency.name).all()
    return sorted([dict(label=name if agency_id and name else (
        'Unaffiliated / Other' if unaffiliated else 'Unassigned'), total=total)
        for agency_id, unaffiliated, name, total in rows], key=lambda row: row['label'])


def report_data(args=None, forced_campus=None):
    from app.services.workspace_reports import workspace_report
    data = workspace_report(scoped_events(), args if args is not None else request.args,
                            current_user, local_now(), forced_campus)
    data['external_agencies'] = external_agency_summary([row['event'].id for row in data['rows']])
    return data


@workspace_bp.route('/overview')
@login_required
@roles_required('director', 'admin', 'coordinator')
def overview():
    from app.services.workspace_reports import follow_up_items
    from app.services.staff_overview import overview_context
    data = report_data()
    if current_user.role == 'director':
        from app.services.aop_goals import dataset
        from app.services.staff_overview import aop_achievement
        data['aop_achievement'] = aop_achievement(data, dataset(data['year']))
    elif current_user.role == 'coordinator':
        from app.services.staff_overview import campus_aop_achievement
        data['campus_achievement'] = campus_aop_achievement(data)
    findings = follow_up_items(data)
    from app.services import finding_reviews
    reviews_ready = finding_reviews.available()
    review_data = finding_reviews.canonical(request.args) if reviews_ready and current_user.role=='director' and any(request.args.get(k) for k in ('sex','affiliation','college_affiliation','attention')) else data
    review_summary = finding_reviews.summary(review_data) if reviews_ready and current_user.role=='director' else None
    attention_summary=review_summary or dict(total=len(findings),follow_up_sent=0,
        groups=[dict(key=key,label=label,total=sum(f['code'] in codes for f in findings))
                for key,(label,codes) in finding_reviews.GROUPS.items()])
    agenda = []
    if current_user.role == 'coordinator':
        now = data['now']
        agenda = scoped_events().filter(Event.lifecycle_status == 'approved',
            or_(Event.date > now, db.and_(Event.date <= now, Event.end_date > now))
        ).order_by(Event.date, Event.id).limit(5).all()
    from app.services import hub_tracking
    next_cycle = data['year'] + 1
    pending_masterlist = None
    if current_user.role == 'director':
        from app.models.simple_hub import ProposalCall, ProposalMasterlist
        campuses = {row['id']: row['name'] for row in data['campus_chart']}
        pending = (ProposalMasterlist.query.join(ProposalCall)
                   .filter(hub_tracking.call_cycle() == data['year'],
                           ProposalMasterlist.campus_id.in_(campuses.keys()),
                           ProposalMasterlist.status == 'endorsed')
                   .with_entities(ProposalMasterlist.id, ProposalMasterlist.campus_id)
                   .limit(2).all())
        if len(pending) == 1:
            pending_masterlist = dict(id=pending[0].id, campus=campuses[pending[0].campus_id])
    return render_template('workspace/overview.html', **data, **overview_context(data, findings),
                           pending_masterlist=pending_masterlist,
                           follow_ups=findings, agenda=agenda,reviews_ready=reviews_ready,review_summary=review_summary,attention_summary=attention_summary,
                           next_cycle=next_cycle if next_cycle <= 2100 and not hub_tracking.call_published(next_cycle) else None)


@workspace_bp.route('/reports')
@login_required
@roles_required('director', 'admin', 'coordinator')
def reports():
    return render_template('workspace/reports.html')


@workspace_bp.route('/follow-up/advice')
@login_required
@roles_required('director', 'admin')
def finding_advice():
    from app.services.workspace_reports import follow_up_items
    from app.services.staff_overview import FINDING_LABELS
    event_id = request.args.get('event_id', type=int)
    code = request.args.get('finding_type', '')
    if not event_id or code not in FINDING_LABELS:
        abort(400, description='Choose an activity finding from Tasks and reviews.')
    event = owned_event(event_id)
    data = report_data()
    item = next((row for row in follow_up_items(data)
                 if row.get('event') is not None and row['event'].id == event.id and row['code'] == code), None)
    if item is None:
        abort(404, description='This finding is no longer present in the selected scope.')
    advice = {
        'record_attendance': 'Ask the campus Coordinator to record attendance before midnight on the scheduled end date.',
        'pending_attendance': 'Attendance is locked. Keep the missing outcomes visible and ask the Coordinator to document the gap. Do not infer absence or change historical attendance.',
        'schedule_limit': 'Attendance remains read-only because the end time was not recorded. Ask the Coordinator to document the limitation and include an exact end time when planning future activities.',
        'missed_targets': 'Review participant outreach, timing and the recorded target with the campus Coordinator before planning the next activity. Do not change the completed activity to match its target.',
        'low_attendance': 'Review participant reminders, access and scheduling with the campus Coordinator. The recorded rate is a signal for discussion, not proof of a cause.',
    }
    return render_template('workspace/finding_advice.html', item=item,
                           advice=advice.get(code, 'Review the evidence with the campus Coordinator.'), **data)


def _sent_guidance(items, data):
    """Match reminders to current evidence when review storage is disabled."""
    from app.models.notification import Notification, matches_guidance_evidence
    campuses = {item['campus'].id for item in items if item['campus']}
    event_ids = {item['event'].id for item in items if item['event']}
    notes = db.session.query(Notification.message).join(User, User.id == Notification.user_id).filter(
        Notification.notification_type == 'campus_guidance', User.role == 'coordinator',
        or_(Notification.related_event_id.is_(None), Notification.related_event_id.in_(event_ids)),
        User.campus_id.in_(campuses)).order_by(Notification.id.desc())
    sent = {}
    for message, in notes:
        try:
            payload = json.loads(message)
            identity = payload['identity']
            if payload['version'] != 1 or identity['goal_year'] != data['year']:
                continue
            if identity['rule'] == 'no_activities':
                scope = identity['scope']
                if (scope.get('start_date') != [str(data['start'])] or
                        scope.get('end_date') != [str(data['end'])]):
                    continue
            key = (identity['campus_id'], identity['rule'], identity.get('event_id'))
            if isinstance(payload['text'], str):
                sent.setdefault(key, payload)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    for item in items:
        key = (item['campus'].id if item['campus'] else None, item['code'],
               item['event'].id if item['event'] else None)
        item['sent'] = (key in sent if item['code'] == 'no_activities' else
                        matches_guidance_evidence(sent.get(key, {}), item['evidence']))


@workspace_bp.route('/follow-up')
@login_required
@roles_required('director', 'admin', 'coordinator')
def follow_up():
    from app.services import finding_reviews
    if finding_reviews.available() and (current_user.role!='coordinator' or request.args.get('review_tab')=='reviewed'):
        from app.routes.finding_reviews import queue_view
        return queue_view(request.args)
    from app.services.workspace_reports import follow_up_items
    from app.services.staff_overview import FINDING_LABELS
    finding_type = request.args.get('finding_type','')
    if len(request.args.getlist('finding_type')) > 1 or (finding_type and finding_type not in FINDING_LABELS):
        abort(400, description='Choose a listed finding type.')
    review_group=request.args.get('review_group','')
    if len(request.args.getlist('review_group'))>1 or review_group not in ('',*finding_reviews.GROUPS):
        abort(400,description='Choose a listed review category.')
    queue_tab = 'reviewed' if request.args.get('review_tab') == 'reviewed' else request.args.get('queue_tab', 'active')
    if queue_tab not in ('active', 'your_action', 'waiting', 'reviewed'):
        abort(400, description='Choose a listed queue view.')
    data = report_data()
    reviewed_count = (finding_reviews.history_query(finding_reviews.canonical(request.args)).count()
                      if finding_reviews.available() and current_user.role=='coordinator' else None)
    if current_user.role == 'director':
        actions = finding_reviews.proposal_history(data)
        reviewed_count = actions.count()
    now = data['now']
    items = follow_up_items(data)
    if finding_reviews.available() and current_user.role=='coordinator':
        from app.models.finding_review import FindingReview
        for item, entry in zip(items, finding_reviews.generated(data)):
            built=finding_reviews.item_for(entry)
            item['key']=built['key']; item['token']=built['token']
            item['revision']=built['revision']; item['version']=built['version']
        closed={row.finding_key for row in FindingReview.query.filter_by(
            status='closed',campus_id=current_user.campus_id).all()}
        items=[item for item in items if item.get('key') not in closed]
    for item in items:
        code = item['code']
        event = item.get('event')
        if code in ('no_targets','remaining_goals'):
            item['phase'] = 'annual'
        elif event is not None and getattr(event,'end_date',None) is not None:
            item['phase'] = 'current' if event.end_date >= now else 'past'
        elif event is not None:
            item['phase'] = 'current' if event.date >= now else 'past'
        else:
            item['phase'] = 'current'
    if current_user.role == 'director':
        _sent_guidance(items, data)
        waiting = [item for item in items if item['sent']]
        pending = [item for item in items if not item['sent']]
        items = waiting if queue_tab == 'waiting' else pending
        queue_counts = dict(active=len(pending), your_action=sum(bool(i['has_coordinator']) for i in pending),
                            waiting=len(waiting))
    else:
        queue_counts = dict(active=len(items), your_action=sum(bool(i['has_coordinator']) for i in items),
                            waiting=sum(not i['has_coordinator'] for i in items))
    category_counts = {key: sum(item['code'] in codes for item in items) for key, (_, codes) in finding_reviews.GROUPS.items()}
    if finding_type:
        items = [item for item in items if item['code'] == finding_type]
    if review_group:
        items = [item for item in items if item['code'] in finding_reviews.GROUPS[review_group][1]]
    if queue_tab == 'your_action':
        items = [item for item in items if item['has_coordinator']]
    elif queue_tab == 'waiting' and current_user.role != 'director':
        items = [item for item in items if not item['has_coordinator']]
    elif queue_tab == 'reviewed':
        items = []
    if request.args.get('sort') in ('newest', 'oldest'):
        items.sort(key=lambda item: item['event'].date if item['event'] else datetime(data['year'], 1, 1),
                   reverse=request.args['sort'] == 'newest')
    # The queue is bounded in the UI even when the report scope spans many years.
    page = request.args.get('page',1,type=int)
    if page is None or page < 1:
        abort(400)
    phases = {'current':sum(1 for i in items if i['phase']=='current'),
              'past':sum(1 for i in items if i['phase']=='past'),
              'annual':sum(1 for i in items if i['phase']=='annual')}
    show_actions = queue_tab == 'reviewed' and current_user.role == 'director'
    if show_actions:
        category_counts = {key: reviewed_count if key == 'annual' else 0 for key in category_counts}
    total = (reviewed_count if show_actions and not finding_type and review_group in ('', 'annual')
             else len(items))
    pages = max(1,(total+4)//5)
    if page > pages:
        page = pages
    page_items = items[(page-1)*5:page*5]
    if show_actions and total:
        from app.routes.finding_reviews import reviewed_rows
        page_items = reviewed_rows(None, actions, data['year'], (page-1)*5, 5)
    first_row = (page-1)*5+1 if total else 0
    last_row = min(page*5,total)
    return render_template('workspace/follow_up.html', **data, items=page_items,
                           finding_type=finding_type,finding_label=FINDING_LABELS.get(finding_type),reviews_ready=finding_reviews.available(),
                           reviewed_count=reviewed_count,
                           review_group=review_group,groups=finding_reviews.GROUPS,finding_labels=FINDING_LABELS,
                           category_counts=category_counts,
                           queue_tab=queue_tab, queue_counts=queue_counts,
                           total=total, page=page, pages=pages, phases=phases,
                           first_row=first_row, last_row=last_row)


@workspace_bp.route('/campuses/<int:campus_id>')
@login_required
@roles_required('director', 'admin')
def campus(campus_id):
    campus = db.session.get(Campus,campus_id)
    if not campus:
        abort(404)
    from app.services.workspace_reports import follow_up_items
    data = report_data(forced_campus=campus.id)
    return render_template('workspace/campus.html', **data, campus=campus, follow_ups=follow_up_items(data))


@workspace_bp.route('/recognition')
@login_required
@roles_required('director', 'admin')
def recognition():
    year = request.args.get('award_year',local_now().year,type=int)
    if year is None or not 1900 <= year <= 9998:
        abort(400,description='Choose a valid recognition year.')
    from app.recommendation.analytics import AnalyticsAggregator
    return render_template('workspace/recognition.html',award_year=year,
                           leaderboards=AnalyticsAggregator.award_leaderboards(year))


@workspace_bp.route('/reports/people')
@login_required
@roles_required('director', 'admin', 'coordinator')
def people_insights():
    from app.models.user import Interest, user_skills, user_interests
    campus_id = current_user.campus_id if current_user.role == 'coordinator' else request.args.get('campus_id',type=int)
    users = User.query
    if current_user.role == 'coordinator' and not campus_id:
        abort(403)
    if campus_id:
        users = users.filter_by(campus_id=campus_id)
    ids = users.with_entities(User.id).statement
    roles = users.with_entities(User.role,func.count(User.id)).group_by(User.role).order_by(User.role).all()
    def popular(model, junction, column):
        return db.session.query(model.name,func.count(junction.c.user_id)).join(
            junction, model.id == column).filter(junction.c.user_id.in_(ids)).group_by(model.id,model.name).order_by(
            func.count(junction.c.user_id).desc(),model.name).limit(10).all()
    return render_template('workspace/people_insights.html',total=users.count(),roles=roles,
        skills=popular(Skill,user_skills,user_skills.c.skill_id),
        interests=popular(Interest,user_interests,user_interests.c.interest_id),
        campus_id=campus_id,campuses=Campus.query.order_by(Campus.name).all())


@workspace_bp.route('/reports/results')
@login_required
@roles_required('director', 'admin', 'coordinator')
def report_results():
    from app.services.workspace_reports import sdg_alignment_summary
    data = report_data()
    data['sdg_alignment'] = sdg_alignment_summary(data['rows'])
    view = request.args.get('view', 'summary')
    if view not in ('summary', 'activities', 'participation'):
        view = 'summary'
    page = request.args.get('page', 1, type=int)
    total = len(data['rows'])
    pages = max(1, (total + 24) // 25)
    if not 1 <= page <= pages:
        abort(404)
    data['rows'] = data['rows'][(page - 1) * 25:page * 25]
    return render_template('workspace/results.html', **data, page=page, pages=pages, total=total, report_view=view)


@workspace_bp.route('/reports/activities/<int:event_id>')
@login_required
@roles_required('director', 'admin', 'coordinator')
def activity_report(event_id):
    """Read one authorized activity using the same effective scope as its exports."""
    event = owned_event(event_id)
    from app.ui import vite_entry
    if vite_entry('ui/activities/main.tsx'):
        return redirect(url_for('workspaces.activities', tab='all', year=event.date.year,
                                record=event.id, detail='results', view='react'))
    args = request.args.copy()
    args.setlist('event_id', [str(event.id)])
    args.setdefault('period', 'all')
    args.setdefault('year', str(event.date.year))
    data = report_data(args)
    row = next((row for row in data['rows'] if row['event'].id == event.id), None)
    if row is None:
        abort(404, description='This activity is outside the selected report scope.')
    roster = None
    if event.date <= local_now():
        query = Registration.query.filter_by(event_id=event.id).options(
            joinedload(Registration.user), joinedload(Registration.external_participant),
            joinedload(Registration.attendance_record)).order_by(Registration.id)
        from app.services.workspace_reports import report_roster
        query = report_roster(query,args)
        roster = db.paginate(query.statement, page=max(1, request.args.get('roster_page', 1, type=int)),
                             per_page=25, error_out=False)
    return render_template('workspace/activity_report.html', **data, row=row, event=event,
                           roster=roster, agency_summary=external_agency_summary([event.id]),
                           export_query=args.to_dict(flat=False))


@workspace_bp.route('/reports/aop')
@login_required
@roles_required('director', 'admin', 'coordinator')
def aop():
    data = report_data()
    from app.annual_goals import summarize
    data['campus_rollup'] = summarize([row for campus in data['campus_goals'] for row in campus['rows']], data['year'])
    groups = {}
    for row in data['goals']['rows']:
        if 'AOP' in row['plan_types'] and row['verified']:
            groups.setdefault(row['unit'], []).append(dict(name=row['name'], target=float(row['target']), actual=float(row['actual'])))
    data['target_groups'] = groups
    return render_template('workspace/aop.html', **data)


@workspace_bp.route('/reports/export/<format>')
@login_required
@roles_required('director', 'admin', 'coordinator')
def export(format):
    if format not in ('csv', 'pdf', 'xlsx'):
        abort(404)
    data = report_data()
    if request.args.get('sample') == '1':
        abort(400, description='Sample data cannot be exported as an official report.')
    if request.args.get('report') == 'aop':
        return export_aop(data, format)
    from app.services.report_layout import build_pdf, format_workbook, report_table
    from app.reports import csv_safe
    campus_chart = list(data['campus_chart'])
    unassigned = sum(1 for row in data['rows'] if row['conducted'] and row['event'].campus_id is None)
    if unassigned:
        campus_chart.append(dict(name='Unassigned', count=unassigned))
    generated = data['now'].strftime('%Y-%m-%d %H:%M PHT')
    headers = ['Activity', 'Campus', 'Conducting department', 'Start (Philippine time)', 'Status', 'Conducted', 'Recorded attendees']
    values = [[r['event'].title, r['event'].campus.name if r['event'].campus else 'Unassigned',
               r['event'].conducting_department or 'Not recorded', str(r['event'].date), r['event'].lifecycle_status,
               'Yes' if r['conducted'] else 'No', r['attendees']] for r in data['rows']]
    supplemental_headers = ['Registrations','Internal','External','Recorded present','Completed participation','Attendance rate (%)','Total participant target','Target outcome','Attendance recording','Not Attended (System Default)']
    supplemental_values = [[r['metrics']['registrations'],r['metrics']['internal'],r['metrics']['external'],
        r['metrics']['present'],r['metrics']['completed'],r['participation']['rate'] if r['participation']['rate'] is not None else r['participation']['rate_label'],
        r['event'].target_participants if r['event'].target_participants is not None else 'Not set',
        r['participation']['target_label'],r['participation']['recording'],r['metrics']['defaulted']] for r in data['rows']]
    headers += supplemental_headers
    for row,extra in zip(values,supplemental_values):
        row.extend(extra)
    from app.services.workspace_reports import SEX_LABELS
    sex_headers = ['Verified Attendance: ' + label for label in SEX_LABELS.values()]
    headers += sex_headers
    for row, report_row in zip(values, data['rows']):
        row.extend(sum(report_row['sex_counts'][key].values()) for key in SEX_LABELS)
    headers += ['Target assessment scope', 'Whole-activity recorded present',
                'End (Philippine time)', 'Location', 'Category', 'SDGs', 'Reporting period', 'Filters']
    details = []
    for row, report_row in zip(values, data['rows']):
        event = report_row['event']
        sdgs = ', '.join(str(goal.number) for goal in event.sdgs)
        details.append([event.title, event.end_date, event.location, event.category, sdgs])
        row.extend(['Whole Activity', report_row['participation']['whole_present'],
                    *details[-1][1:], data['period_label'], data['scope_label']])
    from app.services.attendance_state import label as attendance_label,state as attendance_state
    roster_headers = ['Volunteer', 'Participant type', 'Registration', 'Attendance','Attendance Basis']
    roster = []
    if data['event_id'] and data['rows'] and data['rows'][0]['event'].date <= local_now():
        from app.services.workspace_reports import report_roster
        query=report_roster(Registration.query.filter_by(event_id=data['event_id']),request.args).options(
            joinedload(Registration.user),joinedload(Registration.external_participant),joinedload(Registration.attendance_record)).order_by(Registration.id)
        for reg in query:
            roster.append([reg.participant.name if reg.participant else 'Not recorded',
                'External' if reg.is_external else 'Account', reg.status,
                attendance_label(reg), attendance_state(reg)['basis']])
    output = io.BytesIO()
    if format == 'csv':
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows([[csv_safe(v) for v in row] for row in values])
        if roster:
            writer.writerow([])
            writer.writerow(roster_headers)
            writer.writerows([[csv_safe(v) for v in row] for row in roster])
        output.write(stream.getvalue().encode('utf-8-sig'))
    elif format == 'xlsx':
        from openpyxl import Workbook
        from openpyxl.chart import BarChart, Reference
        book = Workbook()
        sheet = book.active
        sheet.title = 'Activities'
        sheet.append(headers)
        for row, item in zip(values, data['rows']):
            sheet.append([*row[:3], item['event'].date, *row[4:]])
        sheet.freeze_panes = 'A2'
        if roster:
            roster_sheet = book.create_sheet('Named attendance')
            roster_sheet.append(roster_headers)
            for row in roster:
                roster_sheet.append(row)
            roster_sheet.freeze_panes = 'A2'
        chart_sheet = book.create_sheet('Campus accomplishments')
        chart_sheet.append(['Campus', 'Conducted activities'])
        for row in campus_chart:
            chart_sheet.append([row['name'], row['count']])
        if campus_chart:
            chart = BarChart()
            chart.type = 'bar'
            chart.title = 'Conducted activities · ' + data['period_label']
            chart.add_data(Reference(chart_sheet, min_col=2, min_row=1, max_row=chart_sheet.max_row), titles_from_data=True)
            chart.set_categories(Reference(chart_sheet, min_col=1, min_row=2, max_row=chart_sheet.max_row))
            chart_sheet.add_chart(chart, 'D2')
        from openpyxl.chart import LineChart
        trend = book.create_sheet('Delivery trend'); trend.append(['Period','Conducted activities'])
        for label,count in zip(data['month_labels'],data['monthly']):
            trend.append([label,count])
        if data['monthly']:
            line=LineChart(); line.title='Activity delivery over time'
            line.add_data(Reference(trend,min_col=2,min_row=1,max_row=trend.max_row),titles_from_data=True)
            line.set_categories(Reference(trend,min_col=1,min_row=2,max_row=trend.max_row)); trend.add_chart(line,'D2')
        scope_sheet=book.create_sheet('Scope'); scope_sheet.append([data['period_label']]); scope_sheet.append([data['scope_label']]); scope_sheet.append(['Ended-activity rates include unrecorded registrations as non-attendees. Numeric target outcomes use whole-activity recorded presence.'])
        sex_sheet = book.create_sheet('Verified Attendance by Sex')
        sex_sheet.append(['Recorded Sex', 'PSU', 'External', 'Total', 'Share (%)'])
        for group in data['sex_breakdown']['groups']:
            sex_sheet.append([group['label'], group['psu'], group['external'], group['total'], group['share']])
        sex_sheet.append(['Total', sum(g['psu'] for g in data['sex_breakdown']['groups']),
                          sum(g['external'] for g in data['sex_breakdown']['groups']), data['sex_breakdown']['total']])
        sex_sheet.append([data['period_label']]); sex_sheet.append([data['scope_label']])
        sex_sheet.append(['Recorded presence at approved, conducted activities; confirmed/completed registrations only.'])
        sex_sheet.append(['Repeat attendance counts per activity. Missing sex is Not Recorded. Shares include missing sex and may round.'])
        sex_sheet.freeze_panes = 'B2'
        sex_chart = BarChart(); sex_chart.type = 'bar'; sex_chart.title = 'Sex-Disaggregated Verified Attendance'
        sex_chart.add_data(Reference(sex_sheet,min_col=4,min_row=1,max_row=5),titles_from_data=True)
        sex_chart.set_categories(Reference(sex_sheet,min_col=1,min_row=2,max_row=5))
        sex_chart.x_axis.scaling.orientation = 'maxMin'
        sex_chart.series[0].graphicalProperties.solidFill = '00408B'
        sex_chart.legend = None
        sex_sheet.add_chart(sex_chart, 'G2')
        scope_sheet.append(['Generated', generated])
        scope_sheet.append(['Matching activities', len(values)])
        scope_sheet.append(['Conducted activities', data['conducted']])
        scope_sheet.append(['Verified attendance', data['sex_breakdown']['total']])
        scope_sheet.append(['Repeat participation is counted once per attended activity.'])
        format_workbook(book, 'Activity accomplishments - ' + data['period_label'])
        book.save(output)
    else:
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, KeepTogether
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.pagesizes import A4, landscape
        from xml.sax.saxutils import escape
        from matplotlib.figure import Figure
        styles = getSampleStyleSheet()
        content = [Paragraph('PSU Volunteer Hub · Activity accomplishments', styles['Title']),
                   Paragraph(escape(data['period_label']), styles['Normal']),Paragraph(escape(data['scope_label']),styles['Normal']), Spacer(1, 12)]
        content.append(Paragraph(f"Generated {generated} · Matching activities: {len(values)} · Conducted activities: "
                                 f"{data['conducted']} · "
                                 f"Verified attendance: {data['sex_breakdown']['total']}", styles['Normal']))
        fig = Figure(figsize=(9, 3), layout='constrained')
        ax = fig.subplots()
        bars = ax.barh([r['name'] for r in campus_chart], [r['count'] for r in campus_chart], color='#00408b')
        ax.bar_label(bars, padding=3)
        ax.set_xlim(0, max(1, max((r['count'] for r in campus_chart), default=0)) * 1.2)
        ax.invert_yaxis()
        from matplotlib.ticker import MaxNLocator
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.set_xlabel('Conducted activities')
        image = io.BytesIO()
        fig.savefig(image, format='png', dpi=120)
        image.seek(0)
        content.append(Image(image, width=600, height=200))
        content.append(report_table([headers[:7], *[row[:7] for row in values]],
                                    [207, 85, 123, 99, 74, 80, 92]))
        if details:
            content.append(Paragraph('Schedule and activity details', styles['Heading2']))
            content.append(report_table([['Activity', 'End (Philippine time)', 'Location', 'Category',
                                          'SDG numbers'], *details], [210, 110, 200, 125, 115]))
        content.extend([Spacer(1,16),Paragraph('Registrations, attendance, and numeric targets',styles['Heading2']),
            Paragraph('Ended-activity rates include unrecorded registrations as non-attendees. Numeric target outcomes use whole-activity recorded presence, independently of participant filters. Original attendance evidence is preserved.',styles['Normal'])])
        content.append(report_table([['Activity', *supplemental_headers[:6], supplemental_headers[8],
                                      supplemental_headers[9]],
                                     *[[row[0], *extra[:6], *extra[8:]] for row, extra in zip(values, supplemental_values)]],
                                    [190, 87, 61, 62, 68, 76, 69, 72, 75]))
        content.append(Paragraph('Whole-activity targets', styles['Heading2']))
        content.append(report_table([['Activity', 'Whole-activity recorded present', *supplemental_headers[6:8]],
                                     *[[r['event'].title, r['participation']['whole_present'], *extra[6:8]]
                                       for r, extra in zip(data['rows'], supplemental_values)]],
                                    [315, 150, 120, 175]))
        trend_fig=Figure(figsize=(9,2.6),layout='constrained'); trend_ax=trend_fig.subplots()
        trend_ax.plot(data['month_labels'],data['monthly'],color='#00408b',marker='o'); trend_ax.set_ylabel('Conducted activities')
        trend_ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        trend_ax.set_ylim(bottom=0)
        trend_ax.tick_params(axis='x',rotation=45,labelsize=7)
        trend_image=io.BytesIO(); trend_fig.savefig(trend_image,format='png',dpi=110); trend_image.seek(0)
        content.extend([Spacer(1,12),Paragraph('Delivery trend',styles['Heading2']),Image(trend_image,width=650,height=188)])
        sex_content = [Spacer(1,16),Paragraph('Sex-Disaggregated Verified Attendance',styles['Heading2']),
            Paragraph('Recorded presence at approved, conducted activities with confirmed/completed registrations. PSU and external participants are included; repeat attendance counts per activity. Missing sex is Not Recorded. Shares use the verified total and may round.',styles['Normal'])]
        groups = data['sex_breakdown']['groups']
        sex_fig = Figure(figsize=(9, 3), layout='constrained'); sex_ax = sex_fig.subplots()
        bars = sex_ax.barh([g['label'] for g in groups], [g['total'] for g in groups], color='#00408b')
        sex_ax.invert_yaxis(); sex_ax.set_xlabel('Verified Attendance')
        sex_ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        sex_ax.bar_label(bars, padding=4); sex_ax.set_xlim(0, max(1, max(g['total'] for g in groups)) * 1.2)
        sex_image=io.BytesIO(); sex_fig.savefig(sex_image,format='png',dpi=120); sex_image.seek(0)
        sex_content.append(Image(sex_image,width=600,height=200))
        sex_table = report_table([['Recorded Sex','PSU','External','Total','Share'],
            *[[g['label'],g['psu'],g['external'],g['total'],str(g['share'])+'%' if g['share'] is not None else 'Unavailable'] for g in groups],
            ['Total',sum(g['psu'] for g in groups),sum(g['external'] for g in groups),data['sex_breakdown']['total'],'']],
            [220,90,90,90,100])
        sex_content.append(sex_table)
        content.append(KeepTogether(sex_content))
        if data['event_id'] and data['rows']:
            event = data['rows'][0]['event']
            content.extend([Spacer(1, 14), Paragraph('Activity details', styles['Heading2']),
                Paragraph(escape(event.description or 'Not recorded'), styles['Normal'])])
        if roster:
            content.extend([Spacer(1, 14), Paragraph('Named attendance', styles['Heading2'])])
            roster_table = report_table([roster_headers, *roster], [210, 115, 115, 175, 145])
            content.append(roster_table)
        build_pdf(SimpleDocTemplate(output, pagesize=landscape(A4), topMargin=32, bottomMargin=45,
                                    leftMargin=30, rightMargin=30), content)
    output.seek(0)
    suffix = f"-activity-{data['event_id']}" if data['event_id'] else ''
    return send_file(output, as_attachment=True, download_name=f'psu-report-{data["year"]}{suffix}.{format}',
        mimetype={'csv': 'text/csv', 'pdf': 'application/pdf', 'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}[format])


def export_aop(data, format):
    from app.services.report_layout import build_pdf, format_workbook, report_table
    from app.reports import csv_safe
    goals = [row for row in data['goals']['rows'] if 'AOP' in row['plan_types']]
    scope_label = 'University targets and campus obligations'
    if data['campus_id']:
        scope_label = next((campus.name for campus in data['campuses'] if campus.id == data['campus_id']),
                           'Unavailable campus')
    headers = ['Indicator', 'Unit', 'Target', 'Verified actual', 'Status', 'Responsible Office',
               'Start Date', 'End Date', 'Reporting year', 'Scope', 'Indicator code', 'Source', 'Coverage']
    rows = [[row['name'], row['unit'], float(row['target']),
             float(row['actual']) if row['verified'] else None, row['status'], row['responsible_office'], str(row.get('start_date') or ''), str(row.get('end_date') or ''),
             data['year'], scope_label, row.get('code'), row.get('source_document'), row.get('coverage_note')]
            for row in goals]
    campus_headers = ['Campus', 'Obligations achieved', 'Total obligations', 'AOP achieved / total', 'Pending evidence']
    campus_values = [[campus['campus'], campus['met'], campus['total'],
                      f"{campus['plans']['AOP']['met']} / {campus['plans']['AOP']['total']}",
                      campus['pending']]
                     for campus in data['campus_goals']]
    groups = {}
    for row in goals:
        if row['verified']:
            groups.setdefault(row['unit'], []).append(row)
    output = io.BytesIO()
    if format == 'csv':
        stream = io.StringIO()
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows([[csv_safe(value) for value in row] for row in rows])
        if campus_values:
            writer.writerow([])
            writer.writerow(campus_headers)
            writer.writerows([[csv_safe(value) for value in row] for row in campus_values])
        output.write(stream.getvalue().encode('utf-8-sig'))
    elif format == 'xlsx':
        from openpyxl import Workbook
        from openpyxl.chart import BarChart, Reference
        book = Workbook()
        sheet = book.active
        sheet.title = 'Annual Operational Plan'
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
        sheet.freeze_panes = 'A2'
        if campus_values:
            campus_sheet = book.create_sheet('Campus obligations')
            campus_sheet.append(campus_headers)
            for values in campus_values:
                campus_sheet.append(values)
        for index, (unit, group) in enumerate(groups.items()):
            chart_sheet = book.create_sheet(f'Comparison {index + 1}')
            chart_sheet.append(['Indicator', 'Target', 'Verified actual'])
            for row in group:
                chart_sheet.append([row['name'], float(row['target']), float(row['actual'])])
            chart = BarChart()
            chart.type = 'bar'
            chart.title = unit
            chart.add_data(Reference(chart_sheet, min_col=2, max_col=3, min_row=1, max_row=chart_sheet.max_row), titles_from_data=True)
            chart.set_categories(Reference(chart_sheet, min_col=1, min_row=2, max_row=chart_sheet.max_row))
            chart_sheet.add_chart(chart, 'E2')
        scope = book.create_sheet('Scope')
        scope.append([f"Annual Operational Plan - {data['year']}"])
        scope.append([scope_label])
        scope.append(['Blank actuals indicate pending evidence. Each indicator uses its stated unit.'])
        scope.append(['Approved indicators', len(goals)])
        scope.append(['With verified evidence', sum(bool(row['verified']) for row in goals)])
        format_workbook(book, f"Annual Operational Plan - {data['year']}")
        book.save(output)
    else:
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.pagesizes import A4, landscape
        from matplotlib.figure import Figure
        from xml.sax.saxutils import escape
        styles = getSampleStyleSheet()
        content = [Paragraph(f'PSU · Annual Operational Plan · {data["year"]}', styles['Title']),
            Paragraph('Annual approved targets and verified evidence. Pending evidence remains unknown.', styles['Normal']), Spacer(1, 14)]
        content.append(Paragraph(escape(scope_label), styles['Normal']))
        content.append(report_table([headers[:8], *[[value if value is not None or index != 3 else 'Evidence pending'
                                                for index, value in enumerate(row[:8])] for row in rows]],
                                    [198, 70, 65, 73, 90, 108, 78, 78]))
        if any(any(row[10:]) for row in rows):
            content.append(Paragraph('Indicator evidence', styles['Heading2']))
            content.append(report_table([['Indicator', *headers[10:]], *[[row[0], *row[10:]] for row in rows]],
                                        [225, 110, 205, 220]))
        if not rows:
            content.append(Paragraph('No approved indicators match this scope.', styles['Normal']))
        if campus_values:
            content.extend([Spacer(1,14),Paragraph('Campus obligations, separate from university targets',styles['Heading2']),
                report_table([campus_headers, *campus_values], [220, 135, 125, 140, 140])])
        for unit, group in groups.items():
            # Split long comparisons so labels remain legible on paper.
            for offset in range(0, len(group), 6):
                selected = group[offset:offset + 6]
                fig = Figure(figsize=(9, 3.5), layout='constrained')
                ax = fig.subplots()
                positions = list(range(len(selected)))
                ax.barh([p - .2 for p in positions], [float(row['target']) for row in selected], height=.35, label='Target', color='#66758a')
                ax.barh([p + .2 for p in positions], [float(row['actual']) for row in selected], height=.35, label='Verified actual', color='#00408b')
                ax.set_yticks(positions, [row['name'][:45] for row in selected])
                ax.set_xlabel(unit)
                ax.legend()
                image = io.BytesIO()
                fig.savefig(image, format='png', dpi=120)
                image.seek(0)
                content.extend([Spacer(1, 14), Image(image, width=650, height=250)])
        build_pdf(SimpleDocTemplate(output, pagesize=landscape(A4), topMargin=32, bottomMargin=45,
                                    leftMargin=30, rightMargin=30), content)
    output.seek(0)
    return send_file(output, as_attachment=True, download_name=f'psu-aop-{data["year"]}.{format}')


@workspace_bp.route('/imports')
@login_required
@roles_required('director', 'admin')
def imports():
    return render_template('workspace/imports.html')


@workspace_bp.route('/about')
def about():
    return render_template('workspace/about.html')


@workspace_bp.route('/activities/<int:event_id>/documents')
@login_required
@roles_required('coordinator','director')
def activity_documents(event_id):
    from app.models.event import Milestone,EventAnnouncement
    from app.pagination import paginate
    from app.services.activity_documents import document_url,legacy_resumes,ANNOUNCEMENT_LABELS
    event=owned_event(event_id)
    from app.ui import vite_entry
    if vite_entry('ui/activities/main.tsx'):
        return redirect(url_for('workspaces.activities', tab='all', year=event.date.year,
                                record=event.id, detail='documents', view='react'))
    read_only=current_user.role=='director'
    view='announcements' if not read_only and request.args.get('view')=='announcements' else 'documents'
    model=EventAnnouncement if view=='announcements' else Milestone
    timestamp=model.created_at if view=='announcements' else model.uploaded_at
    relation=model.author if view=='announcements' else model.uploaded_by
    pagination=paginate(model.query.filter_by(event_id=event.id).options(joinedload(relation)).order_by(timestamp.desc(),model.id.desc()))
    return render_template('workspace/documents.html',event=event,view=view,pagination=pagination,
        document_url=document_url,resumes=[] if read_only else legacy_resumes(event),
        announcement_labels=ANNOUNCEMENT_LABELS,read_only=read_only)


@workspace_bp.route('/activities/<int:event_id>/documents/upload',methods=['GET','POST'])
@workspace_bp.route('/activities/<int:event_id>/announcements/new',methods=['GET','POST'],endpoint='announcement_new')
@login_required
@role_required('coordinator')
def document_upload(event_id):
    from app.services.activity_documents import form_context
    event=owned_event(event_id)
    kind='announcement' if request.endpoint=='workspace.announcement_new' else 'upload'
    context=form_context(event,kind)
    if request.method=='POST':
        from app.routes.coordinator import upload_milestone,publish_announcement
        return publish_announcement(event_id) if kind=='announcement' else upload_milestone(event_id)
    return render_template('workspace/document_form.html',**context,errors={})


@workspace_bp.route('/activities/<int:event_id>/documents/decision', methods=['POST'])
@login_required
@role_required('coordinator')
def document_decision(event_id):
    """Save one coordinator evidence applicability decision."""
    from app.models.simple_hub import ActivityEvidenceDecision
    from app.services.hub_reports import FORM_KINDS
    event = owned_event(event_id)
    from app.services.activity_workflow import activity_ended
    if activity_ended(event):
        abort(409, description='Evidence decisions are locked after the activity ends. Upload missing evidence instead.')
    kind = request.form.get('kind', '').strip()
    status = request.form.get('status', '').strip()
    reason = request.form.get('reason', '').strip()[:2000]
    if kind not in FORM_KINDS or status != 'not_applicable' or not reason:
        abort(400, description='Choose a listed form and give a reason for marking it not applicable.')
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind=kind).first()
    if decision is None:
        decision = ActivityEvidenceDecision(activity_id=event.id, kind=kind)
        db.session.add(decision)
    from app.services.hub_reports import correction_gaps
    if correction_gaps([decision]):
        abort(409, description='Resolve the requested correction before changing applicability.')
    decision.status = status
    decision.reason = reason
    decision.document = None
    decision.decided_by_id = current_user.id
    db.session.commit()
    flash('Evidence form marked not applicable.', 'success')
    return redirect(url_for('workspaces.activities', tab='all', year=event.date.year,
                            record=event.id, detail='documents', view='react'))


def _reviewable_document(event, kind, milestone_id):
    from app.models.event import Milestone
    from app.models.simple_hub import ActivityEvidenceDecision
    from app.services.activity_workflow import can_verify_evidence
    decision = ActivityEvidenceDecision.query.filter_by(activity_id=event.id, kind=kind).populate_existing().with_for_update().first_or_404()
    document = decision.document
    if document and document.get('correction_requested_at'):
        abort(409, description='Replace the returned file before verifying it.')
    if not can_verify_evidence(event, kind, document, current_user.role):
        abort(409, description='This document is not available for verification.')
    milestone = db.session.get(Milestone, milestone_id)
    if (decision.status != 'required' or not document or not milestone
            or milestone.event_id != event.id or milestone.category != kind):
        abort(409, description='The selected document is no longer the current form upload.')
    current_id = document.get('milestone_id')
    if current_id is None:
        latest = Milestone.query.filter_by(event_id=event.id, category=kind).order_by(
            Milestone.uploaded_at.desc(), Milestone.id.desc()).first()
        current_id = latest.id if latest else None
    if current_id != milestone_id:
        abort(409, description='The selected document is no longer the current form upload.')
    if not (Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / milestone.upload_path).is_file():
        abort(409, description='The uploaded document cannot be opened for review.')
    return decision, milestone


@workspace_bp.route('/activities/<int:event_id>/documents/verify', methods=['POST'])
@login_required
@roles_required('coordinator', 'director', 'admin')
def verify_activity_document(event_id):
    """Record a review of the exact uploaded activity document."""
    from app.services import hub_reports as reports
    from app.services.hub_tracking import reserve_sqlite_writer
    reserve_sqlite_writer()
    create_draft = request.form.get('create_quarterly_draft') == '1'
    if create_draft:
        if current_user.role != 'coordinator' or not current_user.campus_id:
            abort(403)
        Campus.query.filter_by(id=current_user.campus_id).with_for_update().one()
    event = owned_event(event_id, lock=True)
    from app.services.activity_workflow import POST_ACTIVITY_FORMS
    kind = request.form.get('kind', '').strip()
    milestone_id = request.form.get('milestone_id', type=int)
    if kind not in reports.FORM_KINDS or not milestone_id or (create_draft and kind != 'terminal_report'):
        abort(400)
    additional = request.form.getlist('also_verify')
    requested = {kind: milestone_id}
    if additional:
        if current_user.role != 'coordinator':
            abort(403)
        if event.lifecycle_status != 'approved' or kind not in POST_ACTIVITY_FORMS:
            abort(409)
        for value in additional:
            other, _, raw_id = value.partition(':')
            if (other not in POST_ACTIVITY_FORMS or other in requested
                    or not raw_id.isascii() or not raw_id.isdecimal() or len(raw_id) > 18):
                abort(400)
            requested[other] = int(raw_id)
    reviews = [_reviewable_document(event, key, ident) for key, ident in requested.items()]
    if additional and any(row.document.get('verified_at') for row, _ in reviews):
        abort(409, description='A file was already verified. Refresh Documents before reviewing again.')
    decision, milestone = reviews[0]
    document = decision.document
    if create_draft:
        from app.services.hub_documents import private_file
        year, quarter = event.date.year, (event.date.month - 1) // 3 + 1
        if (document.get('verified_at') or not 2000 <= year <= 9998
                or not milestone.filename.lower().endswith(('.pdf', '.docx'))
                or not private_file(milestone.upload_path, 'milestones')):
            abort(409, description='This terminal report is no longer available for the draft shortcut.')
        if reports.active_quarterly_reports(event.campus_id, year, quarter).with_for_update().first():
            abort(409, description='A quarterly report already exists. Reopen Documents to verify the file separately.')
    verified_at = datetime.utcnow().isoformat()
    for row, upload in reviews:
        row.document = {**row.document, 'milestone_id': upload.id,
                        'verified_at': verified_at, 'verified_by_id': current_user.id}
        row.decided_by_id = current_user.id
    if create_draft:
        from app.routes.hub_reports import add_quarterly_draft, _draft_created
        events = reports.eligible_activities(event.campus_id, year, quarter)
        if not any(row.id == event.id for row in events):
            db.session.rollback()
            abort(409, description='Complete this activity and its evidence before creating the quarterly draft.')
        report = add_quarterly_draft(event.campus_id, year, quarter, events)
        report.form_statuses = {'terminal_report': {'suggested_source_id': f'milestone-{milestone.id}'}}
        db.session.commit()
        flash('Terminal report verified. Review the private quarterly draft.', 'success')
        return _draft_created(report)
    db.session.commit()
    flash('Document verification recorded.', 'success')
    return redirect(url_for('workspaces.activities', tab='all', year=event.date.year,
                            record=event.id, detail='documents', view='react'))


@workspace_bp.route('/activities/<int:event_id>/documents/request-correction', methods=['POST'])
@login_required
@roles_required('director', 'admin')
def request_activity_correction(event_id):
    """Director asks the Coordinator to correct an incomplete uploaded document."""
    from app.models.event import Milestone
    from app.models.simple_hub import ActivityEvidenceDecision
    from app.services.hub_reports import FORM_KINDS
    event = owned_event(event_id)
    from app.services.activity_workflow import activity_ended
    if activity_ended(event):
        abort(409, description='Ended activity documents are read-only. Give the campus Coordinator prescriptive advice instead.')
    kind = request.form.get('kind', '').strip()
    milestone_id = request.form.get('milestone_id', type=int)
    reason = request.form.get('reason', '').strip()[:2000]
    if kind not in FORM_KINDS or not milestone_id:
        abort(400)
    if not reason:
        abort(400, description='Give a reason when requesting a correction.')
    from app.services.hub_tracking import reserve_sqlite_writer
    reserve_sqlite_writer()
    decision = ActivityEvidenceDecision.query.filter_by(
        activity_id=event.id, kind=kind).populate_existing().with_for_update().first_or_404()
    document = decision.document
    if document and document.get('correction_requested_at'):
        abort(409, description='A correction has already been requested for this file.')
    milestone = db.session.get(Milestone, milestone_id)
    if (decision.status != 'required' or not document or not milestone
            or milestone.event_id != event.id or milestone.category != kind):
        abort(409, description='The selected document is no longer the current form upload.')
    current_id = document.get('milestone_id')
    if current_id is None:
        latest = Milestone.query.filter_by(event_id=event.id, category=kind).order_by(
            Milestone.uploaded_at.desc(), Milestone.id.desc()).first()
        current_id = latest.id if latest else None
    if current_id != milestone_id:
        abort(409, description='The selected document is no longer the current form upload.')
    if not (Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / milestone.upload_path).is_file():
        abort(409, description='The uploaded document cannot be opened for review.')
    decision.document = {**document, 'milestone_id': milestone.id,
                         'correction_requested_at': datetime.utcnow().isoformat(),
                         'correction_reason': reason,
                         'correction_requested_by_id': current_user.id,
                         'verified_at': None,
                         'verified_by_id': None}
    decision.decided_by_id = current_user.id
    from app.models.notification import notify_campus_coordinators, workflow_message
    notify_campus_coordinators(event.campus_id, 'Evidence correction requested',
        workflow_message(f'{event.title} · {milestone.filename}: {reason}', 'evidence', decision.id,
                         event.campus_id), 'workflow', event.id, commit=False)
    db.session.commit()
    flash('Correction requested for the uploaded document.', 'success')
    return redirect(url_for('workspaces.activities', tab='all', year=event.date.year,
                            record=event.id, detail='documents', view='react'))


@workspace_bp.route('/imports/<kind>', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def import_dataset(kind):
    if kind not in ('historical', 'annual'):
        abort(404)
    import secrets
    import click
    from flask import session
    from app.import_previews import staged_file, discard, save, page_rows
    errors = []
    preview = token = None
    folder = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'import-previews'
    folder.mkdir(parents=True, exist_ok=True)
    slot = 'import_preview_' + kind
    if request.method == 'POST':
        try:
            if request.form.get('action') == 'discard':
                staged_file(slot, verify_token=True)
                discard(slot)
                flash('Import preview discarded. No records were changed.', 'success')
                return redirect(url_for('workspace.import_dataset', kind=kind))
            if request.form.get('action') == 'confirm':
                staged, path = staged_file(slot, verify_token=True)
                result = run_import(kind, path, False)
                path.unlink()
                session.pop(slot, None)
                flash('Import completed. ' + result.strip(), 'success')
                return redirect(url_for('workspace.imports'))
            upload = request.files.get('dataset')
            if not upload or not upload.filename.lower().endswith('.csv'):
                raise ValueError('Choose a CSV file.')
            content = upload.read(2 * 1024 * 1024 + 1)
            if len(content) > 2 * 1024 * 1024:
                raise ValueError('Import files must be 2 MB or smaller.')
            path = folder / (secrets.token_hex(24) + '.csv')
            path.write_bytes(content)
            try:
                run_import(kind, path, True)
            finally:
                path.unlink(missing_ok=True)
            save(slot, content, '.csv')
            return redirect(url_for('workspace.import_dataset', kind=kind, stage='review'))
        except (ValueError, UnicodeError, csv.Error, click.ClickException) as exc:
            db.session.rollback()
            errors.append(str(exc))
    paging = {}
    if request.args.get('stage') == 'review' and session.get(slot):
        staged, path = staged_file(slot)
        try:
            preview = run_import(kind, path, True)
            token = staged['token']
            with path.open(encoding='utf-8-sig', newline='') as source:
                reader = csv.DictReader(source)
                allowed = (['plan_key','year','plan_type','plan_title','indicator_code','indicator_name','unit','campus_code','target_value']
                           if kind == 'annual' else ['source_key','unit_name','title','activity_type','volunteer_count','year_conducted'])
                columns = [key for key in allowed if key in (reader.fieldnames or [])]
                paging = page_rows([{key: row.get(key, '') for key in columns} for row in reader])
                paging['columns'] = columns
        except (ValueError, UnicodeError, csv.Error, click.ClickException) as exc:
            db.session.rollback()
            errors.append(str(exc))
            preview = token = None
    return render_template('workspace/import_dataset.html', kind=kind, preview=preview, token=token,
                           errors=errors, has_preview=bool(session.get(slot)), **paging)


def run_import(kind, path, dry_run):
    if kind == 'annual':
        from app.annual_import import import_file
        from app.reports import ReportError
        try:
            created, unchanged = import_file(path, dry_run=dry_run)
            action = 'to create' if dry_run else 'created'
            return f'{created} records {action}; {unchanged} unchanged targets. Approved definitions remain immutable.'
        except ReportError as exc:
            raise ValueError(str(exc)) from exc
    import click
    from app.commands import import_historical_activities
    from contextlib import redirect_stdout
    buffer = io.StringIO()
    with click.Context(import_historical_activities) as context, redirect_stdout(buffer):
        context.invoke(import_historical_activities, csv_path=path, dry_run=dry_run)
    return buffer.getvalue()


@workspace_bp.route('/registrations')
@login_required
@role_required('volunteer')
def registrations():
    query = Registration.query.filter_by(user_id=current_user.id).join(Event)
    has_records = db.session.query(query.exists()).scalar()
    query = query.options(joinedload(Registration.event).joinedload(Event.campus),
                          joinedload(Registration.attendance_record))
    view = request.args.get('view', 'all')
    now = local_now()
    upcoming = ((Event.lifecycle_status == 'approved') & (Event.date > now)
                & Registration.status.in_(('pending', 'confirmed')))
    withdrawn = (Registration.status == 'cancelled') & (Event.lifecycle_status != 'cancelled')
    if view == 'upcoming':
        query = query.filter(upcoming)
    elif view == 'past':
        query = query.filter(Event.end_date <= now, Event.lifecycle_status == 'approved',
                             Registration.status != 'cancelled')
    elif view == 'withdrawn':
        query = query.filter(withdrawn)
    elif view == 'cancelled':
        query = query.filter(Event.lifecycle_status == 'cancelled')
    else:
        view = 'all'
    search = request.args.get('q', '').strip()[:200]
    if search:
        query = query.filter(Event.title.icontains(search, autoescape=True))
    campus = request.args.get('campus',type=int)
    if campus:
        query = query.filter(Event.campus_id == campus)
    category = request.args.get('category','')
    if category:
        query = query.filter(Event.category == category)
    if request.args.get('start_date') or request.args.get('end_date'):
        from app.reports import parse_date_range, ReportError
        try:
            start,end = parse_date_range(request.args.get('start_date'),request.args.get('end_date'))
            if start:
                query = query.filter(Event.date >= start)
            if end:
                from datetime import timedelta
                query = query.filter(Event.date < end + timedelta(days=1))
        except (ReportError, OverflowError) as exc:
            abort(400,description=str(exc))
    status = request.args.get('status', '')
    if status:
        if status not in ('pending', 'confirmed', 'completed', 'cancelled'):
            abort(400)
        verified_completion = (Registration.status.in_(('confirmed', 'completed'))
            & (Event.lifecycle_status == 'approved') & Event.end_date.isnot(None)
            & (Event.end_date <= local_now())
            & Registration.attendance_record.has(Attendance.status == 'present'))
        if status == 'cancelled':
            query = query.filter(withdrawn)
        elif status == 'completed':
            query = query.filter(verified_completion)
        elif status == 'confirmed':
            query = query.filter(Registration.status.in_(('confirmed', 'completed')),
                                 ~verified_completion)
        else:
            query = query.filter(Registration.status == status)
    if view in ('all', 'upcoming'):
        query = query.order_by(case((upcoming, 0), else_=1), case((upcoming, Event.date)))
    query = query.order_by(Registration.registered_at.desc(), Registration.id.desc())
    pagination = db.paginate(query.statement, per_page=15, max_per_page=15, error_out=False)
    categories = [r[0] for r in db.session.query(Event.category).join(Registration).filter(
        Registration.user_id == current_user.id,Event.category.isnot(None)).distinct().order_by(Event.category)]
    from app.routes.events import _cancellation_state
    withdrawals = {reg.id: _cancellation_state(reg, now) for reg in pagination.items}
    return render_template('workspace/registrations.html', pagination=pagination, view=view,
                           withdrawals=withdrawals,
                           has_records=has_records, now=now,
                           categories=categories,campuses=Campus.query.order_by(Campus.name).all())


@workspace_bp.route('/registrations/<int:registration_id>')
@login_required
@role_required('volunteer')
def registration(registration_id):
    row = Registration.query.filter_by(id=registration_id, user_id=current_user.id).first_or_404()
    from app.routes.events import _cancellation_state
    state = _cancellation_state(row)
    return render_template('workspace/registration.html', registration=row, can_withdraw=state['can_request'],
                           withdrawal=state,now=local_now())


@workspace_bp.route('/management')
@login_required
@roles_required('director', 'admin')
def management():
    from app.ui import staff_vite_entry
    return render_template('workspaces/react_staff.html', staff_screen='management',
        staff_title='Management', staff_api_url=url_for('api_v1_staff.management'),
        vite_entry=staff_vite_entry('ui/staff/main.tsx'))


@workspace_bp.route('/categories')
@login_required
@roles_required('director', 'admin')
def categories():
    return redirect(url_for('catalogue.index',tab='categories',q=request.args.get('q',''),page=request.args.get('page',1,type=int)))


@workspace_bp.route('/volunteers')
@login_required
@roles_required('coordinator', 'director', 'admin')
def volunteers():
    query = User.query.filter_by(role='volunteer')
    campus_id = current_user.campus_id if current_user.role == 'coordinator' else request.args.get('campus_id', type=int)
    if current_user.role == 'coordinator' and not campus_id:
        abort(403)
    if campus_id:
        query = query.filter_by(campus_id=campus_id)
    search = request.args.get('q', '').strip()[:200]
    if search:
        query = query.filter(or_(User.name.icontains(search, autoescape=True), User.email.icontains(search, autoescape=True)))
    pagination = db.paginate(query.order_by(User.name, User.id).statement, per_page=25, max_per_page=25, error_out=False)
    return render_template('workspace/volunteers.html', pagination=pagination)


@workspace_bp.route('/reports/historical')
@login_required
@roles_required('coordinator', 'director', 'admin')
def historical():
    from app.services.historical_reports import historical_scope
    query, chart, types = historical_scope(request.args,current_user)
    pagination = db.paginate(query.statement,per_page=25,max_per_page=25,error_out=False)
    return render_template('workspace/historical.html',pagination=pagination,historical_chart=chart,
                           activity_types=types,campuses=Campus.query.order_by(Campus.name).all())


@workspace_bp.route('/reports/historical/export/<format>')
@login_required
@roles_required('coordinator','director','admin')
def historical_export(format):
    from app.services.historical_reports import export_historical
    return export_historical(format,request.args,current_user)


@workspace_bp.route('/activities/<int:event_id>/registrations')
@login_required
@roles_required('coordinator', 'director', 'admin')
def activity_registrations(event_id):
    event = owned_event(event_id)
    from app.ui import vite_entry, roster_workspace_url
    if vite_entry('ui/activities/main.tsx'):
        return redirect(roster_workspace_url(event, 'participants'))
    query = Registration.query.filter_by(event_id=event.id)
    search = request.args.get('q', '').strip()[:200]
    if search:
        query = query.filter(or_(Registration.user.has(or_(User.name.icontains(search, autoescape=True),
            User.email.icontains(search, autoescape=True))), Registration.external_participant.has(
            or_(ExternalParticipant.name.icontains(search, autoescape=True), ExternalParticipant.email.icontains(search, autoescape=True)))))
    status = request.args.get('status', '')
    if status in ('pending', 'confirmed', 'completed', 'cancelled'):
        query = query.filter(Registration.status == status)
    elif status:
        abort(400)
    query = query.order_by(Registration.registered_at.desc(), Registration.id)
    pagination = db.paginate(query.statement, per_page=25, max_per_page=25, error_out=False)
    invited = User.query.filter(User.id.in_((event.audience or {}).get('volunteer_ids', []))).order_by(User.name).all()
    return render_template('workspace/activity_registrations.html', event=event, pagination=pagination, invited=invited)
