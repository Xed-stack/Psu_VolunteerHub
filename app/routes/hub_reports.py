"""Evidence, quarterly reports, frozen exports and OVPREI recording."""
from datetime import datetime
from pathlib import Path
from werkzeug.datastructures import MultiDict

from flask import (Blueprint, abort, current_app, send_file, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from app.models import db
from app.models.event import Campus, Event
from app.models.simple_hub import (ConsolidatedReport, EvidenceTemplate, HubActivityLink,
                                   HubReport, HubReportItem, OvpreiReceipt, ReportingDeadline)
from app.services import hub_categories as categories
from app.services import hub_documents as docs
from app.services import hub_reports as reports
from app.models.notification import notify_campus_coordinators, notify_directors, workflow_message
from app.services import hub_tracking as tracking
from app.services.activity_workflow import save_document, local_now
from app.utils.decorators import role_required, roles_required

reports_bp = Blueprint('hub_reports', __name__, url_prefix='/hub/reports')


def _report_saved(report):
    if request.accept_mimetypes.best == 'application/json':
        return jsonify(redirect_url=url_for('workspaces.reports', year=report.year,
            quarter=report.quarter or 0, record=report.id, view='react'),
            record_id=report.id, version=report.version, status=report.status)
    return redirect(url_for('hub_reports.detail', report_id=report.id))


@reports_bp.errorhandler(HTTPException)
def report_request_error(error):
    if request.accept_mimetypes.best == 'application/json':
        db.session.rollback()
        return jsonify(error=error.description), error.code
    return error

def _campus_scope():
    if current_user.role == 'coordinator':
        if not current_user.campus_id:
            abort(403)
        return current_user.campus_id
    if current_user.role in ('director', 'admin'):
        return None
    abort(403)


def _visible(report_id):
    report = db.session.get(HubReport, report_id) or abort(404)
    campus_id = _campus_scope()
    if campus_id is not None:
        if report.campus_id != campus_id:
            abort(403)
        return report
    if report.status not in ('endorsed', 'submitted', 'superseded'):
        abort(403, description='Only endorsed report versions are available to the Director.')
    return report


def _form_urls(report, return_to=None):
    urls = {}
    for kind, value in (report.form_statuses or {}).items():
        if isinstance(value, dict) and value.get('document'):
            token = docs.make_token('report_form', report, key=kind)
            urls[kind] = dict(view=docs.viewer_url(token, return_to or request.full_path.rstrip('?')),
                              download=url_for('hub.document_download', token=token),
                              name=value['document'].get('name', kind))
    return urls


def _date(value, field):
    try:
        return datetime.strptime(value, '%Y-%m-%d')
    except (TypeError, ValueError):
        abort(400, description=f'Enter {field} in YYYY-MM-DD format.')


def _working_form(kind):
    if kind not in reports.FORM_KINDS:
        abort(404)
    return Path(current_app.instance_path) / 'rei-forms' / '2026' / f'{kind}.docx'


@reports_bp.get('/templates/2026/<kind>')
@login_required
@roles_required('director', 'coordinator')
def working_form(kind):
    _campus_scope()
    path = _working_form(kind)
    if not path.is_file() or path.is_symlink():
        abort(404)
    return docs.serve(dict(name=f'PSU-2026-{kind}.docx', path=path, mime=None, inline=False), download=True)


@reports_bp.route('/templates', methods=['GET', 'POST'])
@login_required
@roles_required('director', 'coordinator')
def templates():
    _campus_scope()
    if request.method == 'POST':
        if current_user.role != 'director':
            abort(403)
        kind = request.form.get('kind', '')
        title = request.form.get('title', '').strip()[:160]
        if kind not in reports.FORM_KINDS or not title:
            abort(400, description='Choose a listed form and enter its title.')
        try:
            document, _ = save_document(request.files.get('document'))
        except ValueError as exc:
            abort(400, description=str(exc))
        version = 1 + (EvidenceTemplate.query.filter_by(kind=kind).count())
        db.session.add(EvidenceTemplate(kind=kind, title=title, version=version,
                                        document=document))
        db.session.commit()
        flash('Working form template saved. It is not the final official format.', 'success')
        return redirect(url_for('hub_reports.templates'))
    rows = (EvidenceTemplate.query.filter(EvidenceTemplate.kind.in_(reports.FORM_KINDS)).order_by(EvidenceTemplate.kind, EvidenceTemplate.version.desc()).all()
            if current_user.role == 'director' else [])
    urls = {row.id: docs.viewer_url(docs.make_token('template', row),
                                    request.full_path.rstrip('?')) for row in rows}
    return render_template('hub/reports/templates.html',
        templates=rows, template_urls=urls,
        working_forms={kind: url_for('hub_reports.working_form', kind=kind)
                       for kind in reports.FORM_KINDS if _working_form(kind).is_file()},
        form_numbers=reports.FORM_NUMBERS, form_kinds=reports.FORM_KINDS, form_labels=reports.FORM_LABELS)


@reports_bp.route('')
@login_required
@roles_required('coordinator', 'director', 'admin')
def index():
    _campus_scope()
    return redirect(url_for('workspaces.reports',
        **{key: request.args[key] for key in ('tab', 'year', 'quarter', 'campus_id', 'record')
           if key in request.args}))


@reports_bp.route('/quarterly/new', methods=['POST'])
@login_required
@role_required('coordinator')
def quarterly_new():
    try:
        year = int(request.form.get('year', ''))
        quarter = int(request.form.get('quarter', ''))
    except ValueError:
        abort(400, description='Choose a valid year and calendar quarter.')
    if year < 2000 or year > 9998 or quarter not in (1, 2, 3, 4):
        abort(400, description='Choose a valid year and calendar quarter.')
    campus_id = _campus_scope()
    tracking.reserve_sqlite_writer()
    Campus.query.filter_by(id=campus_id).with_for_update().one()
    existing = reports.active_quarterly_reports(campus_id, year, quarter).order_by(
        (HubReport.status == 'draft').desc(), HubReport.id.desc()).with_for_update().first()
    if existing:
        flash('Opened the existing quarterly report. Use its revision process for corrections.', 'info')
        return _draft_created(existing)
    events = reports.eligible_activities(campus_id, year, quarter, local_now())
    if not events:
        abort(409, description='No ended, published activities with complete evidence in this quarter.')
    report = add_quarterly_draft(campus_id, year, quarter, events)
    db.session.commit()
    flash('Quarterly draft created. Review its activities and evidence.', 'success')
    return _draft_created(report)


def add_quarterly_draft(campus_id, year, quarter, events):
    report = HubReport(reference=tracking.next_reference(
        HubReport, f'QR-Q{quarter}', year=year),
        campus_id=campus_id, year=year, quarter=quarter, scope='quarterly',
        title=f'{year} Q{quarter} campus accomplishments',
        activity_ids=[event.id for event in events])
    db.session.add(report)
    db.session.flush()
    for event in events:
        _add_activity(report, event)
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Generated quarterly draft from eligible activities', actor_id=current_user.id)
    return report


def _draft_created(report):
    if request.accept_mimetypes.best == 'application/json':
        return jsonify(redirect_url=url_for('workspaces.reports', tab='reports', year=report.year,
            quarter=report.quarter or 0, record=report.id))
    return redirect(url_for('hub_reports.detail', report_id=report.id))


@reports_bp.post('/<int:report_id>/recovery')
@login_required
@role_required('coordinator')
def save_recovery(report_id):
    """Keep incomplete edits private until the coordinator saves the report."""
    from uuid import uuid4
    from app.models.workspace import FormDraft

    _visible(report_id)
    if request.content_length and request.content_length > 512 * 1024:
        abort(413)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get('entries'), list):
        abort(400)
    report = HubReport.query.filter_by(id=report_id).populate_existing().with_for_update().one()
    if report.status != 'draft' or data.get('revision') != reports.draft_revision(report):
        abort(409, description='The shared report changed. Copy your edits before reloading.')
    sections = {'forms', 'results', 'exclusions', 'include-activities'}
    sections.update(f'items/{item.id}' for item in report.items)
    for entry in data['entries']:
        if (not isinstance(entry, list) or len(entry) != 2 or not isinstance(entry[0], str)
                or entry[0] not in sections or not isinstance(entry[1], list)):
            abort(400)
        sections.remove(entry[0])
        for field in entry[1]:
            if (not isinstance(field, list) or len(field) != 2
                    or not all(isinstance(value, str) for value in field)
                    or field[0] == 'csrf_token' or len(field[0]) > 160 or len(field[1]) > 2000):
                abort(400)

    row = reports.recovery_rows(report, current_user.id).with_for_update().first()
    previous = row.payload if row and row.payload.get('revision') == data['revision'] else {}
    if data.get('token') != previous.get('token'):
        abort(409, description='Private edits changed in another tab. Copy your edits before reloading.')
    token = None
    if data['entries']:
        if not row:
            row = FormDraft(user_id=current_user.id, campus_id=report.campus_id,
                            key=f'report-recovery:{report.id}')
            db.session.add(row)
        token = uuid4().hex
        row.payload = dict(revision=data['revision'], entries=data['entries'], token=token)
    elif row:
        db.session.delete(row)
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        abort(409, description='Could not save the private copy. Check your other tabs.')
    return jsonify(token=token)


@reports_bp.post('/<int:report_id>/draft')
@login_required
@role_required('coordinator')
def save_draft(report_id):
    """Apply every changed section together, including its audit entries."""
    endorse_after_save = request.form.get('endorse_after_save') == '1'
    if endorse_after_save:
        tracking.reserve_sqlite_writer()
    _visible(report_id)
    report = HubReport.query.filter_by(id=report_id).populate_existing().with_for_update().one()
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    if request.form.get('revision') != reports.draft_revision(report):
        abort(409, description='This draft changed elsewhere. Copy your edits and reload before saving.')
    if endorse_after_save and (report.scope != 'quarterly' or not report.quarter):
        abort(409, description='Save and endorse is available for quarterly drafts.')
    recovery = reports.recovery_state(report, current_user.id, request.form['revision'])
    if (request.form.get('recovery_token') or None) != (recovery or {}).get('token'):
        abort(409, description='Private edits changed elsewhere. Copy your edits before reloading.')
    sections = request.form.getlist('section')
    if not sections or len(set(sections)) != len(sections):
        abort(400, description='Choose each changed section once.')
    created = []

    def store(upload):
        document, fields = save_document(upload)
        created.append(document['path'])
        return document, fields

    try:
        terminal_sources = None
        # Apply activity changes before validating suggestions tied to that scope.
        for section in sorted(sections, key=lambda key: key in ('forms', 'results')):
            prefix = section + ':'
            form = MultiDict((key[len(prefix):], value) for key, value in request.form.items(multi=True)
                             if key.startswith(prefix))
            if section == 'forms':
                files = {key[len(prefix):]: value for key, value in request.files.items() if key.startswith(prefix)}
                _apply_save_forms(report, form, files, store)
            elif section == 'results':
                _apply_save_results(report, form)
            elif section == 'exclusions':
                _apply_exclusions(report, form)
            elif section == 'include-activities':
                _apply_include_activities(report, form)
                db.session.flush()
                db.session.expire(report, ['items'])
            elif section.startswith('items/') and section[6:].isdecimal():
                if form.get('terminal_item_source') and terminal_sources is None:
                    terminal_sources = reports.draft_inputs(report)[0].get('terminal_report', {})
                _apply_save_item(report, form, int(section[6:]), terminal_sources)
            else:
                abort(400, description='Unknown report section.')
        if endorse_after_save:
            _freeze_endorsed_report(report)
        else:
            reports.recovery_rows(report, current_user.id).delete(synchronize_session=False)
        db.session.commit()
    except Exception:
        db.session.rollback()
        for name in created:
            path = docs.private_file(name)
            if path:
                path.unlink(missing_ok=True)
        raise
    if endorse_after_save:
        flash('Report endorsed. Its totals and evidence references are frozen.', 'success')
    return _report_saved(report)


def _apply_include_activities(report, form):
    if report.status != 'draft' or report.scope != 'quarterly' or not report.quarter:
        abort(409, description='Activities can only be added to a quarterly draft. Endorsed versions are read-only.')
    ids = set(form.getlist('activity_id', type=int))
    existing = set(report.activity_ids or []) | {item.activity_id for item in report.items}
    eligible = {event.id: event for event in reports.eligible_activities(
        report.campus_id, report.year, report.quarter, local_now())}
    if not ids or not ids.issubset(eligible):
        abort(409, description='Select ended, published activities from this campus and quarter with complete attendance and evidence.')
    additions = ids - existing
    for identity in sorted(additions):
        event = eligible[identity]
        _add_activity(report, event)
    report.activity_ids = sorted(existing | additions)
    if additions:
        tracking.record_action(report.reference, report.version, 'report_draft',
            f'Included {len(additions)} ready activities in quarterly draft', actor_id=current_user.id)


@reports_bp.post('/<int:report_id>/include-activities')
@login_required
@role_required('coordinator')
def include_activities(report_id):
    report = _visible(report_id)
    report = HubReport.query.filter_by(id=report.id).with_for_update().one()
    _apply_include_activities(report, request.form)
    db.session.commit()
    destination = url_for('workspaces.reports', tab='reports', year=report.year,
        quarter=report.quarter, record=report.id, rtab='activities')
    if request.accept_mimetypes.best == 'application/json':
        return jsonify(redirect_url=destination)
    return redirect(destination)


def _add_activity(report, event):
    codes = [dict(group=code.split('-', 1)[0], code=code, label=categories.LABELS[code])
             for code in categories.codes_for(event.id) if code in categories.LABELS]
    db.session.add(HubReportItem(report_id=report.id, activity_id=event.id,
        category=event.category or 'General', category_codes=codes,
        evidence_versions=_linked_evidence(event.id)))


def _linked_evidence(event_id):
    """Map evidence kind to its stored descriptor from activity uploads."""
    from app.models.event import Milestone
    result = {}
    for row in Milestone.query.filter_by(event_id=event_id).all():
        if row.category == 'impact_analysis':
            continue
        result[row.category or 'evidence'] = dict(path=row.upload_path, name=row.filename,
                                                   version=1)
    from app.models.simple_hub import ActivityEvidenceDecision
    for decision in ActivityEvidenceDecision.query.filter_by(activity_id=event_id).all():
        if decision.kind not in reports.FORM_KINDS:
            continue
        if decision.status == 'not_applicable':
            result.pop(decision.kind, None)
        elif decision.document:
            result[decision.kind] = dict(decision.document, version=decision.document.get('version', 1))
    link = HubActivityLink.query.filter_by(event_id=event_id).first()
    if link and link.presidential_approval_reference:
        result['presidential_approval'] = dict(reference=link.presidential_approval_reference,
                                                version=1)
    return result


@reports_bp.route('/project/new', methods=['POST'])
@login_required
@role_required('coordinator')
def project_new():
    title = request.form.get('title', '').strip()[:200]
    year = request.form.get('year', type=int) or local_now().year
    ids = request.form.getlist('activity_id', type=int)
    if not title or not ids or not 2000 <= year <= 9998:
        abort(400, description='Enter a project title and choose linked activities.')
    selected = set(ids)
    events = [event for event in reports.eligible_activities(_campus_scope(), year, None, local_now())
              if event.id in selected]
    if len(events) != len(selected):
        abort(400, description='Choose completed campus activities from this year with complete attendance and evidence.')
    report = HubReport(reference=tracking.next_reference(HubReport, 'PJR', year=year),
        campus_id=_campus_scope(), year=year, quarter=None, scope='project', title=title,
        activity_ids=[event.id for event in events])
    db.session.add(report)
    db.session.flush()
    for event in events:
        _add_activity(report, event)
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Created project report covering linked activities', actor_id=current_user.id)
    db.session.commit()
    flash('Project report created.', 'success')
    return _draft_created(report)


def _selected_report_ids(field):
    raw_ids = request.form.getlist(field)
    if not raw_ids or any(not value.isascii() or not value.isdecimal() or len(value) > 19
                          or not 0 < int(value) < 2**63 for value in raw_ids):
        abort(400, description='Select valid campus reports and try again.')
    ids = [int(value) for value in raw_ids]
    if len(ids) != len(set(ids)):
        abort(400, description='Select each campus report only once.')

    return ids


@reports_bp.route('/annual/new', methods=['POST'])
@login_required
@role_required('coordinator')
def annual_new():
    """Annual draft reuses underlying records instead of re-encoding them."""
    title = request.form.get('title', '').strip()[:200]
    year = request.form.get('year', type=int) or local_now().year
    ids = _selected_report_ids('source_report_id')
    if not 2000 <= year <= 9998 or not ids:
        abort(400, description='Choose a reporting year and at least one quarterly report.')
    tracking.reserve_sqlite_writer()
    campus_id = _campus_scope()
    Campus.query.filter_by(id=campus_id).with_for_update().one()
    sources = reports.current_reports(HubReport.query.filter(
        HubReport.id.in_(ids), HubReport.year == year, HubReport.scope == 'quarterly',
        HubReport.campus_id == _campus_scope(),
        HubReport.status.in_(('endorsed', 'submitted'))).all())
    if not title or len(sources) != len(set(ids)) or any(not row.frozen for row in sources):
        abort(400, description='Enter a title and choose endorsed quarterly reports for this campus and year.')
    try:
        reports.validate_consolidation_sources(sources)
    except ValueError as exc:
        abort(400, description=str(exc))
    activities = reports.annual_activities(sources)
    existing = HubReport.query.filter_by(campus_id=campus_id, year=year, scope='annual').filter(
        HubReport.status != 'superseded').order_by(
        (HubReport.status == 'draft').desc(), HubReport.id.desc()).with_for_update().first()
    if existing:
        if set(existing.activity_ids or []) != set(activities):
            abort(409, description='The existing annual report covers different activities. Open it to review the saved selection.')
        flash('Opened the existing annual report. Its saved activities are unchanged.', 'info')
        return _draft_created(existing)
    activity_ids = list(activities)
    if not activity_ids:
        abort(409, description='The selected reports contain no activities to reuse.')
    report = HubReport(reference=tracking.next_reference(HubReport, 'AR', year=year),
        campus_id=_campus_scope(), year=year, quarter=None, scope='annual', title=title,
        activity_ids=activity_ids)
    db.session.add(report)
    db.session.flush()
    for activity_id, row in activities.items():
        codes = [dict(group=code.split('-', 1)[0], code=code, label=categories.LABELS.get(code, code))
                 for code in row.get('categories') or []]
        db.session.add(HubReportItem(report_id=report.id, activity_id=activity_id,
            category=row.get('category') or 'General', category_codes=codes,
            conducted=bool(row.get('conducted')), participated=bool(row.get('participated')),
            evidence_versions=row.get('evidence_versions') or {},
            beneficiary_encounters=row.get('beneficiary_encounters'),
            distinct_person_supported=bool(row.get('distinct_person_supported'))))
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Created annual draft by reusing recorded activities', actor_id=current_user.id)
    db.session.commit()
    flash('Annual draft created from existing records. No activity was re-encoded.', 'success')
    return _draft_created(report)


@reports_bp.route('/deadline/new', methods=['POST'])
@login_required
@role_required('director')
def deadline_new():
    reference = request.form.get('reference', '').strip()[:120]
    if not reference:
        abort(400, description='Enter the reference for the supplied reporting dates.')
    year = request.form.get('year', type=int) or local_now().year
    raw_quarter = request.form.get('quarter', '').strip()
    if raw_quarter not in ('', '0', '1', '2', '3', '4'):
        abort(400, description='Choose an annual deadline or a calendar quarter.')
    quarter = int(raw_quarter) if raw_quarter.isdigit() and raw_quarter in ('1', '2', '3', '4') else None
    campus_id = request.form.get('campus_id', type=int) or None
    endorsement = request.form.get('endorsement_due', '').strip()
    submission = request.form.get('submission_due', '').strip()
    if not endorsement and not submission:
        abort(400, description='Supply at least one reporting date.')
    endorsement_date = _date(endorsement, 'the endorsement date') if endorsement else None
    submission_date = _date(submission, 'the submission date') if submission else None
    if endorsement_date and submission_date and submission_date < endorsement_date:
        abort(400, description='Submission cannot be due before endorsement.')
    db.session.add(ReportingDeadline(campus_id=campus_id, year=year, quarter=quarter,
        endorsement_due=endorsement_date, submission_due=submission_date,
        reference=reference))
    db.session.commit()
    flash('Reporting dates recorded with their reference.', 'success')
    if request.accept_mimetypes.best == 'application/json':
        return jsonify(redirect_url=url_for('workspaces.reports', year=year, quarter=quarter or 0,
            campus_id=campus_id))
    return redirect(url_for('hub_reports.index'))


@reports_bp.route('/consolidate', methods=['POST'])
@login_required
@role_required('director')
def consolidate():
    tracking.reserve_sqlite_writer()
    from app.services import consolidation_workspace
    from app.models.user import User
    # Serialize a Director's saves on databases supporting row locks.
    User.query.filter_by(id=current_user.id).with_for_update().first()
    key = request.form.get('request_key', '').strip()[:100]
    try:
        year = int(request.form.get('year') or local_now().year)
        quarter = int(request.form.get('quarter') or 0) or None
        base_id = int(request.form.get('base_id') or 0)
    except ValueError:
        abort(400, description='Choose a valid year, period and saved package.')
    if not 2000 <= year <= 9998 or quarter not in (None, 1, 2, 3, 4):
        abort(400, description='Choose a valid reporting period.')
    ids = _selected_report_ids('report_id')

    def prior_request():
        if not key:
            return None
        for row in ConsolidatedReport.query.filter_by(created_by_id=current_user.id, year=year, quarter=quarter).all():
            saved_request = (row.frozen or {}).get('save_request') or {}
            if saved_request.get('key') == key:
                if sorted(row.selected_report_ids or []) != sorted(set(ids)) or saved_request.get('base_id') != base_id:
                    abort(409, description='This save request belongs to a different source selection. Start a new save.')
                return row
        return None
    previous = prior_request()
    if previous:
        return _package_saved(previous)
    base = ConsolidatedReport.query.filter_by(id=base_id).with_for_update().first() if base_id else None
    if base_id and (not base or base.year != year or base.quarter != quarter):
        abort(400, description='Choose a saved package from the same period.')
    if base and consolidation_workspace.historical(base):
        abort(409, description='A newer package version exists. Open the current version before saving a revision.')
    sources = reports.current_reports(HubReport.query.filter(
        HubReport.id.in_(ids), HubReport.status.in_(('endorsed', 'submitted'))).with_for_update().all())
    if not ids or len(sources) != len(set(ids)):
        abort(400, description='Select only current endorsed campus versions to consolidate.')
    try:
        consolidation = reports.build_consolidation(sources, year, quarter, actor_id=current_user.id)
        payload = dict(consolidation.frozen or {})
        if base:
            with db.session.no_autoflush:
                next_version = (db.session.query(db.func.max(ConsolidatedReport.version))
                    .filter(ConsolidatedReport.reference == base.reference).scalar() or 0) + 1
            consolidation.reference = base.reference
            consolidation.version = next_version
            payload.update(reference=consolidation.reference, version=consolidation.version,
                           revises_package_id=base.id)
        if key:
            payload['save_request'] = dict(key=key, base_id=base_id)
        consolidation.frozen = payload
        tracking.record_action(consolidation.reference, consolidation.version,
            'report_draft', 'Saved consolidation of current endorsed campus versions',
            actor_id=current_user.id, actor_label=current_user.name)
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        abort(400, description=str(exc))
    except SQLAlchemyError:
        db.session.rollback()
        previous = prior_request()
        if previous:
            return _package_saved(previous)
        abort(409, description='Unable to confirm the package save. Retry to check the saved state.')
    if request.accept_mimetypes.best != 'application/json':
        flash('Saved Consolidation Version created.', 'success')
    return _package_saved(consolidation)


def _package_saved(package):
    if request.accept_mimetypes.best == 'application/json':
        response = jsonify(package_id=package.id, reference=package.reference,
            version=package.version, status=package.status,
            redirect_url=url_for('workspaces.reports', tab='consolidation', year=package.year,
                quarter=package.quarter or 0, consolidation_id=package.id))
        response.headers['Cache-Control'] = 'no-store'
        return response
    return redirect(url_for('hub_reports.consolidation_detail', consolidation_id=package.id))


@reports_bp.route('/consolidation/<int:consolidation_id>')
@login_required
@roles_required('director', 'admin')
def consolidation_detail(consolidation_id):
    consolidation = db.session.get(ConsolidatedReport, consolidation_id) or abort(404)
    return redirect(url_for('workspaces.reports', tab='consolidation',
        year=consolidation.year, quarter=consolidation.quarter or 0,
        consolidation_id=consolidation.id))


@reports_bp.post('/consolidation/<int:consolidation_id>/endorse')
@login_required
@role_required('director')
def consolidation_endorse(consolidation_id):
    tracking.reserve_sqlite_writer()
    consolidation = ConsolidatedReport.query.filter_by(id=consolidation_id).with_for_update().first_or_404()
    key = request.form.get('request_key', '').strip()[:100]
    prior = (consolidation.frozen or {}).get('endorse_request') or {}
    if key and consolidation.status == 'endorsed' and prior.get('key') == key and prior.get('actor_id') == current_user.id:
        return _package_saved(consolidation)
    from app.services.consolidation_workspace import historical
    if historical(consolidation):
        abort(409, description='This is a historical draft. Open the current saved version before endorsement.')
    if consolidation.status != 'draft' or not consolidation.frozen:
        abort(409, description='Only a saved consolidation version can be endorsed.')
    selected_ids = set(consolidation.selected_report_ids)
    sources = HubReport.query.filter(HubReport.id.in_(selected_ids)).with_for_update().all()
    if len(sources) != len(selected_ids):
        abort(409, description='A source version is no longer available. Save a new consolidation.')
    try:
        reports.validate_consolidation_sources(sources)
    except ValueError as exc:
        abort(409, description=str(exc))
    payload = dict(consolidation.frozen, status='endorsed',
                   endorsed_at=datetime.utcnow().isoformat(), endorsed_by=current_user.name)
    if key:
        payload['endorse_request'] = dict(key=key, actor_id=current_user.id)
    updated = db.session.execute(db.update(ConsolidatedReport).where(
        ConsolidatedReport.id == consolidation.id, ConsolidatedReport.status == 'draft')
        .values(status='endorsed', frozen=payload))
    if updated.rowcount != 1:
        abort(409, description='This consolidation version is no longer awaiting endorsement.')
    tracking.record_action(consolidation.reference, consolidation.version, 'report_endorsed',
                           'Recorded external endorsement of consolidation version', actor_id=current_user.id, actor_label=current_user.name)
    db.session.commit()
    if request.accept_mimetypes.best != 'application/json':
        flash('External endorsement recorded. This saved package version is locked.', 'success')
    return _package_saved(consolidation)


@reports_bp.route('/consolidation/<int:consolidation_id>/export/<format>')
@login_required
@role_required('director')
def consolidation_export(consolidation_id, format):
    if format not in ('pdf', 'xlsx', 'csv', 'zip'):
        abort(404)
    consolidation = db.session.get(ConsolidatedReport, consolidation_id) or abort(404)
    frozen = consolidation.frozen
    if not frozen:
        abort(409, description='No frozen consolidation is available for this version.')
    if format == 'zip':
        return send_file(reports.export_package(frozen), as_attachment=True,
                         download_name=f'{consolidation.reference}-v{consolidation.version}.zip',
                         mimetype='application/zip')
    stream = (reports.export_pdf(frozen) if format == 'pdf' else
              reports.export_xlsx(frozen) if format == 'xlsx' else
              reports.export_consolidation_csv(frozen))
    mimetype = ('application/pdf' if format == 'pdf' else
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' if format == 'xlsx' else
                'text/csv; charset=utf-8')
    return send_file(stream, as_attachment=True,
                     download_name=f'{consolidation.reference}-v{consolidation.version}.{format}',
                     mimetype=mimetype)


@reports_bp.post('/consolidation/<int:consolidation_id>/workflow')
@login_required
@role_required('director')
def consolidation_workflow(consolidation_id):
    abort(410, description='OVPREI submission and receipt recording are no longer available. Export the saved package for external reporting.')

@reports_bp.route('/incomplete')
@login_required
@roles_required('coordinator', 'director', 'admin')
def incomplete():
    campus_id = _campus_scope()
    if campus_id is None:
        campus_id = request.args.get('campus_id', type=int)
    rows = reports.incomplete_activities(campus_id, local_now().year, None)
    return render_template('hub/reports/incomplete.html', rows=rows, campus_id=campus_id)


@reports_bp.route('/<int:report_id>')
@login_required
@roles_required('coordinator', 'director', 'admin')
def detail(report_id):
    report = _visible(report_id)
    return redirect(url_for('workspaces.reports', tab='reports', year=report.year,
        quarter=report.quarter or 0, record=report.id))


def _apply_save_forms(report, form, files, store):
    statuses = {}
    choices = None
    suggested_id = (report.form_statuses or {}).get('terminal_report', {}).get('suggested_source_id')
    pending_suggestion = None
    if any(form.get(f'forms.{kind}.suggested') for kind in reports.FORM_KINDS):
        choices, _, _, inputs = reports.draft_inputs(report)
        for kind in reports.FORM_KINDS:
            recorded = form.get(f'forms.{kind}.suggested')
            if not recorded:
                continue
            current = inputs['reason_suggestions'].get(kind)
            if (not current or current['status'] != form.get(f'forms.{kind}.status')
                    or current['reason'] != recorded):
                abort(409, description=f"Activity records changed for {reports.FORM_LABELS[kind]}. "
                      "Reload the draft or choose the decision manually before saving.")
    for kind in reports.FORM_KINDS:
        value = form.get(f'forms.{kind}.status')
        reuse = form.get(f'forms.{kind}.reuse')
        upload = files.get(f'forms.{kind}.document')
        if (kind == 'terminal_report' and reuse and reuse == suggested_id and not value
                and not (upload and upload.filename)):
            pending_suggestion = {'suggested_source_id': reuse,
                                  'reason': form.get(f'forms.{kind}.reason', '').strip()[:2000]}
            continue
        if reuse and (value != 'required' or (upload and upload.filename)):
            abort(400, description='Choose Required and select either an existing file or a new upload.')
        if not value:
            continue
        item = dict(status=value, reason=form.get(f'forms.{kind}.reason', '').strip())
        if reuse:
            from werkzeug.datastructures import FileStorage
            if choices is None:
                choices = reports.draft_inputs(report)[0]
            source = choices.get(kind, {}).get(reuse)
            if not source:
                abort(409, description='This file is no longer available. Reload the report and choose again.')
            previous = (report.form_statuses or {}).get(kind, {})
            if previous.get('source_id') == reuse and docs.private_file(previous.get('document', {}).get('path')):
                statuses[kind] = dict(previous, **item)
                continue
            try:
                with source['path'].open('rb') as stream:
                    item['document'], _ = store(FileStorage(stream, filename=source['name']))
                item['source_activity_id'] = source['activity_id']
                item['source_id'] = reuse
            except (OSError, ValueError):
                abort(400, description='Unable to copy this document. Choose a valid PDF or DOCX up to 10 MB.')
        elif upload and upload.filename:
            try:
                item['document'], _ = store(upload)
            except ValueError as exc:
                abort(400, description=str(exc))
        elif value == 'required':
            previous = (report.form_statuses or {}).get(kind, {})
            item.update({k: previous[k] for k in ('document', 'source_id', 'source_activity_id') if k in previous})
        statuses[kind] = item
    try:
        reports.validate_form_statuses(statuses, require_reason=True)
    except ValueError as exc:
        abort(400, description=str(exc))
    if pending_suggestion:
        statuses['terminal_report'] = pending_suggestion
    report.form_statuses = statuses
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Recorded form applicability and reasons', actor_id=current_user.id)


@reports_bp.route('/<int:report_id>/forms', methods=['POST'])
@login_required
@role_required('coordinator')
def save_forms(report_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    _apply_save_forms(report, request.form, request.files, save_document)
    db.session.commit()
    flash('Form decisions saved. Required forms are not inferred from the template list.', 'success')
    return _report_saved(report)


def _apply_save_results(report, form):
    expected = {key: form.get('expected.' + key, '').strip()[:2000]
                for key in ('beneficiaries', 'beneficiary_groups', 'volunteers', 'services',
                            'outcomes')}
    actual = {key: form.get('actual.' + key, '').strip()[:2000]
              for key in ('beneficiaries', 'beneficiary_groups', 'reported_volunteers',
                          'services', 'outcomes', 'challenges', 'recommendations',
                          'survey_summary', 'documented_hours')}
    suggestion = form.get('volunteer_attendance_suggestion')
    if suggestion and actual['reported_volunteers'] == suggestion:
        if str(reports.reported_volunteer_suggestion(report)) != suggestion:
            abort(409, description='Attendance or the included activities changed. Review the volunteer count and enter the reportable total before saving.')
    supporting = {key: form.get(f'evidence_source.{key}') for key in actual if form.get(f'evidence_source.{key}')}
    if supporting:
        current = reports.supporting_suggestions(report, reports.draft_inputs(report)[0],
                                                 include_saved=bool(report.replaces_id))
        if any(key not in current or current[key]['source_id'] != source or current[key]['value'] != actual[key]
               for key, source in supporting.items()):
            abort(409, description='The verified activity evidence changed. Review the suggested results before saving.')
    terminal_sources = {key: form.get(f'terminal_actual_source.{key}')
                        for key in reports.TERMINAL_ACTUAL_LABELS.values()
                        if form.get(f'terminal_actual_source.{key}')}
    terminal = reports.terminal_actual_suggestion(report) if terminal_sources else None
    verified = dict(terminal['values']) if terminal else {}
    if form.get('impact_follow_up') and not report.replaces_id and report.scope == 'quarterly':
        base = str((report.actual or {}).get('recommendations') or '')
        if 'recommendations' in terminal_sources:
            base = verified.get('recommendations', '')
        suggestion = reports.impact_suggestion(report, base)
        if not suggestion or actual['recommendations'] != suggestion['value']:
            abort(409, description='Review the five-year follow-ups for the included activities before saving.')
        if 'recommendations' in verified:
            verified['recommendations'] = suggestion['value']
    if terminal_sources:
        if not terminal or any(source != terminal['source_id'] or actual[key] != verified.get(key)
                               for key, source in terminal_sources.items()):
            abort(409, description='The verified terminal report or the included activities changed. Review the suggestions before saving results.')
    report.expected = expected
    report.actual = actual
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Recorded expected and actual results separately', actor_id=current_user.id)


@reports_bp.route('/<int:report_id>/results', methods=['POST'])
@login_required
@role_required('coordinator')
def save_results(report_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    _apply_save_results(report, request.form)
    db.session.commit()
    flash('Results saved. Reported volunteers are separate from attendance evidence.', 'success')
    return _report_saved(report)


def _apply_save_item(report, form, item_id, terminal_sources=None):
    item = db.session.get(HubReportItem, item_id) or abort(404)
    if item.report_id != report.id:
        abort(404)
    source_id = form.get('terminal_item_source')
    if source_id:
        if terminal_sources is None:
            terminal_sources = reports.draft_inputs(report)[0].get('terminal_report', {})
        if terminal_sources.get(source_id, {}).get('activity_id') != item.activity_id:
            abort(409, description='The verified terminal report changed. Review the activity details before saving.')
        item.evidence_versions = {**(item.evidence_versions or {}), 'reviewed_terminal': source_id}
    item.category = form.get('category', '').strip()[:50] or item.category
    item.conducted = bool(form.get('conducted'))
    item.participated = bool(form.get('participated'))
    codes = [code for code in dict.fromkeys(form.getlist(f'item.{item.id}.codes'))
             if code in categories.LABELS]
    if not source_id or codes != [reports._code_parts(entry)[1] for entry in item.category_codes or []]:
        categories.set_categories(item.activity_id, codes)
    item.category_codes = [dict(group=code.split('-', 1)[0], code=code,
                                label=categories.LABELS[code]) for code in codes]
    raw_count = form.get(f'item.{item.id}.beneficiary_encounters', '').strip()
    if raw_count:
        if not raw_count.isdigit():
            abort(400, description='Enter a whole number for beneficiary encounters.')
        item.beneficiary_encounters = int(raw_count)
    else:
        item.beneficiary_encounters = None
    item.distinct_person_supported = bool(form.get(f'item.{item.id}.distinct_person'))
    basis = form.get('beneficiary_basis', '').strip()[:2000]
    if basis:
        report.beneficiary_basis = basis
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Updated classification, indicator codes and beneficiary basis', actor_id=current_user.id)


@reports_bp.route('/<int:report_id>/items/<int:item_id>', methods=['POST'])
@login_required
@role_required('coordinator')
def save_item(report_id, item_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    _apply_save_item(report, request.form, item_id)
    db.session.commit()
    return _report_saved(report)


def _apply_exclusions(report, form):
    entries = [dict(activity_id=raw_id,
                    reason=form.get(f'exclusion.reason.{raw_id}', ''))
               for raw_id in form.getlist('exclusion.activity_id')]
    try:
        report.exclusions = reports.build_exclusions(report, entries)
        excluded = reports.excluded_ids(report)
        report.form_statuses = {kind: ({k: v for k, v in item.items() if k in ('status', 'reason')}
            if item.get('source_activity_id') in excluded else item)
            for kind, item in (report.form_statuses or {}).items()}
    except ValueError as exc:
        abort(400, description=str(exc))
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Recorded excluded activities with reasons', actor_id=current_user.id)


@reports_bp.route('/<int:report_id>/exclusions', methods=['POST'])
@login_required
@role_required('coordinator')
def exclusions(report_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    _apply_exclusions(report, request.form)
    db.session.commit()
    flash('Exclusions saved with reasons. Excluded activities are left out of totals.', 'success')
    return _report_saved(report)


@reports_bp.route('/<int:report_id>/endorse', methods=['POST'])
@login_required
@role_required('coordinator')
def endorse(report_id):
    tracking.reserve_sqlite_writer()
    report = _visible(report_id)
    db.session.refresh(report, with_for_update=True)
    try:
        _freeze_endorsed_report(report)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        abort(500, description='Endorsement could not be completed. The draft is unchanged.')
    flash('Report endorsed. Its totals and evidence references are frozen.', 'success')
    return _report_saved(report)


def _freeze_endorsed_report(report):
    if report.status != 'draft':
        abort(409, description='Only a draft report can be endorsed.')
    try:
        reports.validate_endorsement_forms(report)
        corrections = reports.report_corrections(report)
        if corrections:
            raise ValueError(' · '.join(corrections))
    except ValueError as exc:
        abort(409, description=str(exc))
    if report.scope == 'quarterly' and report.quarter:
        try:
            reports.validate_quarterly_results(report)
        except ValueError as exc:
            abort(409, description=str(exc))
    issue = reports.endorsement_issue(report, local_now(), lock=True)
    if issue:
        abort(409, description=issue)
    if report.scope != 'annual':
        for item in report.items:
            if item.activity_id not in reports.excluded_ids(report):
                item.evidence_versions = _linked_evidence(item.activity_id)
    report.calculation_version = reports.CALCULATION_VERSION
    reports.recovery_rows(report).delete(synchronize_session=False)
    report.status = 'endorsed'
    report.endorsed_at = datetime.utcnow()
    report.endorsed_by_id = current_user.id
    report.frozen = reports.build_frozen(report)
    tracking.record_action(report.reference, report.version, 'report_endorsed',
        'Endorsed report version', actor_id=current_user.id)
    notify_directors('Campus report endorsed',
        workflow_message(f'{report.reference} v{report.version} for {report.year} is ready for review.',
                         'report', report.id, report.campus_id),
        'workflow', commit=False)
    if report.supersedes_id:
        prior = db.session.get(HubReport, report.supersedes_id)
        if prior and prior.status in ('draft', 'returned', 'endorsed'):
            prior.status = 'superseded'
            tracking.record_action(prior.reference, prior.version, 'report_superseded',
                'Marked superseded by a corrected version', actor_id=current_user.id)


@reports_bp.route('/<int:report_id>/return', methods=['POST'])
@login_required
@role_required('director')
def return_report(report_id):
    report = HubReport.query.filter_by(id=report_id).with_for_update().first_or_404()
    note = request.form.get('note', '').strip()
    if len(note) < 3 or len(note) > 2000:
        abort(400, description='Enter a return reason of 3 to 2,000 characters.')
    wants_json = request.accept_mimetypes.best == 'application/json'
    def result():
        if wants_json:
            from app.services.director_report_review import describe
            response = jsonify(selected=describe(report, can_return=True), status=report.status)
            response.headers['Cache-Control'] = 'no-store'
            return response
        return redirect(url_for('workspaces.reports', year=report.year, quarter=report.quarter or 0))
    # Retrying a lost response must not append another decision or notification.
    if report.status == 'returned' and report.frozen:
        return result()
    if report.status != 'endorsed' or not report.frozen:
        abort(409, description='Only an endorsed report can be returned.')
    try:
        changed = db.session.execute(db.update(HubReport).where(
            HubReport.id == report.id, HubReport.status == 'endorsed')
            .values(status='returned', return_reason=note))
        if changed.rowcount != 1:
            db.session.rollback()
            db.session.refresh(report)
            if report.status == 'returned':
                return result()
            abort(409, description='This report is no longer awaiting return. Refresh the review.')
        tracking.record_action(report.reference, report.version, 'report_returned',
            'Returned report for correction', reason=note, actor_id=current_user.id, actor_label=current_user.name)
        notify_campus_coordinators(report.campus_id, 'Campus report returned',
            workflow_message(f'{report.reference} v{report.version}: {note}',
                             'report', report.id, report.campus_id), 'workflow', commit=False)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        abort(500, description='Could not confirm the return. Retry to check the saved decision.')
    if not wants_json:
        flash('Report returned with a correction note.', 'success')
    return result()


@reports_bp.route('/<int:report_id>/revise', methods=['POST'])
@login_required
@role_required('coordinator')
def revise(report_id):
    previous = _visible(report_id)
    previous = HubReport.query.filter_by(id=previous.id).with_for_update().one()
    existing = HubReport.query.filter_by(replaces_id=previous.id, status='draft').first()
    if existing:
        return _report_saved(existing)
    if previous.status != 'returned':
        abort(409, description='Only a returned report can be revised.')
    revised = HubReport(reference=previous.reference, version=previous.version + 1,
        scope=previous.scope, title=previous.title, campus_id=previous.campus_id,
        year=previous.year, quarter=previous.quarter, status='draft',
        replaces_id=previous.id, supersedes_id=previous.id,
        activity_ids=previous.activity_ids,
        form_statuses={k: v for k, v in (previous.form_statuses or {}).items() if k in reports.FORM_KINDS},
        expected=previous.expected, actual=previous.actual,
        exclusions=previous.exclusions, beneficiary_basis=previous.beneficiary_basis,
        reporting_deadline_reference=previous.reporting_deadline_reference)
    db.session.add(revised)
    db.session.flush()
    for item in previous.items:
        db.session.add(HubReportItem(report_id=revised.id, activity_id=item.activity_id,
            category=item.category, conducted=item.conducted,
            participated=item.participated,
            evidence_versions={k: v for k, v in (item.evidence_versions or {}).items() if k != 'impact_analysis'},
            category_codes=item.category_codes,
            beneficiary_encounters=item.beneficiary_encounters,
            distinct_person_supported=item.distinct_person_supported))
    tracking.record_action(revised.reference, revised.version, 'report_draft',
        'Created corrected report version', reason=previous.return_reason,
        actor_id=current_user.id)
    db.session.commit()
    flash('New report version created. Earlier versions are retained.', 'success')
    return _report_saved(revised)


@reports_bp.route('/<int:report_id>/ovprei', methods=['POST'])
@login_required
@role_required('director')
def ovprei(report_id):
    abort(410, description='OVPREI submission is handled outside this system.')

@reports_bp.route('/<int:report_id>/receipt', methods=['POST'])
@login_required
@role_required('director')
def receipt(report_id):
    abort(410, description='OVPREI receipt recording is handled outside this system.')

@reports_bp.route('/<int:report_id>/export/<format>')
@login_required
@role_required('director')
def export(report_id, format):
    if format not in ('pdf', 'xlsx'):
        abort(404)
    report = _visible(report_id)
    frozen = report.frozen
    if not frozen:
        abort(409, description='No frozen version is available for this report.')
    stream = reports.export_pdf(frozen) if format == 'pdf' else reports.export_xlsx(frozen)
    reports.record_export(report, format)
    mimetype = ('application/pdf' if format == 'pdf' else
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    return send_file(stream, as_attachment=True,
                     download_name=f'{report.reference}-v{report.version}.{format}',
                     mimetype=mimetype)
