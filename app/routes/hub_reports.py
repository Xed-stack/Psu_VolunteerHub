"""Evidence, quarterly reports, frozen exports and OVPREI recording."""
from datetime import datetime

from flask import (Blueprint, abort, send_file, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_login import current_user, login_required
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from app.models import db
from app.models.event import Event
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


@reports_bp.route('/templates', methods=['GET', 'POST'])
@login_required
@role_required('director')
def templates():
    if request.method == 'POST':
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
    rows = EvidenceTemplate.query.order_by(EvidenceTemplate.kind,
                                           EvidenceTemplate.version.desc()).all()
    urls = {row.id: docs.viewer_url(docs.make_token('template', row),
                                    request.full_path.rstrip('?')) for row in rows}
    return render_template('hub/reports/templates.html',
        templates=rows, template_urls=urls,
        form_kinds=reports.FORM_KINDS, form_labels=reports.FORM_LABELS)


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
    if year < 2000 or year > 9999 or quarter not in (1, 2, 3, 4):
        abort(400, description='Choose a valid year and calendar quarter.')
    events = reports.eligible_activities(_campus_scope(), year, quarter, local_now())
    if not events:
        abort(409, description='No ended, published activities with complete evidence in this quarter.')
    report = HubReport(reference=tracking.next_reference(
        HubReport, f'QR-Q{quarter}', year=year),
        campus_id=_campus_scope(), year=year, quarter=quarter, scope='quarterly',
        title=f'{year} Q{quarter} campus accomplishments',
        activity_ids=[event.id for event in events])
    db.session.add(report)
    db.session.flush()
    for event in events:
        db.session.add(HubReportItem(report_id=report.id, activity_id=event.id,
            category=event.category or 'General',
            evidence_versions={str(kind): dict(document) for kind, document in
                               _linked_evidence(event.id).items()}))
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Generated quarterly draft from eligible activities', actor_id=current_user.id)
    db.session.commit()
    flash('Quarterly draft created. Review its activities and evidence.', 'success')
    return _draft_created(report)


def _draft_created(report):
    if request.accept_mimetypes.best == 'application/json':
        return jsonify(redirect_url=url_for('workspaces.reports', tab='reports', year=report.year,
            quarter=report.quarter or 0, record=report.id))
    return redirect(url_for('hub_reports.detail', report_id=report.id))


@reports_bp.post('/<int:report_id>/include-activities')
@login_required
@role_required('coordinator')
def include_activities(report_id):
    report = _visible(report_id)
    report = HubReport.query.filter_by(id=report.id).with_for_update().one()
    if report.status != 'draft' or report.scope != 'quarterly' or not report.quarter:
        abort(409, description='Activities can only be added to a quarterly draft. Endorsed versions are read-only.')
    ids = set(request.form.getlist('activity_id', type=int))
    existing = set(report.activity_ids or []) | {item.activity_id for item in report.items}
    eligible = {event.id: event for event in reports.eligible_activities(
        report.campus_id, report.year, report.quarter, local_now())}
    if not ids or not ids.issubset(eligible):
        abort(409, description='Select ended, published activities from this campus and quarter with complete attendance and evidence.')
    additions = ids - existing
    for identity in sorted(additions):
        event = eligible[identity]
        db.session.add(HubReportItem(report_id=report.id, activity_id=identity,
            category=event.category or 'General', evidence_versions=_linked_evidence(identity)))
    report.activity_ids = sorted(existing | additions)
    if additions:
        tracking.record_action(report.reference, report.version, 'report_draft',
            f'Included {len(additions)} ready activities in quarterly draft', actor_id=current_user.id)
    db.session.commit()
    destination = url_for('workspaces.reports', tab='reports', year=report.year,
        quarter=report.quarter, record=report.id, rtab='activities')
    if request.accept_mimetypes.best == 'application/json':
        return jsonify(redirect_url=destination)
    return redirect(destination)


def _linked_evidence(event_id):
    """Map evidence kind to its stored descriptor from activity uploads."""
    from app.models.event import Milestone
    result = {}
    for row in Milestone.query.filter_by(event_id=event_id).all():
        result[row.category or 'evidence'] = dict(path=row.upload_path, name=row.filename,
                                                   version=1)
    from app.models.simple_hub import ActivityEvidenceDecision
    for decision in ActivityEvidenceDecision.query.filter_by(activity_id=event_id).all():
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
    if not title or not ids:
        abort(400, description='Enter a project title and choose linked activities.')
    events = Event.query.filter(Event.id.in_(ids), Event.campus_id == _campus_scope(),
                                 Event.lifecycle_status == 'approved').all()
    if len(events) != len(set(ids)):
        abort(400, description='Choose listed activities from your campus.')
    report = HubReport(reference=tracking.next_reference(HubReport, 'PJR'),
        campus_id=_campus_scope(), year=year, quarter=None, scope='project', title=title,
        activity_ids=[event.id for event in events])
    db.session.add(report)
    db.session.flush()
    for event in events:
        db.session.add(HubReportItem(report_id=report.id, activity_id=event.id,
            category=event.category or 'General', evidence_versions=_linked_evidence(event.id)))
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Created project report covering linked activities', actor_id=current_user.id)
    db.session.commit()
    flash('Project report created.', 'success')
    return _draft_created(report)


@reports_bp.route('/annual/new', methods=['POST'])
@login_required
@role_required('coordinator')
def annual_new():
    """Annual draft reuses underlying records instead of re-encoding them."""
    title = request.form.get('title', '').strip()[:200]
    year = request.form.get('year', type=int) or local_now().year
    ids = request.form.getlist('source_report_id', type=int)
    sources = reports.current_reports(HubReport.query.filter(
        HubReport.id.in_(ids), HubReport.campus_id == _campus_scope(),
        HubReport.status.in_(('endorsed', 'submitted'))).all())
    if not title or len(sources) != len(set(ids)):
        abort(400, description='Enter a title and choose current endorsed campus reports from your campus.')
    activity_ids = reports.reusable_activity_ids(sources)
    if not activity_ids:
        abort(409, description='The selected reports contain no activities to reuse.')
    report = HubReport(reference=tracking.next_reference(HubReport, 'AR'),
        campus_id=_campus_scope(), year=year, quarter=None, scope='annual', title=title,
        activity_ids=activity_ids)
    db.session.add(report)
    db.session.flush()
    reused = {}
    for source in sources:
        for item in source.items:
            reused.setdefault(item.activity_id, item)
    for activity_id in activity_ids:
        item = reused.get(activity_id)
        db.session.add(HubReportItem(report_id=report.id, activity_id=activity_id,
            category=item.category if item else 'General',
            category_codes=item.category_codes if item else [],
            conducted=item.conducted if item else False,
            participated=item.participated if item else False,
            evidence_versions=item.evidence_versions if item else {},
            beneficiary_encounters=item.beneficiary_encounters if item else None,
            distinct_person_supported=item.distinct_person_supported if item else False))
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
    quarter = int(raw_quarter) if raw_quarter.isdigit() and raw_quarter in ('1', '2', '3', '4') else None
    campus_id = request.form.get('campus_id', type=int) or None
    endorsement = request.form.get('endorsement_due', '').strip()
    submission = request.form.get('submission_due', '').strip()
    if not endorsement and not submission:
        abort(400, description='Supply at least one reporting date.')
    db.session.add(ReportingDeadline(campus_id=campus_id, year=year, quarter=quarter,
        endorsement_due=_date(endorsement, 'the endorsement date') if endorsement else None,
        submission_due=_date(submission, 'the submission date') if submission else None,
        reference=reference))
    db.session.commit()
    flash('Reporting dates recorded with their reference.', 'success')
    if request.accept_mimetypes.best == 'application/json':
        return jsonify(redirect_url=url_for('workspaces.reports', year=year, quarter=quarter or 0,
            campus_id=campus_id))
    return redirect(url_for('hub_reports.index'))


def _serialize_package_write():
    # SQLite ignores FOR UPDATE. Reserve its writer before reading the retry key,
    # so two identical in-flight requests cannot both create a version or audit entry.
    if db.engine.dialect.name == 'sqlite':
        connection = db.session.connection()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql('BEGIN IMMEDIATE')


@reports_bp.route('/consolidate', methods=['POST'])
@login_required
@role_required('director')
def consolidate():
    _serialize_package_write()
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
    ids = request.form.getlist('report_id', type=int)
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
    _serialize_package_write()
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
                           'Endorsed consolidation version', actor_id=current_user.id, actor_label=current_user.name)
    db.session.commit()
    if request.accept_mimetypes.best != 'application/json':
        flash('Consolidation endorsed.', 'success')
    return _package_saved(consolidation)


@reports_bp.route('/consolidation/<int:consolidation_id>/export/<format>')
@login_required
@role_required('director')
def consolidation_export(consolidation_id, format):
    if format not in ('pdf', 'xlsx'):
        abort(404)
    consolidation = db.session.get(ConsolidatedReport, consolidation_id) or abort(404)
    frozen = consolidation.frozen
    if not frozen:
        abort(409, description='No frozen consolidation is available for this version.')
    stream = reports.export_pdf(frozen) if format == 'pdf' else reports.export_xlsx(frozen)
    mimetype = ('application/pdf' if format == 'pdf' else
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    return send_file(stream, as_attachment=True,
                     download_name=f'{consolidation.reference}-v{consolidation.version}.{format}',
                     mimetype=mimetype)


@reports_bp.post('/consolidation/<int:consolidation_id>/workflow')
@login_required
@role_required('director')
def consolidation_workflow(consolidation_id):
    _serialize_package_write()
    package = ConsolidatedReport.query.filter_by(id=consolidation_id).with_for_update().first_or_404()
    from app.services.consolidation_workspace import historical
    if historical(package):
        abort(409, description='Historical packages are read-only. Open the current endorsed version.')
    if package.status != 'endorsed':
        abort(409, description='Endorse the saved package before recording onward submission.')
    frozen = dict(package.frozen or {})
    action = request.form.get('action')
    key = request.form.get('request_key', '').strip()[:100]
    requests = dict(frozen.get('workflow_requests') or {})
    if key and key in requests:
        if requests[key] != dict(action=action, actor_id=current_user.id):
            abort(409, description='This request belongs to a different workflow action.')
        return _package_saved(package)
    if action == 'submission':
        if frozen.get('onward_submission'):
            abort(409, description='Submission is already recorded for this version.')
        reference = request.form.get('submission_reference', '').strip()[:120]
        submitted = _date(request.form.get('submitted_at'), 'the submission date')
        if not reference:
            abort(400, description='Enter the official submission reference.')
        frozen['onward_submission'] = dict(reference=reference, date=submitted.isoformat(),
                                          actor_id=current_user.id)
    elif action == 'receipt':
        if not frozen.get('onward_submission') or frozen.get('package_receipt'):
            abort(409, description='Record submission first. A receipt can only be recorded once.')
        reference = request.form.get('receipt_reference', '').strip()[:120]
        received = _date(request.form.get('received_at'), 'the receipt date')
        if not reference:
            abort(400, description='Enter the official receipt reference.')
        if received < datetime.fromisoformat(frozen['onward_submission']['date']):
            abort(400, description='Receipt date cannot precede submission date.')
        document = None
        upload = request.files.get('receipt_document')
        if upload and upload.filename:
            try:
                document, _ = save_document(upload)
            except ValueError as exc:
                abort(400, description=str(exc))
        frozen['package_receipt'] = dict(reference=reference, date=received.isoformat(),
                                        document=document, actor_id=current_user.id)
    elif action in ('review', 'correction', 'receipt_evidence'):
        receipt = dict(frozen.get('package_receipt') or {})
        if not receipt:
            abort(409, description='Record a receipt before reviewing its evidence.')
        if action == 'receipt_evidence':
            try:
                receipt['document'], _ = save_document(request.files.get('receipt_document'))
            except ValueError as exc:
                abort(400, description=str(exc))
            receipt.pop('reviewed_at', None)
            receipt.pop('reviewed_by', None)
            receipt.pop('correction_reason', None)
        elif action == 'correction':
            reason = request.form.get('reason', '').strip()[:1000]
            if not reason:
                abort(400, description='Explain what needs correction.')
            receipt['correction_reason'] = reason
            receipt.pop('reviewed_at', None)
            receipt.pop('reviewed_by', None)
        else:
            try:
                docs.resolve(docs.make_token('consolidation_receipt', package))
            except docs.DocumentProblem as exc:
                abort(exc.status, description=exc.message)
            receipt['reviewed_at'] = datetime.utcnow().isoformat()
            receipt['reviewed_by'] = current_user.id
            receipt.pop('correction_reason', None)
        frozen['package_receipt'] = receipt
    else:
        abort(400, description='Choose a valid package workflow action.')
    if key:
        requests[key] = dict(action=action, actor_id=current_user.id)
        frozen['workflow_requests'] = requests
    package.frozen = frozen
    tracking.record_action(package.reference, package.version, 'report_submitted',
                           f'Recorded consolidation {action}', actor_id=current_user.id, actor_label=current_user.name)
    db.session.commit()
    if request.accept_mimetypes.best != 'application/json':
        flash(f'Package {action} recorded.', 'success')
    return _package_saved(package)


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


@reports_bp.route('/<int:report_id>/forms', methods=['POST'])
@login_required
@role_required('coordinator')
def save_forms(report_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    statuses = {}
    for kind in reports.FORM_KINDS:
        value = request.form.get(f'forms.{kind}.status')
        if not value:
            continue
        item = dict(status=value, reason=request.form.get(f'forms.{kind}.reason', '').strip())
        upload = request.files.get(f'forms.{kind}.document')
        if upload and upload.filename:
            try:
                item['document'], _ = save_document(upload)
            except ValueError as exc:
                abort(400, description=str(exc))
        elif (report.form_statuses or {}).get(kind, {}).get('document'):
            item['document'] = report.form_statuses[kind]['document']
        statuses[kind] = item
    try:
        report.form_statuses = reports.validate_form_statuses(statuses, require_reason=True)
    except ValueError as exc:
        abort(400, description=str(exc))
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Recorded form applicability and reasons', actor_id=current_user.id)
    db.session.commit()
    flash('Form decisions saved. Required forms are not inferred from the template list.', 'success')
    return _report_saved(report)


@reports_bp.route('/<int:report_id>/results', methods=['POST'])
@login_required
@role_required('coordinator')
def save_results(report_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    expected = {key: request.form.get('expected.' + key, '').strip()[:2000]
                for key in ('beneficiaries', 'beneficiary_groups', 'volunteers', 'services',
                            'outcomes')}
    actual = {key: request.form.get('actual.' + key, '').strip()[:2000]
              for key in ('beneficiaries', 'beneficiary_groups', 'reported_volunteers',
                          'services', 'outcomes', 'challenges', 'recommendations',
                          'survey_summary', 'documented_hours')}
    report.expected = expected
    report.actual = actual
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Recorded expected and actual results separately', actor_id=current_user.id)
    db.session.commit()
    flash('Results saved. Reported volunteers are separate from attendance evidence.', 'success')
    return _report_saved(report)


@reports_bp.route('/<int:report_id>/items/<int:item_id>', methods=['POST'])
@login_required
@role_required('coordinator')
def save_item(report_id, item_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    item = db.session.get(HubReportItem, item_id) or abort(404)
    if item.report_id != report.id:
        abort(404)
    item.category = request.form.get('category', '').strip()[:50] or item.category
    item.conducted = bool(request.form.get('conducted'))
    item.participated = bool(request.form.get('participated'))
    codes = [code for code in dict.fromkeys(request.form.getlist(f'item.{item.id}.codes'))
             if code in categories.LABELS]
    categories.set_categories(item.activity_id, codes)
    item.category_codes = [dict(group=code.split('-', 1)[0], code=code,
                                label=categories.LABELS[code]) for code in codes]
    raw_count = request.form.get(f'item.{item.id}.beneficiary_encounters', '').strip()
    if raw_count:
        if not raw_count.isdigit():
            abort(400, description='Enter a whole number for beneficiary encounters.')
        item.beneficiary_encounters = int(raw_count)
    else:
        item.beneficiary_encounters = None
    item.distinct_person_supported = bool(request.form.get(f'item.{item.id}.distinct_person'))
    basis = request.form.get('beneficiary_basis', '').strip()[:2000]
    if basis:
        report.beneficiary_basis = basis
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Updated classification, indicator codes and beneficiary basis', actor_id=current_user.id)
    db.session.commit()
    return _report_saved(report)


@reports_bp.route('/<int:report_id>/exclusions', methods=['POST'])
@login_required
@role_required('coordinator')
def exclusions(report_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be edited.')
    entries = [dict(activity_id=raw_id,
                    reason=request.form.get(f'exclusion.reason.{raw_id}', ''))
               for raw_id in request.form.getlist('exclusion.activity_id')]
    try:
        report.exclusions = reports.build_exclusions(report, entries)
    except ValueError as exc:
        abort(400, description=str(exc))
    tracking.record_action(report.reference, report.version, 'report_draft',
        'Recorded excluded activities with reasons', actor_id=current_user.id)
    db.session.commit()
    flash('Exclusions saved with reasons. Excluded activities are left out of totals.', 'success')
    return _report_saved(report)


@reports_bp.route('/<int:report_id>/endorse', methods=['POST'])
@login_required
@role_required('coordinator')
def endorse(report_id):
    report = _visible(report_id)
    if report.status != 'draft':
        abort(409, description='Only a draft report can be endorsed.')
    try:
        reports.validate_form_statuses(report.form_statuses or {})
    except ValueError as exc:
        abort(409, description=str(exc))
    if report.scope == 'quarterly' and report.quarter:
        try:
            reports.validate_quarterly_results(report)
        except ValueError as exc:
            abort(409, description=str(exc))
        included = {item.activity_id for item in report.items
                    if item.activity_id not in reports.excluded_ids(report)}
        eligible = {event.id for event in reports.eligible_activities(
            report.campus_id, report.year, report.quarter, local_now())}
        if not included or not included.issubset(eligible):
            abort(409, description='Review included activities: each must be ended, published, and have complete attendance and evidence before endorsement.')
    try:
        report.calculation_version = reports.CALCULATION_VERSION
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
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        abort(500, description='Endorsement could not be completed. The draft is unchanged.')
    flash('Report endorsed. Its totals and evidence references are frozen.', 'success')
    return _report_saved(report)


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
        activity_ids=previous.activity_ids, form_statuses=previous.form_statuses,
        expected=previous.expected, actual=previous.actual,
        exclusions=previous.exclusions, beneficiary_basis=previous.beneficiary_basis,
        reporting_deadline_reference=previous.reporting_deadline_reference)
    db.session.add(revised)
    db.session.flush()
    for item in previous.items:
        db.session.add(HubReportItem(report_id=revised.id, activity_id=item.activity_id,
            category=item.category, conducted=item.conducted,
            participated=item.participated, evidence_versions=item.evidence_versions,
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
    report = _visible(report_id)
    if report.status not in ('endorsed', 'submitted'):
        abort(409, description='Record onward submission for an endorsed report.')
    reference = request.form.get('submission_reference', '').strip()
    raw_date = request.form.get('submitted_at', '')
    if not reference or not raw_date:
        abort(400, description='Enter a submission reference and date.')
    report.ovprei_submitted_at = _date(raw_date, 'the submission date')
    report.ovprei_reference = reference[:120]
    report.status = 'submitted'
    tracking.record_action(report.reference, report.version, 'report_submitted',
        'Recorded onward submission to OVPREI', reason=reference, actor_id=current_user.id)
    db.session.commit()
    flash('OVPREI submission recorded. Record the receipt separately when it arrives.', 'success')
    return redirect(url_for('hub_reports.detail', report_id=report.id))


@reports_bp.route('/<int:report_id>/receipt', methods=['POST'])
@login_required
@role_required('director')
def receipt(report_id):
    report = _visible(report_id)
    if report.status != 'submitted' or not report.ovprei_reference:
        abort(409, description='Record the receipt only after an OVPREI submission exists.')
    reference = request.form.get('receipt_reference', '').strip()
    raw_date = request.form.get('received_at', '')
    if not reference or not raw_date:
        abort(400, description='Enter a receipt reference and date.')
    document = None
    upload = request.files.get('receipt_document')
    if upload and upload.filename:
        try:
            document, _ = save_document(upload)
        except ValueError as exc:
            abort(400, description=str(exc))
    db.session.add(reports.record_receipt(report, reference,
        _date(raw_date, 'the receipt date'), document))
    tracking.record_action(report.reference, report.version, 'report_submitted',
        'Recorded OVPREI receipt', reason=reference, actor_id=current_user.id)
    db.session.commit()
    flash('OVPREI receipt recorded separately from the submission.', 'success')
    return redirect(url_for('hub_reports.detail', report_id=report.id))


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
