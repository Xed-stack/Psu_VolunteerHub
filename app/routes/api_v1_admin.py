"""Read model for the compact Administrator workspace."""
from datetime import datetime

from flask import Blueprint, jsonify, request, url_for
from flask_login import current_user
from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app.models import db
from app.models.user import User, SystemSetting, Skill, user_skills
from app.models.event import ActivityCategory, Campus, Event, event_skills
from app.models.audit import AuditLog
from app.utils.decorators import roles_required

api_v1_admin_bp = Blueprint('api_v1_admin', __name__, url_prefix='/api/v1')


def _error(message, status):
    response = jsonify(error=message,
        sign_in_url=url_for('auth.login') if status == 401 else None)
    response.status_code = status
    return response


@api_v1_admin_bp.get('/admin')
@roles_required('director', 'admin')
def workspace():
    now = datetime.utcnow()
    active_admin_count = User.query.filter(
        User.role.in_(('director', 'admin')), User._is_active.is_(True)).count()

    def user_row(row, active):
        campus = row.campus.name if row.campus else 'University-wide'
        is_self = row.id == current_user.id
        final_admin = (active and row.role in ('director', 'admin')
                       and active_admin_count <= 1)
        values = dict(id=row.id, name=row.name, email=row.email,
            role=row.role.replace('_', ' ').title(), campus=campus,
            affiliation=row.college_affiliation or 'Not recorded',
            status='Active' if active else 'Deactivated',
            url=url_for('admin.user_detail', user_id=row.id),
            edit_url=url_for('admin.edit_user', user_id=row.id),
            reset_url=url_for('admin.reset_password', user_id=row.id),
            protected=is_self or final_admin, is_self=is_self, final_admin=final_admin)
        if not active:
            stamp = row.deactivated_at or row.created_at
            values['days_deactivated'] = max(0, (now - stamp).days)
            values['reactivation_requested'] = bool(row.reactivation_requested_at)
            values['delete_eligible'] = values['days_deactivated'] >= 30 and not is_self
            values['delete_url'] = (url_for('admin.delete_expired_user', user_id=row.id)
                                    if values['delete_eligible'] else None)
            values['reactivate_url'] = url_for('admin.reactivate_user', user_id=row.id)
        else:
            values['deactivate_url'] = (url_for('admin.deactivate_user', user_id=row.id)
                                        if not values['protected'] else None)
        return values

    active = [user_row(row, True) for row in User.query.filter_by(_is_active=True)
              .options(selectinload(User.campus)).order_by(func.lower(User.name), User.id).limit(250).all()]
    deactivated = [user_row(row, False) for row in User.query.filter_by(_is_active=False)
                   .options(selectinload(User.campus)).order_by(func.lower(User.name), User.id).limit(250).all()]

    audit = []
    for row in AuditLog.query.options(selectinload(AuditLog.actor)).order_by(
            AuditLog.created_at.desc(), AuditLog.id.desc()).limit(100).all():
        audit.append(dict(id=row.id, action=row.action.replace('_', ' ').title(),
            actor=row.actor.name if row.actor else 'System',
            target=f'{row.target_type} #{row.target_id}' if row.target_id else row.target_type,
            details=row.details or '', at=row.created_at.isoformat() if row.created_at else None))

    skill_counts = dict(db.session.query(event_skills.c.skill_id, func.count()).group_by(
        event_skills.c.skill_id).all())
    user_counts = dict(db.session.query(user_skills.c.skill_id, func.count()).group_by(
        user_skills.c.skill_id).all())
    skills = []
    for row in Skill.query.order_by(func.lower(Skill.name), Skill.id).all():
        skills.append(dict(id=row.id, name=row.name,
            interests=[item.name for item in row.interests],
            volunteers=user_counts.get(row.id, 0), activities=skill_counts.get(row.id, 0),
            active=bool(row.is_active),
            edit_url=url_for('catalogue.skill_form', skill_id=row.id),
            archive_url=url_for('catalogue.change_state', kind='skills',
                                record_id=row.id, action='restore' if not row.is_active else 'archive')))

    category_counts = dict(db.session.query(Event.category, func.count()).group_by(
        Event.category).all())
    categories = []
    for row in ActivityCategory.query.order_by(func.lower(ActivityCategory.name), ActivityCategory.id).all():
        categories.append(dict(id=row.id, name=row.name,
            activities=category_counts.get(row.name, 0), active=bool(row.is_active),
            archive_url=url_for('catalogue.change_state', kind='categories',
                                record_id=row.id, action='restore' if not row.is_active else 'archive')))

    settings = {item.key: item.value for item in SystemSetting.query.all()}
    affiliations = []
    import json
    try:
        affiliations = sorted({str(value).strip() for value in
            json.loads(settings.get('college_affiliations') or '[]') if str(value).strip()},
            key=str.casefold)
    except (TypeError, ValueError):
        affiliations = []

    def setting_int(key, default, minimum, maximum):
        try:
            return min(maximum, max(minimum, int(settings.get(key, default))))
        except (TypeError, ValueError):
            return default

    final_director = User.query.filter_by(role='director', _is_active=True).order_by(
        User.id.desc()).first()

    response = jsonify(
        role=current_user.role, is_admin=current_user.role == 'admin',
        is_self_id=current_user.id,
        final_director_id=final_director.id if final_director else None,
        campuses=[dict(id=row.id, name=row.name) for row in Campus.query.order_by(Campus.name).all()],
        affiliations=affiliations,
        settings=dict(max_slots=setting_int('max_slots_per_event', 50, 1, 10000),
                      min_password=setting_int('default_password_length', 10, 8, 128)),
        active_total=len(active), deactivated_total=len(deactivated),
        users=active, deactivated=deactivated, audit=audit,
        skills=skills, categories=categories,
        urls=dict(create_user=url_for('admin.create_user'),
                  import_users=url_for('admin.import_users_csv'),
                  export_users=url_for('admin.export_users_csv'),
                  import_template=url_for('admin.user_import_template'),
                  settings=url_for('admin.settings'),
                  catalogue=url_for('catalogue.index'),
                  skill_new=url_for('catalogue.skill_form'),
                  category_create=url_for('admin.create_category')))
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Vary'] = 'Cookie'
    return response
