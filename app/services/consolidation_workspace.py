"""Saved package identity, source eligibility, and presentation metadata."""
from flask import url_for

from app.models import db
from app.models.simple_hub import ConsolidatedReport, HubReport
from app.models.user import User
from app.services import hub_reports, hub_tracking


def historical(package):
    newer = ConsolidatedReport.query.filter(ConsolidatedReport.reference == package.reference,
        ConsolidatedReport.version > package.version)
    # A later draft does not supersede the official endorsed version.
    if package.status == 'endorsed':
        newer = newer.filter_by(status='endorsed')
    return newer.first() is not None


def stage(package):
    frozen = package.frozen or {}
    if frozen.get('package_receipt'):
        return 'Receipt recorded'
    if frozen.get('onward_submission'):
        return 'Submission recorded'
    return 'Endorsed' if package.status == 'endorsed' else 'Draft'


def candidate_rows(year, quarter, campus_names):
    rows = HubReport.query.filter_by(year=year).filter(HubReport.status.in_(('endorsed', 'submitted'))).all()
    result = []
    for row in hub_reports.current_reports(rows):
        if not hub_reports.consolidation_in_period(row, year, quarter or None):
            continue
        try:
            hub_reports.validate_consolidation_sources([row])
        except ValueError:
            continue
        result.append(dict(id=row.id, reference=row.reference, version=row.version,
            campus_id=row.campus_id, campus=campus_names.get(row.campus_id, 'Not recorded'),
            scope=row.scope, quarter=row.quarter, year=row.year,
            endorsed_at=row.endorsed_at.isoformat() if row.endorsed_at else None,
            activity_count=(row.frozen or {}).get('overall_count'),
            url=url_for('workspaces.reports', tab='reports', year=year, quarter=quarter or 0, record=row.id)))
    return sorted(result, key=lambda row: (row['campus'], row['reference'], row['version']))


def metadata(year, quarter, selected, candidates):
    query = ConsolidatedReport.query.filter_by(year=year)
    if quarter:
        query = query.filter_by(quarter=quarter)
    packages = []
    for row in query.order_by(ConsolidatedReport.created_at.desc(), ConsolidatedReport.id.desc()).all():
        actor = db.session.get(User, row.created_by_id) if row.created_by_id else None
        packages.append(dict(id=row.id, reference=row.reference, version=row.version,
            year=row.year, quarter=row.quarter, status=stage(row), raw_status=row.status,
            historical=historical(row), actor=actor.name if actor else None,
            saved_on=row.created_at.isoformat() if row.created_at else None))
    invalid = []
    if selected:
        eligible = {row['id'] for row in candidates}
        for report_id in selected.selected_report_ids or []:
            if report_id in eligible:
                continue
            source = db.session.get(HubReport, report_id)
            invalid.append(dict(id=report_id, reference=source.reference if source else 'Unavailable source',
                version=source.version if source else None,
                reason='This source is no longer a current eligible version for this period. Reselect an eligible source and save a new draft.'))
    history = []
    if selected:
        history = [dict(id=entry.id, version=entry.version, actor=entry.actor_label, note=entry.action,
            reason=entry.reason, date=entry.created_at.isoformat() if entry.created_at else None)
            for entry in reversed(hub_tracking.timeline(selected.reference))]
    return dict(packages=packages, candidates=candidates, invalid_sources=invalid,
        selected_ids=list(selected.selected_report_ids or []) if selected else [],
        historical=historical(selected) if selected else False, history=history,
        stage=stage(selected) if selected else 'New draft')
