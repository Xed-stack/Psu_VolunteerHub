from datetime import date, datetime

from flask import Blueprint, jsonify, request, url_for
from flask_login import current_user

from app.models import db
from app.models.event import Campus, Event, SdgGoal
from app.models.simple_hub import ConsolidatedReport, HubReport, HubReportItem, OvpreiReceipt
from app.services import hub_analytics, hub_reports
from app.services import hub_tracking
from app.services import coordinator_reports
from app.services.activity_workflow import attendance_close, attendance_open, local_now

api_v1_reports_bp = Blueprint('api_v1_reports', __name__, url_prefix='/api/v1')


@api_v1_reports_bp.post('/workspaces/consolidation-preview')
def consolidation_preview():
    if not current_user.is_authenticated:
        return _error('Sign in to preview a consolidation.', 401)
    if current_user.role != 'director':
        return _error('Only the Director can preview a consolidation.', 403)
    year = request.form.get('year', type=int)
    quarter = request.form.get('quarter', type=int)
    raw_ids = request.form.getlist('report_id')
    ids = set(request.form.getlist('report_id', type=int))
    if (not year or not 2000 <= year <= 9998 or quarter not in range(5)
            or not ids or len(ids) != len(raw_ids)):
        return _error('Choose a valid period and source reports.', 400)
    rows = HubReport.query.filter(HubReport.id.in_(ids)).all()
    if len(rows) != len(ids):
        return _error('Refresh the list and select current reports.', 400)
    try:
        snapshot, overlaps, _ = hub_reports.consolidation_snapshot(rows, year, quarter or None)
    except ValueError as exc:
        return _error(str(exc), 400)
    response = jsonify(overlaps=overlaps, excluded_count=len(snapshot['exclusions']),
                       **{key: snapshot[key] for key in ('overall_count', 'attendance_verified',
                           'beneficiary_encounters', 'reported_volunteers')})
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_reports_bp.get('/workspaces/report-review')
def report_review():
    if not current_user.is_authenticated:
        return _error('Sign in to review campus reports.', 401)
    if current_user.role not in ('director', 'admin'):
        return _error('Campus report review is available to the Director.', 403)
    try:
        year = int(request.args.get('year') or local_now().year)
        quarter = int(request.args.get('quarter') or 0)
        campus_id = int(request.args['campus_id']) if request.args.get('campus_id') else None
        record = int(request.args['record']) if request.args.get('record') else None
    except (ValueError, TypeError):
        return _error('Choose a valid report and reporting period.', 400)
    if not 2000 <= year <= 9998 or quarter not in range(5) or (record is not None and record < 1):
        return _error('Choose a valid report and reporting period.', 400)
    if campus_id is not None and db.session.get(Campus, campus_id) is None:
        return _error('Choose a listed campus.', 400)
    from app.services import director_report_review as review
    queue = review.queue(year, quarter, campus_id)
    selected = None
    if record:
        report = db.session.get(HubReport, record)
        # A returned frozen version stays readable here, never a campus-private draft.
        if not report or report.status not in ('endorsed', 'submitted', 'superseded', 'returned') or not report.frozen:
            return _error('Frozen report version not found.', 404)
        if campus_id and report.campus_id != campus_id:
            return _error('Report version not found for this campus.', 404)
        selected = review.describe(report, can_return=current_user.role == 'director')
    elif queue:
        selected = review.describe(db.session.get(HubReport, queue[0]['id']), can_return=current_user.role == 'director')
    analytics_url = (url_for('workspaces.reports', tab='analytics', year=selected['year'],
                     quarter=selected['quarter'] or 0, campus_id=campus_id) if selected else None)
    if selected and selected['scope'] == 'quarterly' and selected['quarter']:
        campuses = Campus.query.order_by(Campus.name).all()
        received = _reporting_campuses(selected['year'], selected['quarter'])
        missing = [row.name for row in campuses if row.id not in received]
        selected['coverage'] = dict(total=len(campuses), received=len(campuses) - len(missing),
                                    missing=missing)
    response = jsonify(selected=selected, queue=queue, year=year, quarter=quarter, reviewer_id=current_user.id,
                       campus_id=campus_id, analytics_url=analytics_url)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Vary'] = 'Cookie'
    return response


def _reporting_campuses(year, quarter):
    query = HubReport.query.filter(HubReport.status.in_(('endorsed', 'submitted')), HubReport.year == year)
    if quarter:
        query = query.filter(HubReport.quarter == quarter)
    return {row[0] for row in query.with_entities(HubReport.campus_id).distinct()}


def _error(message, status):
    response = jsonify(error=message,
        sign_in_url=url_for('auth.login') if status == 401 else None)
    response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_reports_bp.get('/workspaces/reports')
def workspace_reports():
    if not current_user.is_authenticated:
        return _error('Sign in to view this workspace.', 401)
    if current_user.role not in ('coordinator', 'director', 'admin'):
        return _error('This workspace is not available for this account.', 403)
    if current_user.role == 'coordinator' and request.args.get('consolidation_id'):
        return _error('Consolidation is not available for this account.', 403)

    now = local_now()
    try:
        year = int(request.args.get('year') or now.year)
        quarter = int(request.args.get('quarter') or 0)
    except (TypeError, ValueError):
        return _error('Choose a valid reporting period.', 400)
    if not 2000 <= year <= 9998 or quarter not in (0, 1, 2, 3, 4):
        return _error('Choose a valid reporting period.', 400)

    campus_id = current_user.campus_id if current_user.role == 'coordinator' else None
    if current_user.role == 'coordinator' and not campus_id:
        return _error('Your account is not assigned to a campus.', 403)
    campus_name = (Campus.query.filter_by(id=campus_id).with_entities(Campus.name).scalar()
                   if campus_id is not None else None)
    if current_user.role != 'coordinator' and request.args.get('campus_id'):
        try:
            campus_id = int(request.args['campus_id'])
        except (TypeError, ValueError):
            return _error('Choose a valid campus.', 400)
        if not Campus.query.filter_by(id=campus_id).with_entities(Campus.id).scalar():
            return _error('Choose a valid campus.', 400)

    query = HubReport.query.filter_by(year=year)
    if quarter:
        query = query.filter_by(quarter=quarter)
    if campus_id is not None:
        query = query.filter_by(campus_id=campus_id)
    if current_user.role != 'coordinator':
        # Director and admin may see released versions only; drafts stay campus-private.
        query = query.filter(HubReport.status.in_(('endorsed', 'submitted', 'superseded')))
    selected = None
    if request.args.get('record'):
        report_id = request.args.get('record', type=int)
        if not report_id or report_id < 1:
            return _error('Choose a valid report version.', 400)
        selection_query = HubReport.query
        if campus_id is not None:
            selection_query = selection_query.filter_by(campus_id=campus_id)
        if current_user.role != 'coordinator':
            selection_query = selection_query.filter(HubReport.status.in_(('endorsed', 'submitted', 'superseded')))
        selected = selection_query.filter_by(id=report_id).first()
        if selected is None:
            return _error('Report version not found in this workspace.', 404)
    reports = query.order_by(HubReport.id.desc()).limit(200).all()

    campus_names = {row.id: row.name for row in Campus.query.all()}
    def report_row(row):
        excluded = [int(entry['activity_id']) for entry in row.exclusions or []]
        item_count = HubReportItem.query.filter_by(report_id=row.id).filter(
            HubReportItem.activity_id.notin_(excluded)).count()
        return dict(
            id=row.id, reference=row.reference, version=row.version, title=row.title,
            campus=campus_names.get(row.campus_id, 'Unassigned'), scope=row.scope,
            year=row.year, quarter=row.quarter, status=row.status.replace('_', ' ').title(),
            saved_on=row.created_at.isoformat() if row.created_at else None,
            endorsed_on=row.endorsed_at.isoformat() if row.endorsed_at else None,
            submitted_on=row.ovprei_submitted_at.isoformat() if row.ovprei_submitted_at else None,
            receipt_recorded=bool(row.ovprei_receipt_reference),
            item_count=(row.frozen or {}).get('overall_count', item_count), exclusion_count=len(row.exclusions or []),
            **coordinator_reports.relations(row),
            revise_url=url_for('hub_reports.revise', report_id=row.id) if current_user.role == 'coordinator' and row.status == 'returned' else None,
            url=url_for('workspaces.reports', tab='reports', year=year, quarter=quarter,
                campus_id=campus_id or '', record=row.id),
            selection_url=url_for('workspaces.reports', tab='reports', year=year,
                quarter=quarter, campus_id=campus_id or '', record=row.id, view='react'))

    requirements = {}

    def requirement(event):
        if event.id not in requirements:
            missing = len(hub_reports.attendance_gaps(event.id, now))
            gaps = hub_reports.evidence_gaps(event.id)
            params = dict(year=event.date.year, record=event.id, view='react')
            requirements[event.id] = dict(
                id=event.id, title=event.title, quarter=hub_reports.quarter_for(event.date),
                missing=missing, evidence=gaps, locked=not event.end_date or attendance_close(event) <= now,
                attendance_url=url_for('workspaces.activities', detail='attendance', **params),
                evidence_url=url_for('workspaces.activities', detail='documents', **params)
            ) if missing or gaps else None
        return requirements[event.id]

    selected_row = report_row(selected) if selected is not None else None
    if selected_row is not None:
        saved = selected.frozen or {}
        selected_row['results'] = {
            key: saved.get(key) for key in (
                'overall_count', 'beneficiary_encounters', 'attendance_verified', 'reported_volunteers')
        } if saved else None
        selected_row['export_urls'] = {
            key: url_for('hub_reports.export', report_id=selected.id, format=key)
            for key in ('pdf', 'xlsx')
        } if current_user.role == 'director' and saved else {}
        editable = current_user.role == 'coordinator' and selected.status == 'draft'
        items = HubReportItem.query.filter_by(report_id=selected.id).order_by(HubReportItem.id).all()
        excluded_ids = {int(row['activity_id']) for row in selected.exclusions or []}
        included_items = [item for item in items if item.activity_id not in excluded_ids]
        candidates = (hub_reports.eligible_activities(selected.campus_id, selected.year, selected.quarter, now)
                      if editable and selected.scope == 'quarterly' and selected.quarter else [])
        existing_ids = {item.activity_id for item in items}
        snapshot_items = {item.get('activity_id'): item for item in saved.get('activities', [])}
        from app.services import hub_categories
        from app.routes.hub_reports import _form_urls
        receipt = OvpreiReceipt.query.filter_by(submission_id=selected.id).first()
        selected_row['readiness_checks'] = coordinator_reports.readiness(selected) if editable else []
        if editable:
            selected_row['draft_url'] = url_for('hub_reports.save_draft', report_id=selected.id)
            selected_row['draft_revision'] = hub_reports.draft_revision(selected)
            selected_row['draft_owner'] = current_user.id
            selected_row['recovery_url'] = url_for('hub_reports.save_recovery', report_id=selected.id)
            selected_row['recovery'] = hub_reports.recovery_state(
                selected, current_user.id, selected_row['draft_revision'])
            files, expected, present, suggestions = hub_reports.draft_inputs(selected)
            selected_row['terminal_report_suggestion'] = (selected.form_statuses or {}).get(
                'terminal_report', {}).get('suggested_source_id')
            selected_row['terminal_attachment_source'] = (selected.form_statuses or {}).get(
                'terminal_report', {}).get('source_id')
            snapshot = hub_reports.build_frozen(selected)
            selected_row['preview'] = {key: snapshot[key] for key in (
                'overall_count', 'conducted_count', 'participated_count', 'attendance_verified',
                'reported_volunteers', 'beneficiary_encounters')}
            selected_row['requirements'] = [gap for item in included_items
                if item.event and (gap := requirement(item.event))]
            closes = [attendance_close(item.event) for item in included_items
                      if item.event and attendance_open(item.event, now)]
            if closes:
                selected_row['attendance_lock_ms'] = int((max(closes) - now).total_seconds() * 1000) + 1
            selected_row.update(expected_defaults=expected, recorded_present=present,
                reuse_options={kind: [dict(id=key, label=file['label']) for key, file in options.items()]
                               for kind, options in files.items()})
            if selected.scope == 'quarterly':
                selected_row.update(suggestions)
                actual = selected.actual or {}
                if not str(actual.get('reported_volunteers') or '').strip():
                    selected_row['reported_volunteer_suggestion'] = hub_reports.reported_volunteer_suggestion(selected, now)
                unfilled = {key for key in hub_reports.TERMINAL_ACTUAL_LABELS.values()
                            if actual.get(key) is None or not str(actual[key]).strip()}
                if 'recommendations' in actual:
                    unfilled.discard('recommendations')
                parsed = {}
                selected_row['terminal_items'] = hub_reports.terminal_item_suggestions(selected, files, parsed)
                previous = db.session.get(HubReport, selected.replaces_id) if selected.replaces_id else None
                terminal = hub_reports.terminal_actual_suggestion(selected, files, parsed) if unfilled or previous else None
                reviews = {}
                supporting = hub_reports.supporting_suggestions(
                    selected, files, include_saved=bool(previous), reviews=reviews)
                conflicts = {}
                if terminal:
                    reviews[terminal['source_id']] = dict(values=terminal['values'])
                    for key, value in terminal['values'].items():
                        other = supporting.get(key)
                        if other and str(other['value']).strip().casefold() != str(value).strip().casefold():
                            conflicts[key] = [
                                dict(kind='terminal_report', value=value, source_id=terminal['source_id'],
                                     label=terminal['label'], source_field=f'terminal_actual_source.{key}'),
                                dict(other, source_field=f'evidence_source.{key}'),
                            ]
                if conflicts:
                    selected_row['evidence_conflicts'] = conflicts
                for choices in files.values():
                    for source_id, source in choices.items():
                        if source_id.startswith('milestone-'):
                            reviews.setdefault(source_id, {}).update(
                                url=url_for('coordinator.download_milestone',
                                            milestone_id=int(source_id.split('-')[1]), inline=1),
                                pdf=source['name'].lower().endswith('.pdf'))
                selected_row['form_reviews'] = reviews
                if previous and previous.campus_id == selected.campus_id:
                    original = (previous.frozen or {}).get('actual') or previous.actual or {}
                    options = {key: dict(value=row['value'], label=row['label'], source_id=row['source_id'],
                                         source_field=f'evidence_source.{key}') for key, row in supporting.items()}
                    for key, value in (terminal or {}).get('values', {}).items():
                        if key in options and str(options[key]['value']) != str(value):
                            options.pop(key)
                        else:
                            options[key] = dict(value=value, label=terminal['label'], source_id=terminal['source_id'],
                                                source_field=f'terminal_actual_source.{key}')
                    selected_row['correction'] = dict(original=original, options=options)
                supporting = {key: row for key, row in supporting.items()
                              if actual.get(key) is None or not str(actual[key]).strip()}
                if terminal:
                    values = {key: value for key, value in terminal['values'].items()
                              if key in unfilled and key not in conflicts}
                    for key in conflicts:
                        supporting.pop(key, None)
                    for key in values:
                        supporting.pop(key, None)
                    if values:
                        selected_row['terminal_actual_suggestion'] = dict(terminal, values=values)
                if 'reported_volunteers' in supporting:
                    selected_row.pop('reported_volunteer_suggestion', None)
                selected_row['supporting_suggestions'] = supporting
                if not selected.replaces_id:
                    base = str(actual.get('recommendations') or '')
                    if 'recommendations' not in actual:
                        base = (terminal or {}).get('values', {}).get('recommendations', '')
                    follow_up = hub_reports.impact_suggestion(selected, base)
                    if follow_up:
                        selected_row['impact_suggestion'] = dict(follow_up,
                            automatic='recommendations' not in actual and bool(follow_up['value']))
        selected_row.update(
            expected=selected.expected or {}, actual=selected.actual or {},
            form_statuses={kind: {key: value[key] for key in ('status', 'reason') if key in value}
                           for kind, value in (selected.form_statuses or {}).items() if isinstance(value, dict)},
            form_kinds=list(hub_reports.FORM_KINDS), form_labels=hub_reports.FORM_LABELS,
            form_urls=_form_urls(selected, url_for('workspaces.reports', year=selected.year,
                quarter=selected.quarter or 0, record=selected.id)),
            eligible_activities=[dict(id=event.id, title=event.title,
                reference=hub_tracking.reference_for_activity(event.id)) for event in candidates if event.id not in existing_ids],
            include_url=(url_for('hub_reports.include_activities', report_id=selected.id)
                if editable and selected.scope == 'quarterly' and selected.quarter else None),
            evidence_complete=(all(not hub_reports.evidence_gaps(item.activity_id) for item in included_items)
                if editable and included_items else saved.get('evidence_complete')),
            endorsed_by=(next((entry.actor_label for entry in hub_tracking.timeline(selected.reference)
                if entry.version == selected.version and entry.action == 'report_endorsed'), None)),
            frozen={key: saved[key] for key in ('overall_count', 'attendance_verified', 'beneficiary_encounters')
                    if key in saved},
            exclusions=selected.exclusions or [],
            items=[dict(id=item.id, activity_id=item.activity_id,
                reference=snapshot_items.get(item.activity_id, {}).get('reference') or hub_tracking.reference_for_activity(item.activity_id),
                title=snapshot_items.get(item.activity_id, {}).get('title') or (item.event.title if item.event else 'Activity unavailable'),
                impact_review_date=(hub_reports.impact_review_date(item.event)
                    if editable and item.event and item.activity_id not in excluded_ids else None),
                unit=(item.event.conducting_department if editable and item.event else
                      snapshot_items.get(item.activity_id, {}).get('unit')),
                readiness_note=('Attendance incomplete' if hub_reports.attendance_gaps(item.activity_id, now) else
                    '; '.join(hub_reports.evidence_gaps(item.activity_id)) or 'Applicable activity requirements satisfied') if editable else None,
                evidence_versions={kind: {k: doc[k] for k in ('name', 'version') if k in doc}
                    for kind, doc in snapshot_items.get(item.activity_id, {}).get(
                        'evidence_versions', item.evidence_versions or {}).items() if isinstance(doc, dict)},
                activity_url=url_for('workspaces.activities', year=item.event.date.year if item.event else selected.year, record=item.activity_id, detail=('attendance' if editable and hub_reports.attendance_gaps(item.activity_id, now) else 'documents'), view='react'),
                category=item.category, conducted=item.conducted,
                participated=item.participated,
                beneficiary_encounters=item.beneficiary_encounters,
                distinct_person_supported=item.distinct_person_supported,
                category_codes=[hub_reports._code_parts(entry)[1] for entry in item.category_codes or []],
                save_url=url_for('hub_reports.save_item', report_id=selected.id, item_id=item.id))
                for item in items],
            category_groups=[dict(code=group, label=label,
                items=[dict(code=code, label=name) for code, name in choices])
                for group, (label, choices) in hub_categories.GROUPS.items()],
            timeline=[dict(id=entry.id, action=entry.action, actor=entry.actor_label,
                recorded_at=entry.created_at.isoformat() if entry.created_at else None)
                for entry in hub_tracking.timeline(selected.reference) if entry.version == selected.version],
            receipt=(dict(reference=receipt.reference, received_at=receipt.received_at.isoformat())
                if receipt else None),
            actions=dict(
                forms=url_for('hub_reports.save_forms', report_id=selected.id) if editable else None,
                results=url_for('hub_reports.save_results', report_id=selected.id) if editable else None,
                exclusions=url_for('hub_reports.exclusions', report_id=selected.id) if editable else None,
                endorse=url_for('hub_reports.endorse', report_id=selected.id) if editable else None,
                return_report=(url_for('hub_reports.return_report', report_id=selected.id)
                    if current_user.role == 'director' and selected.status == 'endorsed' else None),
                ovprei=None,
                receipt=None,
                revise=(url_for('hub_reports.revise', report_id=selected.id)
                    if current_user.role == 'coordinator' and selected.status == 'returned' else None)))

    consolidations = []
    consolidation_candidates = []
    selected_consolidation = None
    if current_user.role in ('director', 'admin'):
        versions = ConsolidatedReport.query.filter_by(year=year)
        if quarter:
            versions = versions.filter_by(quarter=quarter)
        for row in versions.order_by(ConsolidatedReport.id.desc()).limit(100):
            consolidations.append(dict(
                id=row.id, reference=row.reference, version=row.version,
                year=row.year, quarter=row.quarter,
                status='Endorsed Version' if row.status == 'endorsed' else 'Saved Consolidation Version',
                saved_on=row.created_at.isoformat() if row.created_at else None,
                url=url_for('hub_reports.consolidation_detail', consolidation_id=row.id)))
        current_versions = hub_reports.current_reports(HubReport.query.filter(
            HubReport.status.in_(('endorsed', 'submitted'))).all())
        consolidation_candidates = [dict(id=row.id, reference=row.reference, version=row.version,
            title=row.title, campus=campus_names.get(row.campus_id, 'Unassigned'),
            quarter=row.quarter, scope=row.scope, status=row.status.replace('_', ' ').title(),
            selected=(row.quarter == quarter if quarter else True))
            for row in current_versions if row.year == year and
                (not quarter or row.quarter in (quarter, None))]
        consolidation_id = request.args.get('consolidation_id', type=int)
        if request.args.get('consolidation_id') and not consolidation_id:
            return _error('Choose a valid consolidation version.', 400)
        if consolidation_id:
            consolidation = ConsolidatedReport.query.filter_by(id=consolidation_id).first()
            if consolidation is None:
                return _error('Consolidation version not found.', 404)
            saved_package = dict(consolidation.frozen or {})
            receipt = dict(saved_package.get('package_receipt') or {})
            document = receipt.pop('document', None)
            if receipt:
                saved_package['package_receipt'] = receipt
            receipt_urls = None
            if document:
                from app.services import hub_documents as docs
                token = docs.make_token('consolidation_receipt', consolidation)
                receipt_urls = dict(name=document.get('name', 'Receipt evidence'),
                    file=url_for('hub.document_file', token=token),
                    view=docs.viewer_url(token),
                    download=url_for('hub.document_download', token=token))
            source_rows = []
            for source in saved_package.get('sources') or []:
                row = HubReport.query.filter_by(reference=source.get('reference'),
                    version=source.get('version')).filter(
                        HubReport.status.in_(('endorsed', 'submitted', 'superseded', 'returned'))).first()
                source_rows.append(dict(reference=source.get('reference'), version=source.get('version'),
                    campus=source.get('campus') or ((row.frozen or {}).get('campus') if row else None) or campus_names.get(source.get('campus_id'), 'Unassigned'),
                    campus_id=source.get('campus_id'), period=source.get('period'),
                    activity_count=source.get('activity_count', (row.frozen or {}).get('overall_count') if row else None),
                    url=(url_for('workspaces.reports', tab='reports', year=row.year,
                        quarter=row.quarter or 0, record=row.id) if row else None)))
            selected_consolidation = dict(id=consolidation.id,
                reference=consolidation.reference, version=consolidation.version,
                year=consolidation.year, quarter=consolidation.quarter,
                status=consolidation.status, frozen=saved_package, sources=source_rows,
                receipt_urls=receipt_urls,
                workflow_url=None,
                endorse_url=(url_for('hub_reports.consolidation_endorse',
                    consolidation_id=consolidation.id) if current_user.role == 'director' and
                    consolidation.status == 'draft' and consolidation.frozen else None),
                pdf_url=(url_for('hub_reports.consolidation_export',
                    consolidation_id=consolidation.id, format='pdf') if current_user.role == 'director' else None),
                xlsx_url=(url_for('hub_reports.consolidation_export',
                    consolidation_id=consolidation.id, format='xlsx') if current_user.role == 'director' else None),
                zip_url=(url_for('hub_reports.consolidation_export',
                    consolidation_id=consolidation.id, format='zip') if current_user.role == 'director' else None),
                csv_url=(url_for('hub_reports.consolidation_export',
                    consolidation_id=consolidation.id, format='csv') if current_user.role == 'director' else None))

    consolidation_ui = None
    if current_user.role in ('director', 'admin'):
        from app.services import consolidation_workspace
        current_package = (db.session.get(ConsolidatedReport, request.args.get('consolidation_id', type=int))
                           if request.args.get('consolidation_id') else None)
        package_year = current_package.year if current_package else year
        package_quarter = (current_package.quarter or 0) if current_package else quarter
        consolidation_ui = consolidation_workspace.metadata(package_year, package_quarter, current_package,
            consolidation_workspace.candidate_rows(package_year, package_quarter, campus_names))
        consolidation_ui.update(year=package_year, quarter=package_quarter)
        if selected_consolidation and consolidation_ui['historical']:
            selected_consolidation['endorse_url'] = None
            selected_consolidation['workflow_url'] = None
    deadline = hub_reports.deadline_for(campus_id, year, quarter or None)
    due = deadline.get('endorsement_due') or deadline.get('submission_due')
    if isinstance(due, datetime):
        due = due.date()
    deadline['overdue'] = bool(due and due < now.date())
    if selected_row is not None:
        selected_row['deadline'] = (hub_reports.deadline_for(selected.campus_id, selected.year, selected.quarter)
            if selected.scope != 'project' else dict(configured=False, label='No project deadline configured', reference=None))
    directory_query = HubReport.query
    if campus_id is not None:
        directory_query = directory_query.filter_by(campus_id=campus_id)
    if current_user.role != 'coordinator':
        directory_query = directory_query.filter(
            HubReport.status.in_(('endorsed', 'submitted', 'superseded')))
    if current_user.role == 'coordinator':
        directory_query = directory_query.filter_by(year=year)
    directory = [report_row(row) for row in directory_query.order_by(
        HubReport.id.desc()).limit(250).all()]

    annual_progress = None
    history = []
    preparation = None
    if current_user.role == 'coordinator':
        annual_progress = coordinator_reports.progress(campus_id, year)
        history = [report_row(row) for row in HubReport.query.filter_by(
            campus_id=campus_id, year=year, status='superseded').order_by(HubReport.id.desc()).all()]
        ended = hub_reports.ended_activities(campus_id, year, None, now)[::-1]
        activities = [event for event in ended if not requirement(event)]
        reusable = hub_reports.current_reports(HubReport.query.filter_by(
            campus_id=campus_id, year=year).filter(
                HubReport.status.in_(('endorsed', 'submitted'))).order_by(HubReport.id.desc()).all())
        preparation = dict(
            requirements=[requirements[event.id] for event in ended if requirements[event.id]],
            quarterly_url=url_for('hub_reports.quarterly_new'),
            project_url=url_for('hub_reports.project_new'),
            annual_url=url_for('hub_reports.annual_new'),
            activities=[dict(id=row.id, title=row.title) for row in activities],
            reports=[dict(id=row.id, title=row.title, reference=row.reference, version=row.version)
                     for row in reusable if row.scope == 'quarterly'])
    director_directory = None
    if current_user.role in ('director', 'admin'):
        from app.services import director_reports
        director_directory = director_reports.directory(year, quarter, campus_id, campus_names)
    response = jsonify(role=current_user.role, year=year, quarter=quarter, campus_name=campus_name,
        campuses=[dict(id=row.id, name=row.name) for row in Campus.query.order_by(Campus.name).all()]
            if current_user.role in ('director', 'admin') else [],
        campus_id=campus_id, reports=[report_row(row) for row in reports],
        selected=selected_row, consolidations=consolidations,
        consolidation_candidates=consolidation_candidates,
        selected_consolidation=selected_consolidation, consolidation_ui=consolidation_ui,
        consolidate_url=(url_for('workspaces.reports', tab='consolidation', year=year, quarter=quarter)
                         if current_user.role == 'director' else None),
        consolidation_save_url=(url_for('hub_reports.consolidate')
                               if current_user.role == 'director' else None),
        deadline_url=url_for('hub_reports.deadline_new') if current_user.role == 'director' else None,
        templates_url=url_for('hub_reports.templates') if current_user.role in ('coordinator', 'director') else None,
        deadline=deadline, preparation=preparation,
        annual_progress=annual_progress, history=history, directory=directory, director_directory=director_directory,
        analytics_url=url_for('workspaces.reports', tab='analytics', year=year,
                              quarter=quarter, campus_id=campus_id or ''))
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Vary'] = 'Cookie'
    return response


@api_v1_reports_bp.get('/workspaces/analytics')
def workspace_analytics():
    if not current_user.is_authenticated:
        return _error('Sign in to view analytics.', 401)
    if current_user.role not in ('coordinator', 'director', 'admin'):
        return _error('Analytics is not available for this account.', 403)

    now = local_now()
    try:
        year = int(request.args.get('year') or now.year)
        quarter = int(request.args.get('quarter', (now.month - 1) // 3 + 1) or 0)
    except ValueError:
        return _error('Choose a valid reporting period.', 400)
    if not 2000 <= year <= 9998 or quarter not in range(5):
        return _error('Choose a valid reporting period.', 400)
    coordinator = current_user.role == 'coordinator'
    campus = current_user.campus_id
    campuses = [] if coordinator else Campus.query.order_by(Campus.name).all()
    if coordinator and not campus:
        return _error('Your account is not assigned to a campus.', 403)
    if not coordinator:
        campus = request.args.get('campus_id', type=int)
        if request.args.get('campus_id') and campus not in {row.id for row in campuses}:
            return _error('Choose a listed campus.', 400)

    category = request.args.get('category', '').strip()[:50]
    filters = hub_analytics.parse_filters(dict(year=str(year), quarter=str(quarter),
                                               category=category, campus_id=campus))
    if not quarter:
        filters.update(start=date(year, 1, 1), end=date(year, 12, 31))
    live = hub_analytics.live_metrics(filters, campus, include_views=False, include_drafts=coordinator)
    endorsed = hub_analytics.endorsed_metrics(filters, campus)
    annual = dict(filters, quarter=0, category=None, start=date(year, 1, 1), end=date(year, 12, 31))
    annual_endorsed = hub_analytics.endorsed_metrics(annual, campus) if quarter else endorsed
    comparison = hub_analytics.comparison_metrics(annual, campus, live=live, endorsed=annual_endorsed)
    needs = hub_analytics.needs_attention_metrics(filters, campus, live=live, endorsed=endorsed)
    attainment = hub_analytics.commitment_attainment(annual, campus, comparison=comparison)
    trends = hub_analytics.quarterly_trends(annual, campus)
    funnel = hub_analytics.proposal_funnel(filters, campus)

    import statistics
    from datetime import datetime
    from sqlalchemy import extract
    from app.models.simple_hub import (ProposalCall, DepartmentProposal,
                                       ProposalMasterlist, ProposalMasterlistItem)

    call_ids = [row.id for row in ProposalCall.query.filter(
        hub_tracking.call_cycle() == year)]
    proposal_query = DepartmentProposal.query.filter(
        DepartmentProposal.call_id.in_(call_ids or [-1]))
    if campus:
        proposal_query = proposal_query.filter(DepartmentProposal.campus_id == campus)
    proposals = proposal_query.all()
    decisions = [(row.decided_at - row.submitted_at).days for row in proposals
                 if row.decided_at and row.submitted_at]
    confirmed = sum(row.status == 'confirmed' for row in proposals)
    covered = {row.proposal_id for row in ProposalMasterlistItem.query.join(
        ProposalMasterlist).filter(ProposalMasterlist.status == 'confirmed')}
    awaiting = sum(row.status == 'confirmed' and row.id not in covered for row in proposals)

    ended_query = Event.query.filter(
        Event.lifecycle_status == 'approved',
        Event.end_date > Event.date, Event.end_date <= now,
        extract('year', Event.date) == year)
    if campus:
        ended_query = ended_query.filter(Event.campus_id == campus)
    if quarter:
        start = datetime(year, 3 * (quarter - 1) + 1, 1)
        end_month = 3 * quarter + 1
        end = datetime(year + (1 if end_month == 13 else 0),
                       1 if end_month == 13 else end_month, 1)
        ended_query = ended_query.filter(Event.date >= start, Event.date < end)
    ended = ended_query.all()
    ready = sum(not hub_reports.attendance_gaps(row.id, now) and not hub_reports.evidence_gaps(row.id)
                for row in ended)
    draft_query = HubReport.query.filter_by(year=year, status='draft')
    if campus:
        draft_query = draft_query.filter_by(campus_id=campus)
    draft_reports = draft_query.count()
    scope_campus_ids = {campus} if campus else {row.id for row in campuses}
    in_scope_ids = _reporting_campuses(year, quarter)
    endorsed_campuses = len(scope_campus_ids & in_scope_ids)
    overview = dict(
        processing_time=(round(statistics.median(decisions), 1) if decisions else None),
        processing_n=len(decisions), approved=confirmed, proposals_total=len(proposals),
        evidence_percent=(round(ready / len(ended) * 100) if ended else None),
        evidence_ready=ready, evidence_ended=len(ended),
        ended_incomplete=len(ended) - ready, draft_reports=draft_reports,
        missing_report=len(scope_campus_ids - in_scope_ids), masterlists_awaiting=awaiting,
        endorsed_campuses=endorsed_campuses, total_campuses=len(scope_campus_ids))

    period_args = dict(year=year, quarter=quarter, campus_id=campus)
    reports_url = url_for('workspaces.reports', tab='reports', **period_args)
    annual_reports_url = url_for('workspaces.reports', tab='reports', year=year,
                                 quarter=0, campus_id=campus)
    campus_ids = {row.name: row.id for row in campuses}
    if coordinator and current_user.campus:
        campus_ids[current_user.campus.name] = campus
    goal_ids = {f'SDG {row.number}': row.id for row in SdgGoal.query.all()}
    from app.services.workspace_reports import SEX_LABELS
    live_args = dict(year=year, campus_id=campus, category=category or None,
                     view='activities', period='quarterly' if quarter else 'annual', segment=quarter or 1)
    dimensions = []
    for label, groups, url in live['groups']:
        rows = []
        for name, count in sorted(groups.items()):
            if label == 'Campus' and name in campus_ids:
                selected_filters = dict(live_args, campus_id=campus_ids[name])
            elif label == 'Category' and name != 'General':
                selected_filters = dict(live_args, category=name)
            elif label == 'Sustainable Development Goal' and name in goal_ids:
                selected_filters = dict(live_args, sdg_id=goal_ids[name])
            elif label == 'Sex':
                sex_key = next((key for key, value in SEX_LABELS.items()
                                if value == name), None)
                if sex_key:
                    selected_filters = dict(live_args, sex=sex_key)
                else:
                    selected_filters = None
            else:
                selected_filters = None
            rows.append(dict(name=name, count=count, url=(
                url_for('workspace.report_results', **selected_filters) if selected_filters else None)))
        dimensions.append(dict(label=label, rows=rows, url=url))

    from app.catalogue import category_choices
    findings = []
    if request.args.get('view') == 'needs_attention':
        findings = _analytics_findings(needs, year, quarter, campus, campus_ids, category, call_ids)
    from app.services.coordinator_analytics import records
    drilldowns = records(filters, campus, proposals, ended, endorsed['attendance_verified']) if coordinator else None
    response = jsonify(
        year=year, quarter=quarter, campus_id=campus,
        year_options=hub_reports.reporting_years(year, now.year, campus),
        activity_categories=category_choices(),
        campus_name=(current_user.campus.name if coordinator and current_user.campus else None),
        campuses=[dict(id=row.id, name=row.name) for row in campuses],
        live=live['activities'],
        dimensions=dimensions,
        endorsed=dict(
            activities=endorsed['overall_count'], beneficiaries=endorsed['beneficiary_encounters'],
            recorded_present=endorsed['attendance_verified'],
            reported_volunteers=endorsed['reported_volunteers'],
            versions=endorsed['reports'], history=endorsed['superseded'],
            categories=endorsed['category_totals']),
        annual=dict(planning=comparison['planning'],
                    metrics=[comparison['target'], comparison['commitment_sum'],
                             dict(comparison['accomplishment'], url=annual_reports_url)],
                    campuses=comparison['campus_rows']),
        attention=dict(findings=findings, reporting=[
                           dict(row, url=url_for('workspaces.reports', tab='reports', year=year,
                                quarter=quarter, campus_id=campus_ids.get(row['campus'])))
                           for row in needs['reporting_completeness']],
                       configuration=needs['unconfigured'],
                       queue_url=url_for('workspace.follow_up', year=year, campus_id=campus,
                           period='quarterly' if quarter else 'annual', segment=quarter or 1),
                       incomplete=[dict(title=row['title'], reference=row['reference'], url=row['url'],
                                        gaps=len(row['reasons'])) for row in needs['incomplete']]),
        drilldowns=drilldowns,
        reports_url=reports_url, overview=overview,
        trends=trends, attainment=attainment, funnel=funnel,
    )
    response.headers['Cache-Control'] = 'no-store'
    return response


def _analytics_findings(needs, year, quarter, campus_id, campus_ids, category, call_ids):
    from app.models.simple_hub import ProposalMasterlist

    findings = []
    campus_names = {identity: name for name, identity in campus_ids.items()}
    coordinator = current_user.role == 'coordinator'
    period = f'Q{quarter} {year}' if quarter else str(year)

    def add(priority, reference, campus, message, recommendation, url):
        findings.append(dict(priority=priority, reference=reference, campus=campus,
                             message=message, recommendation=recommendation, url=url))

    drafts = []
    if coordinator:
        query = HubReport.query.filter_by(year=year, campus_id=campus_id, status='draft')
        if quarter:
            query = query.filter_by(quarter=quarter)
        drafts = query.order_by(HubReport.reference, HubReport.version.desc()).all()

    for row in needs['reporting_completeness']:
        if row['value'] != 'No endorsed report in scope' or drafts:
            continue
        add('high', f'{period} report coverage', row['campus'],
            f'No endorsed accomplishment report is recorded for {period}.',
            'Review the reporting period and follow up on the campus report.',
            url_for('workspaces.reports', tab='reports', year=year, quarter=quarter,
                    campus_id=campus_ids.get(row['campus'])))

    for row in needs['incomplete']:
        if category and (row['category'] or '').casefold() != category.casefold():
            continue
        reasons = row['reasons']
        evidence = [reason for reason in reasons if not reason.startswith('Attendance not recorded')]
        attendance = len(reasons) - len(evidence)
        details = [f'{attendance} attendance outcome(s) missing'] if attendance else []
        details.extend(evidence)
        add('high', row['reference'], campus_names.get(row['campus_id']),
            f"{row['title']}: {'; '.join(details)}.",
            'Review the attendance and evidence requirements on the activity.',
            url_for('workspaces.activities', year=year, tab='all', record=row['event_id'],
                    view='react', detail='documents' if evidence else 'attendance'))

    for draft in drafts:
        add('medium', f'{draft.reference} v{draft.version}', campus_names.get(draft.campus_id),
            'Draft report is awaiting endorsement.',
            'Review the draft and resolve outstanding requirements before endorsement.',
            url_for('hub_reports.detail', report_id=draft.id))

    status = 'returned' if coordinator else 'endorsed'
    query = ProposalMasterlist.query.filter(ProposalMasterlist.call_id.in_(call_ids),
                                             ProposalMasterlist.status == status)
    if campus_id:
        query = query.filter_by(campus_id=campus_id)
    for masterlist in query.order_by(ProposalMasterlist.reference, ProposalMasterlist.version).all():
        reference = f'{masterlist.reference} v{masterlist.version}'
        name = campus_names.get(masterlist.campus_id)
        url = url_for('hub.masterlist_detail', masterlist_id=masterlist.id)
        if coordinator:
            if any(item.proposal and item.proposal.uncatalogued for item in masterlist.items):
                add('low', reference, name, 'Returned masterlist contains an uncatalogued implementing unit.',
                    'Review the implementing unit before resubmitting the masterlist.', url)
        else:
            missing = len(hub_tracking.coverage(masterlist, strict=True)['missing'])
            if missing:
                add('medium', reference, name, f'{missing} proposal revision(s) lack complete authorization evidence.',
                    'Review the authorization evidence for each outstanding revision.', url)

    deadline = next(row for row in needs['unconfigured'] if row['label'] == 'Reporting deadline')
    if 'not configured' in deadline['value'].lower():
        add('low', 'Reporting deadline', campus_names.get(campus_id) or 'University-wide',
            deadline['value'], 'Record the official reporting dates and reference when available.',
            url_for('workspaces.reports', tab='reports', year=year, quarter=quarter, campus_id=campus_id))
    return findings
