"""Director directory: released versions and actual saved package membership."""
from flask import url_for

from app.models.simple_hub import ConsolidatedReport, HubReport
from app.services import consolidation_workspace, director_report_review, hub_reports


def directory(year, quarter, campus_id, campus_names):
    query = HubReport.query.filter_by(year=year).filter(
        HubReport.status.in_(('endorsed', 'submitted', 'superseded', 'returned')))
    if quarter:
        query = query.filter_by(quarter=quarter)
    if campus_id:
        query = query.filter_by(campus_id=campus_id)
    rows = [row for row in query.order_by(HubReport.id.desc()).all() if row.frozen]
    latest = {}
    for row in rows:
        latest[row.reference] = max(latest.get(row.reference, 0), row.version)
    replaced = {row.supersedes_id for row in rows if row.supersedes_id}
    queued = {row['id']: index for index, row in enumerate(
        director_report_review.queue(year, quarter, campus_id))}
    packs = ConsolidatedReport.query.filter_by(year=year).order_by(ConsolidatedReport.id.desc()).all()
    membership, packages = {}, []
    for pack in packs:
        historical = consolidation_workspace.historical(pack)
        saved = pack.frozen or {}
        info = dict(id=pack.id, reference=pack.reference, version=pack.version,
            year=pack.year, quarter=pack.quarter, status=consolidation_workspace.stage(pack),
            historical=historical, endorsed=pack.status == 'endorsed',
            url=url_for('workspaces.reports', tab='consolidation', year=pack.year,
                quarter=pack.quarter or 0, consolidation_id=pack.id))
        if not quarter or pack.quarter == quarter:
            packages.append(info)
        source_keys = {(source.get('reference'), source.get('version')) for source in saved.get('sources') or []}
        ids = set(pack.selected_report_ids or [])
        for row in rows:
            if row.id in ids or (row.reference, row.version) in source_keys:
                membership.setdefault(row.id, []).append(info)
    current, history, covered, packaged = [], [], set(), set()
    for row in rows:
        is_current = row.status != 'superseded' and row.id not in replaced and row.version == latest[row.reference]
        eligible = False
        if is_current:
            try:
                hub_reports.validate_consolidation_sources([row])
                eligible = hub_reports.consolidation_in_period(row, year, quarter or None)
            except ValueError:
                pass
        memberships = membership.get(row.id, [])
        if eligible:
            covered.add(row.campus_id)
            if any(pack['endorsed'] and not pack['historical'] for pack in memberships):
                packaged.add(row.campus_id)
        awaiting = row.id in queued and eligible
        state = ('Historical campus version' if not is_current else
                 'Returned for correction' if row.status == 'returned' else
                 'Onward submission recorded' if row.status == 'submitted' else
                 'Awaiting Director review' if awaiting else 'Campus-endorsed')
        item = dict(id=row.id, reference=row.reference, version=row.version, campus_id=row.campus_id,
            campus=campus_names.get(row.campus_id, 'Not recorded'), year=row.year, quarter=row.quarter,
            scope=row.scope, status=state, eligible=eligible, awaiting_review=awaiting,
            legacy_submission=row.status == 'submitted', packages=memberships,
            action='Review campus report' if awaiting else 'View frozen report',
            url=url_for('workspaces.reports', tab='reports', year=year, quarter=quarter,
                campus_id=campus_id or '', record=row.id))
        (current if is_current else history).append(item)
    current.sort(key=lambda row: queued.get(row['id'], len(queued)))
    campuses = 1 if campus_id else len(campus_names)
    return dict(rows=current, history=history, packages=packages,
        eligible_campuses=len(covered), campus_count=campuses,
        without_eligible=max(0, campuses-len(covered)), endorsed_package_campuses=len(packaged),
        eligible_versions=sum(row['eligible'] for row in current),
        awaiting_review=sum(row['awaiting_review'] for row in current))
