"""
Admin Routes for PSU Volunteer Hub
====================================
Manages user administration and system management.
"""
import csv
import io
import json
import os
import zipfile
from datetime import date, datetime, timedelta

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, Response, current_app, session)
from flask_login import login_required, current_user, logout_user
from sqlalchemy.orm import joinedload
from sqlalchemy.exc import IntegrityError
from app.models import db
from app.models.user import User, SystemSetting, VolunteerProfile, PasswordResetToken
from app.models.event import ActivityCategory, Campus, Event
from app.campuses import campus_query
from app.models.notification import Notification, notify_campus_coordinators
from app.utils.decorators import roles_required, role_required
from app.models.audit import AuditLog
from app.models.policy import TermsRevision, PrivacyRevision, ParticipationAgreementRevision
from app.utils.audit import log_activity
from app.security import password_error

admin_bp = Blueprint('admin', __name__, url_prefix='')


def _setting_int(key, default, minimum=1):
    setting = SystemSetting.query.filter_by(key=key).first()
    try:
        return max(minimum, int(setting.value)) if setting else default
    except (TypeError, ValueError):
        return default


def _college_affiliations():
    setting = SystemSetting.query.filter_by(key='college_affiliations').first()
    try:
        values = json.loads(setting.value) if setting and setting.value else []
    except (TypeError, ValueError):
        values = []
    return sorted({str(value).strip() for value in values if str(value).strip()}, key=str.casefold)


def _save_college_affiliations(values):
    setting = SystemSetting.query.filter_by(key='college_affiliations').first()
    value = json.dumps(sorted(set(values), key=str.casefold))
    if setting:
        setting.value = value
    else:
        db.session.add(SystemSetting(key='college_affiliations', value=value))


def _active_admin_count():
    return User.query.filter(User.role.in_(('director', 'admin')), User._is_active.is_(True)).count()


def _sync_volunteer_profile(user, old_role=None):
    if user.role == 'volunteer' and user.profile is None:
        db.session.add(VolunteerProfile(user_id=user.id))
    elif old_role == 'volunteer' and user.role != 'volunteer' and user.profile:
        db.session.delete(user.profile)


def _admin_redirect(tab='users'):
    from app.ui import back_url
    if request.args.get('return_to'):
        return redirect(back_url('admin.admin_dash', tab=tab))
    return redirect(url_for('admin.admin_dash', tab=tab))


def _reactivate(user):
    user.is_active = True
    user.deactivated_at = None
    user.reactivation_requested_at = None


@admin_bp.route('/admin_dash')
@login_required
@roles_required('director', 'admin')
def admin_dash():
    active_tab = request.args.get('tab', 'users')
    if active_tab not in ('users', 'deactivated', 'audit'):
        active_tab = 'users'
    from app.ui import staff_vite_entry
    entry = staff_vite_entry('ui/staff/main.tsx')
    if entry:
        return render_template('workspaces/react_staff.html',
                               ui_page_title='Director administration', staff_title='Director administration',
                               staff_screen='admin',
                               staff_api_url=url_for('api_v1_admin.workspace'),
                               vite_entry=entry)
    campus_id = request.args.get('campus_id', type=int)
    search = request.args.get('search', '').strip()[:200]
    role = request.args.get('role', '').strip()
    affiliation = request.args.get('college_affiliation', '').strip()
    query = User.query.options(joinedload(User.campus))
    if campus_id:
        query = query.filter(User.campus_id == campus_id)
    if search:
        query = query.filter(db.or_(User.name.icontains(search, autoescape=True), User.email.icontains(search, autoescape=True)))
    if role in {'volunteer', 'coordinator', 'director'}:
        query = query.filter(User.role == role)
    if affiliation:
        query = query.filter(User.college_affiliation == affiliation)
    page = max(request.args.get('page', 1, type=int) or 1, 1)
    users, deactivated_users, audit_logs = [], [], []
    deactivated_total = User.query.filter(User._is_active.is_(False)).count()
    if active_tab == 'users':
        page_query = query.filter(User._is_active.is_(True)).order_by(User.name, User.id)
    elif active_tab == 'deactivated':
        page_query = query.filter(User._is_active.is_(False)).order_by(User.name, User.id)
    else:
        page_query = AuditLog.query.options(joinedload(AuditLog.actor)).order_by(
            AuditLog.created_at.desc(), AuditLog.id.desc())
    pagination = page_query.paginate(page=page, per_page=10, error_out=False)
    if page > max(pagination.pages, 1):
        return redirect(url_for('admin.admin_dash', tab=active_tab, campus_id=campus_id,
                                search=search, role=role, college_affiliation=affiliation,
                                page=max(pagination.pages, 1)))
    if active_tab == 'users':
        users = pagination.items
    elif active_tab == 'deactivated':
        deactivated_users = pagination.items
    else:
        audit_logs = pagination.items
    now = datetime.utcnow()
    for user in deactivated_users:
        deactivated_at = user.deactivated_at or user.created_at
        user.deletion_days_left = max(0, 30 - (now - deactivated_at).days)
        user.deletion_expired = now >= deactivated_at + timedelta(days=30)
    active_users = User.query.filter_by(_is_active=True).count()
    pending_approvals = User.query.filter_by(
        role='volunteer', _is_active=True).count()
    try:
        db.session.execute(db.text('SELECT 1'))
        database_status = 'Connected'
    except Exception:
        database_status = 'Unavailable'
    server_status = {'database': database_status}
    campuses = campus_query().order_by(Campus.name).all()
    category_page = max(request.args.get('category_page', 1, type=int) or 1, 1)
    categories_pagination = ActivityCategory.query.order_by(ActivityCategory.name, ActivityCategory.id).paginate(
        page=category_page, per_page=25, error_out=False)
    if category_page > max(categories_pagination.pages, 1):
        return redirect(url_for('admin.admin_dash', tab=active_tab, campus_id=campus_id,
                                search=search, role=role, college_affiliation=affiliation,
                                page=page, category_page=max(categories_pagination.pages, 1)))
    return render_template('admin/Admin_mngmt_dash.html',
                           users=users,
                           server_status=server_status,
                           active_users=active_users,
                           pending_approvals=pending_approvals,
                           audit_logs=audit_logs,
                           selected_campus=campus_id,
                           campuses=campuses,
                           categories=categories_pagination.items,
                           categories_pagination=categories_pagination,
                           college_affiliations=_college_affiliations(),
                           search=search,
                           selected_role=role,
                           selected_affiliation=affiliation,
                           deactivated_users=deactivated_users,
                           deactivated_total=deactivated_total,
                           pagination=pagination,
                           active_tab=active_tab)


@admin_bp.route('/admin/users/deactivate/<int:user_id>', methods=['POST'])
@login_required
@roles_required('director', 'admin')
def deactivate_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if (user.role in ('director', 'admin') and user.is_active
            and _active_admin_count() <= 1):
        flash('The final active Director cannot be deactivated.', 'error')
        return _admin_redirect()
    if user.id == current_user.id:
        flash('You cannot deactivate your own account.', 'error')
        return _admin_redirect()
    if not user.is_active:
        flash('This account is already deactivated.', 'warning')
        return _admin_redirect('deactivated')
    user.is_active = False
    user.deactivated_at = datetime.utcnow()
    user.reactivation_requested_at = None
    user.auth_version += 1
    PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update(
        {'used_at': datetime.utcnow()})
    log_activity('user_deactivated', user, {'name': user.name})
    db.session.commit()
    flash(f'User {user.name} has been deactivated.', 'success')
    return _admin_redirect()


@admin_bp.route('/admin/users/<int:user_id>/reactivate', methods=['POST'])
@login_required
@roles_required('director', 'admin')
def reactivate_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    _reactivate(user)
    log_activity('user_reactivated', user, {'name': user.name})
    db.session.commit()
    flash(f'User {user.name} has been reactivated.', 'success')
    return _admin_redirect('deactivated')


@admin_bp.route('/admin/users/<int:user_id>/delete', methods=['POST'])
@login_required
@roles_required('director', 'admin')
def delete_expired_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id == current_user.id:
        flash('You cannot delete your own account.', 'error')
        return _admin_redirect('deactivated')
    deadline = (user.deactivated_at or user.created_at) + timedelta(days=30)
    if user.is_active or datetime.utcnow() < deadline:
        abort(403)
    profile_image = user.profile_image_path
    log_activity('user_deleted', user, {'name': user.name})
    for token in user.password_reset_tokens:
        db.session.delete(token)
    db.session.delete(user)
    db.session.commit()
    if profile_image:
        image_path = os.path.join(current_app.static_folder, profile_image)
        if os.path.isfile(image_path):
            os.remove(image_path)
    flash(f'User {user.name} was permanently deleted.', 'success')
    return _admin_redirect('deactivated')


@admin_bp.route('/admin/categories/create', methods=['POST'])
@login_required
@roles_required('director', 'admin')
def create_category():
    from app.routes.catalogue import category_create
    return category_create()


@admin_bp.route('/admin/categories/<int:category_id>/delete', methods=['POST'])
@login_required
@roles_required('director', 'admin')
def delete_category(category_id):
    from app.routes.catalogue import change_state
    return change_state('categories', category_id, 'archive')


@admin_bp.route('/admin/users/role/<int:user_id>', methods=['POST'])
@login_required
@roles_required('director', 'admin')
def change_role(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    new_role = request.form.get('role', '').strip()
    valid_roles = ['volunteer', 'coordinator', 'director']
    if new_role not in valid_roles:
        flash('Invalid role specified.', 'error')
        return redirect(url_for('admin.admin_dash'))
    if new_role == 'coordinator' and (not user.campus_id
                                    or not db.session.get(Campus, user.campus_id)):
        abort(400)
    if (user.role in ('director', 'admin') and new_role not in ('director', 'admin')
            and user.is_active and _active_admin_count() <= 1):
        flash('The final active Director cannot be demoted.', 'error')
        return redirect(url_for('admin.admin_dash'))
    old_role = user.role
    user.role = new_role
    _sync_volunteer_profile(user, old_role)
    log_activity('user_role_changed', user,
                 {'from': old_role, 'to': new_role})
    db.session.commit()
    flash(f'User {user.name} role changed to {new_role}.', 'success')
    return redirect(url_for('admin.admin_dash'))


@admin_bp.route('/admin/users/create', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def create_user():
    campuses = campus_query().order_by(Campus.name).all()
    affiliations = _college_affiliations()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        role = request.form.get('role', 'volunteer')
        if role not in ('volunteer', 'coordinator', 'director'):
            abort(400)
        campus_id = request.form.get('campus_id', type=int)
        id_number = request.form.get('id_number', '').strip() or None
        volunteer_type = request.form.get('volunteer_type', '').strip() or None
        college_affiliation = request.form.get(
            'college_affiliation', '').strip() or None
        errors = {}
        if role == 'coordinator' and (not campus_id or not db.session.get(Campus, campus_id)):
            errors['campus_id'] = 'A coordinator must have a valid campus.'
        if not name:
            errors['name'] = 'Name is required.'
        if not email:
            errors['email'] = 'Email is required.'
        password_min = _setting_int('default_password_length', 8, 8)
        password_message = password_error(password, password_min)
        if password_message:
            errors['password'] = password_message
        if User.query.filter_by(email=email).first():
            errors['email'] = 'Email already exists.'
        if id_number and User.query.filter_by(id_number=id_number).first():
            errors['id_number'] = 'PSU ID already exists.'
        if errors:
            return render_template('admin/admin_user_form.html', user=None,
                                   campuses=campuses,
                                   college_affiliations=affiliations,
                                   password_min=password_min, errors=errors)
        user = User(name=name, email=email, role=role, campus_id=campus_id,
                    id_number=id_number, volunteer_type=volunteer_type,
                    college_affiliation=college_affiliation)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        if role == 'volunteer':
            from app.models.user import VolunteerProfile
            db.session.add(VolunteerProfile(user_id=user.id))

        log_activity('user_created', user, {'role': role})
        db.session.commit()
        flash(f'User {name} created successfully.', 'success')
        from app.ui import linked_url
        return redirect(linked_url('admin.user_detail', user_id=user.id))
    return render_template('admin/admin_user_form.html', user=None,
                           campuses=campuses,
                           college_affiliations=affiliations,
                           password_min=_setting_int(
                               'default_password_length', 8, 8))


@admin_bp.route('/admin/users/<int:user_id>')
@login_required
@roles_required('director', 'admin')
def user_detail(user_id):
    user = db.get_or_404(User, user_id)
    eligible_at = (user.deactivated_at or user.created_at) + timedelta(days=30)
    return render_template('admin/user_detail.html', user=user,
                           eligible_at=eligible_at,
                           deletion_eligible=not user.is_active and eligible_at <= datetime.utcnow(),
                           protected=user.id == current_user.id or (
                               user.is_active and user.role in ('director', 'admin')
                               and _active_admin_count() <= 1))


@admin_bp.route('/admin/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def edit_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    campuses = campus_query().order_by(Campus.name).all()
    affiliations = _college_affiliations()
    if request.method == 'POST':
        name = request.form.get('name', user.name).strip()
        email = request.form.get('email', user.email).strip()
        submitted_id = request.form.get('id_number', '').strip() or None
        duplicate_id = User.query.filter(
            User.id_number == submitted_id, User.id != user.id).first()
        errors = {}
        if not name:
            errors['name'] = 'Name is required.'
        if not email:
            errors['email'] = 'Email is required.'
        elif User.query.filter(User.email == email, User.id != user.id).first():
            errors['email'] = 'Email already exists.'
        if submitted_id and duplicate_id:
            errors['id_number'] = 'PSU ID already exists.'
        new_role = request.form.get('role', user.role)
        if new_role not in ('volunteer', 'coordinator', 'director'):
            abort(400)
        campus_id = request.form.get('campus_id', type=int) if 'campus_id' in request.form else user.campus_id
        if new_role == 'coordinator' and (not campus_id or not db.session.get(Campus, campus_id)):
            errors['campus_id'] = 'A coordinator must have a valid campus.'
        if (user.role in ('director', 'admin') and new_role not in ('director', 'admin')
                and user.is_active and _active_admin_count() <= 1):
            errors['role'] = 'The final active Director cannot be demoted.'
        if errors:
            return render_template('admin/admin_user_form.html', user=user,
                                   campuses=campuses, college_affiliations=affiliations,
                                   errors=errors, password_min=_setting_int('default_password_length', 8, 8))
        user.name, user.email, user.id_number = name, email, submitted_id
        user.volunteer_type = request.form.get('volunteer_type', '').strip() or None
        user.college_affiliation = request.form.get('college_affiliation', '').strip() or None
        old_role = user.role
        user.role = new_role
        user.campus_id = campus_id
        _sync_volunteer_profile(user, old_role)
        log_activity('user_updated', user,
                     {'role_from': old_role, 'role_to': new_role})
        db.session.commit()
        flash(f'User {user.name} updated.', 'success')
        if user.id == current_user.id and old_role != new_role:
            return redirect(url_for('dashboard'))
        from app.ui import back_url
        return redirect(back_url('admin.user_detail', user_id=user.id))
    return render_template('admin/admin_user_form.html', user=user,
                           campuses=campuses,
                           college_affiliations=affiliations,
                           password_min=_setting_int(
                               'default_password_length', 8, 8))


@admin_bp.route('/admin/users/<int:user_id>/reset-password', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def reset_password(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    password_min = _setting_int('default_password_length', 8, 8)
    if request.method == 'GET':
        return render_template('admin/reset_password.html', user=user, password_min=password_min)
    new_password = request.form.get('new_password', '')
    confirm_password = request.form.get('confirm_password')
    password_min = _setting_int('default_password_length', 8, 8)
    password_message = password_error(new_password, password_min)
    if password_message:
        return render_template('admin/reset_password.html', user=user, password_min=password_min, error=password_message)
    if confirm_password is not None and new_password != confirm_password:
        return render_template('admin/reset_password.html', user=user, password_min=password_min, error='The password confirmation does not match.')
    user.set_password(new_password)
    user.auth_version += 1
    PasswordResetToken.query.filter_by(user_id=user.id, used_at=None).update(
        {'used_at': datetime.utcnow()})
    log_activity('user_password_reset', user)
    db.session.commit()
    if user.id == current_user.id:
        session.clear()
        logout_user()
        flash('Your password was reset. Sign in again with your new password.', 'success')
        return redirect(url_for('auth.login'))
    flash(f'Password reset for {user.name}.', 'success')
    from app.ui import back_url
    return redirect(back_url('admin.user_detail', user_id=user.id))


@admin_bp.route('/settings', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def settings():
    if request.method == 'POST':
        affiliations = _college_affiliations()
        affiliation_add = ' '.join(request.form.get('college_affiliation_add', '').split())
        affiliation_remove = request.form.get('college_affiliation_remove', '').strip()
        if affiliation_add:
            if any(item.casefold() == affiliation_add.casefold() for item in affiliations):
                flash('That College Affiliation already exists.', 'error')
            else:
                affiliations.append(affiliation_add)
                _save_college_affiliations(affiliations)
                flash('College Affiliation added.', 'success')
        elif affiliation_remove:
            _save_college_affiliations([item for item in affiliations if item != affiliation_remove])
            flash('College Affiliation removed.', 'success')
        allowed = {
            'max_slots_per_event': (1, 10000),
            'default_password_length': (8, 128),
        }
        values = {}
        for key, (minimum, maximum) in allowed.items():
            raw = request.form.get(key)
            if raw is None:
                continue
            raw = raw.strip()
            try:
                value = int(raw)
            except ValueError:
                flash(f'{key.replace("_", " ").title()} must be a number.', 'error')
                return redirect(url_for('admin.settings'))
            if not minimum <= value <= maximum:
                flash(f'{key.replace("_", " ").title()} must be between {minimum} and {maximum}.', 'error')
                return redirect(url_for('admin.settings'))
            values[key] = str(value)
        for key, value in values.items():
            setting = SystemSetting.query.filter_by(key=key).first()
            if setting:
                setting.value = value
            else:
                setting = SystemSetting(key=key, value=value)
                db.session.add(setting)
        if values:
            log_activity('settings_updated', SystemSetting(),
                         {'keys': sorted(values)})
        db.session.commit()
        flash('Settings saved.', 'success')
    settings = {s.key: s.value for s in SystemSetting.query.all()}
    return render_template('admin/settings.html', settings=settings,
                           college_affiliations=_college_affiliations())


@admin_bp.route('/admin/campuses/create', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def create_campus():
    abort(410, description='PSU uses a fixed catalogue of nine campuses. Campus creation is unavailable.')


def _backup_value(value):
    if value is None:
        return ''
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return value


USER_IMPORT_COLUMNS = (
    'name', 'email', 'password', 'role', 'campus_code', 'id_number',
    'volunteer_type', 'college_affiliation',
)


def _clean_import_row(row):
    return {key: ' '.join((row.get(key) or '').split())
            for key in USER_IMPORT_COLUMNS}


@admin_bp.route('/admin/users/import-template.csv')
@login_required
@roles_required('director', 'admin')
def user_import_template():
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=USER_IMPORT_COLUMNS)
    writer.writeheader()
    writer.writerow({
        'name': 'Example Volunteer',
        'email': 'volunteer@example.edu',
        'password': 'ChangeMe123',
        'role': 'volunteer',
        'campus_code': 'LINGAYEN',
        'id_number': '',
        'volunteer_type': 'Student',
        'college_affiliation': '',
    })
    return Response(output.getvalue(), mimetype='text/csv', headers={
        'Content-Disposition': 'attachment;filename=psu_user_import_template.csv'})


@admin_bp.route('/admin/users/export.csv')
@login_required
@roles_required('director', 'admin')
def export_users_csv():
    from app.reports import csv_safe
    output = io.StringIO(newline='')
    fields = ('name', 'email', 'role', 'campus_code', 'id_number',
              'volunteer_type', 'college_affiliation', 'is_active', 'created_at')
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for user in User.query.options(joinedload(User.campus)).order_by(User.name, User.id).yield_per(1000):
        writer.writerow({key: csv_safe(value) for key, value in {
            'name': user.name,
            'email': user.email,
            'role': user.role,
            'campus_code': user.campus.code if user.campus else '',
            'id_number': user.id_number or '',
            'volunteer_type': user.volunteer_type or '',
            'college_affiliation': user.college_affiliation or '',
            'is_active': 'yes' if user.is_active else 'no',
            'created_at': user.created_at.isoformat() if user.created_at else '',
        }.items()})
    return Response(output.getvalue(), mimetype='text/csv', headers={
        'Content-Disposition': 'attachment;filename=psu_users.csv'})


@admin_bp.route('/admin/terms', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def manage_terms():
    if request.method == 'POST':
        title = ' '.join(request.form.get('title', '').split())
        version = request.form.get('version', '').strip()
        body = request.form.get('body', '').strip()
        if not title or not version or not body:
            flash('Title, version, and Terms of Use text are required.', 'error')
        elif TermsRevision.query.filter_by(version=version).first():
            flash('That terms version already exists.', 'error')
        else:
            TermsRevision.query.update({TermsRevision.is_active: False})
            revision = TermsRevision(
                title=title, body=body, version=version,
                published_by_id=current_user.id, is_active=True)
            db.session.add(revision)
            db.session.flush()
            log_activity('terms_published', revision, {'version': version})
            db.session.commit()
            flash(f'Terms version {version} is now active.', 'success')
            return redirect(url_for('admin.manage_terms'))
    revisions = TermsRevision.query.order_by(
        TermsRevision.published_at.desc()).all()
    return render_template('admin/terms_management.html', revisions=revisions)


@admin_bp.route('/admin/policies/<document>', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def manage_policy(document):
    documents = {
        'privacy': (PrivacyRevision, 'Privacy Notice'),
        'participation-agreement': (ParticipationAgreementRevision, 'Default Participation Agreement'),
    }
    if document not in documents:
        abort(404)
    model, label = documents[document]
    if request.method == 'POST':
        title, version, body = (' '.join(request.form.get('title', '').split()),
                                request.form.get('version', '').strip(),
                                request.form.get('body', '').strip())
        if not title or not version or not body:
            flash('Title, version, and document text are required.', 'error')
        elif model.query.filter_by(version=version).first():
            flash('That version already exists.', 'error')
        else:
            model.query.update({model.is_active: False})
            revision = model(title=title, version=version, body=body,
                             is_active=True, published_by_id=current_user.id)
            db.session.add(revision)
            db.session.flush()
            log_activity(f'{document}_published', revision, {'version': version})
            db.session.commit()
            flash(f'{label} version {version} is now active.', 'success')
            return redirect(url_for('admin.manage_policy', document=document))
    return render_template('admin/policy_management.html', label=label,
                           revisions=model.query.order_by(model.published_at.desc()).all())


@admin_bp.route('/admin/users/import', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'admin')
def import_users_csv():
    from app.import_previews import staged_file, discard, save, page_rows
    slot = 'user_import_preview'
    password_min = _setting_int('default_password_length', 8, 8)
    if request.method == 'POST' and request.form.get('action') == 'discard':
        staged_file(slot, verify_token=True)
        discard(slot)
        flash('Import preview discarded. No accounts were created.', 'success')
        return redirect(url_for('admin.import_users_csv'))
    if request.method == 'POST' and request.form.get('action') == 'confirm':
        staged, path = staged_file(slot, verify_token=True)
        rows = json.loads(path.read_text(encoding='utf-8'))
        if staged.get('password_min', password_min) != password_min:
            flash('The password policy changed after preview. Upload and validate the file again.', 'error')
            return redirect(url_for('admin.import_users_csv'))
        if any(User.query.filter(db.func.lower(User.email) == row['email'].lower()).first() or
               (row['id_number'] and User.query.filter_by(id_number=row['id_number']).first()) for row in rows):
            flash('Accounts changed after preview. Upload and validate the file again.', 'error')
            return redirect(url_for('admin.import_users_csv'))
        if any(row['role'] not in ('volunteer', 'coordinator', 'director') or
               (row['campus_id'] and not db.session.get(Campus, row['campus_id'])) or
               (row['role'] == 'coordinator' and not row['campus_id']) for row in rows):
            abort(400)
        try:
            for row in rows:
                user = User(name=row['name'], email=row['email'], role=row['role'], campus_id=row['campus_id'],
                            id_number=row['id_number'] or None, volunteer_type=row['volunteer_type'] or None,
                            college_affiliation=row['college_affiliation'] or None, password_hash=row['password_hash'])
                db.session.add(user)
                db.session.flush()
                if user.role == 'volunteer':
                    db.session.add(VolunteerProfile(user_id=user.id))
                log_activity('user_imported', user, {'role': user.role})
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('Accounts changed during confirmation. No accounts were imported. Upload and validate the file again.', 'error')
            return redirect(url_for('admin.import_users_csv'))
        path.unlink()
        session.pop('user_import_preview', None)
        flash(f'{len(rows)} user account(s) imported.', 'success')
        return redirect(url_for('admin.admin_dash'))
    if request.method == 'GET':
        if request.args.get('stage') == 'review':
            staged, path = staged_file(slot)
            rows = json.loads(path.read_text(encoding='utf-8'))
            return render_template('workspace/user_import_preview.html', token=staged['token'], **page_rows(rows))
        return render_template('admin/user_import.html', password_min=password_min, has_preview=bool(session.get(slot)))

    upload = request.files.get('file')
    if not upload or not upload.filename:
        flash('Choose a CSV file to import.', 'error')
        return redirect(url_for('admin.import_users_csv'))
    if not upload.filename.lower().endswith('.csv'):
        flash('The import file must be a CSV.', 'error')
        return redirect(url_for('admin.import_users_csv'))
    try:
        stream = io.StringIO(upload.stream.read().decode('utf-8-sig'))
        reader = csv.DictReader(stream)
    except UnicodeDecodeError:
        flash('The CSV must use UTF-8 text encoding.', 'error')
        return redirect(url_for('admin.import_users_csv'))
    if set(USER_IMPORT_COLUMNS) - set(reader.fieldnames or []):
        flash('The CSV does not match the downloadable import template.', 'error')
        return redirect(url_for('admin.import_users_csv'))

    campuses = {campus.code.upper(): campus for campus in campus_query().all()}
    existing_emails = {email.casefold() for email, in db.session.query(User.email)}
    existing_ids = {number for number, in db.session.query(User.id_number)
                    if number}
    seen_emails, seen_ids, rows, errors = set(), set(), [], []
    for line_number, raw_row in enumerate(reader, start=2):
        row = _clean_import_row(raw_row)
        email = row['email'].casefold()
        role = row['role'].lower()
        campus = campuses.get(row['campus_code'].upper()) if row['campus_code'] else None
        if not row['name'] or not email or not row['password']:
            errors.append(f'Row {line_number}: name, email, and password are required.')
        elif password_error(row['password'], password_min):
            errors.append(f"Row {line_number}: {password_error(row['password'], password_min)}")
        elif role not in ('volunteer', 'coordinator', 'director'):
            errors.append(f'Row {line_number}: role is invalid.')
        elif row['campus_code'] and campus is None:
            errors.append(f'Row {line_number}: campus code is invalid.')
        elif role == 'coordinator' and campus is None:
            errors.append(f'Row {line_number}: a coordinator must have a campus.')
        elif email in existing_emails or email in seen_emails:
            errors.append(f'Row {line_number}: email already exists.')
        elif row['id_number'] and (row['id_number'] in existing_ids or row['id_number'] in seen_ids):
            errors.append(f'Row {line_number}: PSU ID already exists.')
        else:
            row['email'] = email
            row['role'] = role
            row['campus_id'] = campus.id if campus else None
            rows.append(row)
            seen_emails.add(email)
            if row['id_number']:
                seen_ids.add(row['id_number'])
    if errors:
        for error in errors[:10]:
            flash(error, 'error')
        if len(errors) > 10:
            flash(f'{len(errors) - 10} additional rows have errors.', 'error')
        return redirect(url_for('admin.import_users_csv'))
    if not rows:
        flash('The CSV contains no user rows.', 'warning')
        return redirect(url_for('admin.import_users_csv'))

    from werkzeug.security import generate_password_hash
    for row in rows:
        row['password_hash'] = generate_password_hash(row.pop('password'))
    staged = save(slot, json.dumps(rows).encode('utf-8'), '.json')
    session[slot] = dict(staged, password_min=password_min)
    return redirect(url_for('admin.import_users_csv', stage='review'))


@admin_bp.route('/admin/backup')
@login_required
@roles_required('director', 'admin')
def backup():
    """Download a portable, credential-free application data archive."""
    archive_buffer = io.BytesIO()
    manifest = {
        'created_at': datetime.utcnow().isoformat() + 'Z',
        'database_dialect': db.engine.dialect.name,
        'tables': [],
    }
    with zipfile.ZipFile(archive_buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for table in db.metadata.sorted_tables:
            columns = [column for column in table.columns
                       if column.name != 'password_hash']
            rows = db.session.execute(
                db.select(*columns).select_from(table)).all()
            text_buffer = io.StringIO(newline='')
            writer = csv.writer(text_buffer)
            writer.writerow([column.name for column in columns])
            for row in rows:
                writer.writerow([_backup_value(value) for value in row])
            archive.writestr(f'tables/{table.name}.csv',
                             text_buffer.getvalue().encode('utf-8-sig'))
            manifest['tables'].append({
                'name': table.name,
                'columns': [column.name for column in columns],
                'row_count': len(rows),
            })
        archive.writestr('manifest.json', json.dumps(
            manifest, ensure_ascii=False, indent=2).encode('utf-8'))
    archive_buffer.seek(0)
    filename = f'psu-volunteer-hub-backup-{datetime.now():%Y%m%d-%H%M%S}.zip'
    return Response(archive_buffer.getvalue(), mimetype='application/zip',
                    headers={'Content-Disposition':
                             f'attachment; filename={filename}'})
