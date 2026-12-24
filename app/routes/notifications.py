"""In-app notification routes.

Notifications belong to authenticated PSU users only. A user may read/update
only their own notifications. Cross-user access is denied.
"""
import json
from flask import (Blueprint, render_template, redirect, url_for, request,
                   flash, abort)
from flask_login import login_required, current_user

from app.models.notification import Notification
from app.models import db
from sqlalchemy.orm import joinedload
from sqlalchemy.exc import SQLAlchemyError
from app.reports import parse_date_range, ReportError

notifications_bp = Blueprint('notifications', __name__)
PER_PAGE = 25


def notification_view():
    return 'unread' if request.args.get('view') == 'unread' else 'all'


def notification_query(view):
    query = Notification.query.filter_by(user_id=current_user.id)
    return query.filter_by(is_read=False) if view == 'unread' else query


def return_to_notifications():
    from app.pagination import page_number
    view = notification_view()
    total = notification_query(view).count()
    page = min(page_number(), max(1, (total + PER_PAGE - 1) // PER_PAGE))
    return redirect(url_for('notifications.list_notifications', view=view, page=page))


def notification_links(notes):
    registrations = {}
    if current_user.role == 'volunteer':
        from app.models.event import Registration
        event_ids = {note.related_event_id for note in notes if note.related_event_id}
        if event_ids:
            registrations = dict(Registration.query.with_entities(Registration.event_id, Registration.id)
                                 .filter(Registration.user_id == current_user.id,
                                         Registration.event_id.in_(event_ids)).all())
    return {note.id: guidance_content(note, registrations.get(note.related_event_id)) for note in notes}


def guidance_content(note, registration_id=None):
    """Decode only our guidance format and generate an authorized internal link."""
    if note.notification_type == 'workflow':
        unavailable = dict(text='This workflow item is unavailable. Open the relevant workspace for current records.', url=None)
        try:
            from app.models.simple_hub import DepartmentProposal, ProposalMasterlist, HubReport
            from app.services.hub_tracking import cycle_for
            payload = json.loads(note.message)
            record_id = payload['record_id']
            campus_id = payload['campus_id']
            text = payload['text']
            if payload.get('version') != 1 or not isinstance(record_id, int) or not isinstance(text, str):
                return unavailable
            kind = payload['record_type']
            if kind == 'proposal':
                row = db.session.get(DepartmentProposal, record_id)
                if not row or row.campus_id != campus_id or current_user.role != 'coordinator' or current_user.campus_id != campus_id:
                    return unavailable
                link = url_for('workspaces.annual', tab='submissions', year=cycle_for(row.call),
                               call_id=row.call_id, record=row.id, view='react')
            elif kind == 'masterlist':
                row = db.session.get(ProposalMasterlist, record_id)
                if not row or row.campus_id != campus_id:
                    return unavailable
                if current_user.role == 'coordinator' and current_user.campus_id == campus_id:
                    pass
                elif current_user.role in ('director', 'admin') and row.status in ('endorsed', 'confirmed'):
                    pass
                else:
                    return unavailable
                link = url_for('workspaces.annual', tab='masterlist', year=cycle_for(row.call),
                               call_id=row.call_id, record=row.id, view='react')
            elif kind == 'evidence':
                from app.models.simple_hub import ActivityEvidenceDecision
                from app.models.event import Event
                decision = db.session.get(ActivityEvidenceDecision, record_id)
                event = db.session.get(Event, decision.activity_id) if decision else None
                if not event or event.campus_id != campus_id or event.id != note.related_event_id:
                    return unavailable
                if current_user.role == 'coordinator':
                    if current_user.campus_id != campus_id:
                        return unavailable
                elif current_user.role not in ('director', 'admin') or event.lifecycle_status != 'approved':
                    return unavailable
                link = url_for('workspaces.activities', year=event.date.year, record=event.id,
                               detail='documents', evidence=decision.kind, view='react')
            elif kind == 'report':
                row = db.session.get(HubReport, record_id)
                if not row or row.campus_id != campus_id:
                    return unavailable
                if current_user.role == 'coordinator' and current_user.campus_id == campus_id:
                    pass
                elif current_user.role in ('director', 'admin') and row.status in ('endorsed', 'submitted', 'superseded'):
                    pass
                else:
                    return unavailable
                link = url_for('workspaces.reports', tab='reports', year=row.year,
                               quarter=row.quarter or 0, record=row.id)
                if current_user.role == 'coordinator' and note.title == 'Campus report returned':
                    return dict(text=text, url=link, label='Review correction request')
            else:
                return unavailable
            labels = {'proposal': 'View proposal', 'masterlist': 'View masterlist',
                      'evidence': 'Review documents', 'report': 'View report'}
            return dict(text=text, url=link, label=labels[kind])
        except (ValueError, KeyError, TypeError, AttributeError):
            return unavailable
    if note.notification_type == 'aop_goal':
        try:
            payload = json.loads(note.message)
            identity = payload['goal_id']
            if not isinstance(identity, int) or not isinstance(payload['text'], str) or current_user.role not in ('director', 'coordinator', 'admin'):
                raise ValueError()
            return dict(text=payload['text'], url=url_for('goals.target_detail', target_id=identity),
                        label='View AOP goal')
        except (ValueError, KeyError, TypeError):
            return dict(text='This AOP notification is unavailable. Open AOP Goals for current records.', url=None)
    if current_user.role == 'coordinator' and note.notification_type == 'registration':
        event = note.event
        if (event and current_user.campus_id and event.campus_id == current_user.campus_id
                and event.lifecycle_status == 'approved'):
            return dict(text=note.message, label='View participants',
                        url=url_for('workspaces.activities', year=event.date.year, record=event.id,
                                    detail='participants', view='react'))
    if current_user.role == 'volunteer' and note.related_event_id and note.notification_type != 'campus_guidance':
        destination = request.full_path.rstrip('?')
        if registration_id:
            return dict(text=note.message, label='View registration',
                        url=url_for('workspace.registration', registration_id=registration_id, return_to=destination))
        if note.event and note.event.lifecycle_status in ('approved', 'cancelled'):
            return dict(text=note.message, label='View activity',
                        url=url_for('events.opportunity_detail', event_id=note.event.id, return_to=destination))
        return dict(text=note.message, url=None, unavailable=True)
    if note.notification_type != 'campus_guidance':
        return dict(text=note.message, url=None)
    unavailable = dict(text='This guidance message is unavailable. Review your campus records for current guidance.', url=None)
    try:
        payload = json.loads(note.message)
        identity = payload['identity']
        if payload.get('version') == 2:
            if (current_user.role!='coordinator' or identity.get('campus_id')!=current_user.campus_id
                    or not isinstance(payload.get('text'),str)):
                return unavailable
            code=payload.get('finding_type')
            if code in ('no_targets','remaining_goals'):
                year=payload.get('year')
                if not isinstance(year,int) or not 1900<=year<=2100:return unavailable
                link=url_for('goals.workspace') if code=='no_targets' else url_for('goals.details',year=year,campus=current_user.campus_id)
            elif code=='record_attendance':
                if not note.event or note.event.campus_id!=current_user.campus_id or note.event.id!=payload.get('event_id'):return unavailable
                link=url_for('workspace.activity',event_id=note.event.id)
            elif code=='no_activities':link=url_for('coordinator.activity_calendar')
            else:return unavailable
            return dict(text=payload['text'],url=link)
        if (payload['version'] != 1 or not isinstance(payload['text'], str)
                or current_user.role != 'coordinator' or identity['campus_id'] != current_user.campus_id
                or not isinstance(identity['goal_year'], int) or not 1900 <= identity['goal_year'] <= 2100):
            return unavailable
        code = identity['rule']
        if code in ('remaining_goals', 'no_targets'):
            link = (url_for('goals.workspace') if code == 'no_targets' else
                    url_for('goals.details', year=identity['goal_year'], campus=current_user.campus_id))
        elif code=='record_attendance':
            if not note.event or note.event.campus_id!=current_user.campus_id or note.event.id!=identity.get('event_id'):
                return unavailable
            link=url_for('workspace.activity',event_id=note.event.id)
        elif code in ('pending_attendance', 'missed_targets', 'low_attendance', 'no_activities'):
            scope = identity['scope']
            if not isinstance(scope, dict) or any(not isinstance(value, list) or
                not all(isinstance(item, str) for item in value) for value in scope.values()):
                return unavailable
            query = {key: scope[key][0] for key in ('start_date', 'end_date', 'category', 'activity_name')
                     if scope.get(key)}
            parse_date_range(query.get('start_date'), query.get('end_date'))
            if identity.get('event_id'):
                if not note.event or note.event.campus_id != current_user.campus_id or note.event.id != identity['event_id']:
                    return unavailable
                query['event_id'] = note.event.id
            query['attention'] = code if code != 'no_activities' else ''
            link = url_for('coordinator.analytics', **query) + '#decision-records'
        else:
            return unavailable
        return dict(text=payload['text'], url=link)
    except (ValueError, KeyError, TypeError, AttributeError, ReportError):
        return unavailable


@notifications_bp.route('/notifications')
@login_required
def list_notifications():
    from app.pagination import paginate
    from app.performance import request_value
    view = notification_view()
    pagination = paginate(notification_query(view)
             .options(joinedload(Notification.event))
             .order_by(Notification.created_at.desc(), Notification.id.desc()), per_page=PER_PAGE)
    notes = pagination.items
    unread = request_value(('unread', current_user.id), lambda: Notification.query.filter_by(
        user_id=current_user.id, is_read=False).count())
    reminders = []
    if current_user.role == 'coordinator' and current_user.campus_id:
        from app.services.coordinator_home import attendance_reminders
        from app.services.activity_workflow import local_now
        reminders = attendance_reminders(current_user.campus_id, local_now())
    return render_template('notifications/list.html', attendance_reminders=reminders,
                           notifications=notes, unread=unread, pagination=pagination, view=view,
                           guidance_content=notification_links(notes))


@notifications_bp.route('/notifications/<int:notification_id>/read',
                        methods=['POST'])
@login_required
def mark_read(notification_id):
    note = db.session.get(Notification, notification_id)
    if note is None:
        abort(404)
    if note.user_id != current_user.id:
        flash('You cannot modify that notification.', 'error')
        return redirect(url_for('notifications.list_notifications'))
    try:
        note.is_read = True
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash('Could not mark this notification as read. Please try again.', 'error')
        return return_to_notifications()
    flash('Notification marked as read.', 'success')
    return return_to_notifications()


@notifications_bp.route('/notifications/read-all', methods=['POST'])
@login_required
def mark_all_read():
    try:
        Notification.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        flash('Could not update notifications. Please try again.', 'error')
        return return_to_notifications()
    flash('All notifications marked as read.', 'success')
    return return_to_notifications()
