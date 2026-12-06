"""Director Home uses released campus versions and existing workflow states."""
from flask import url_for

from app.models.event import Campus
from app.models.simple_hub import (
    CallMemorandum, ConsolidatedReport, HubReport, OvpreiReceipt,
    ProposalCall, ProposalMasterlist,
)
from app.services import hub_reports


def overview(campus_id, year, quarter, comparison):
    campuses = Campus.query.order_by(Campus.name).all()
    names = {c.id: c.name for c in campuses}
    visible = [c for c in campuses if not campus_id or c.id == campus_id]
    public = HubReport.query.filter(HubReport.status.in_(('endorsed', 'submitted', 'superseded'))).all()
    replaced = {row[0] for row in HubReport.query.with_entities(HubReport.supersedes_id)
                .filter(HubReport.supersedes_id.isnot(None)).all()}
    reports = [r for r in hub_reports.current_reports(public) if r.id not in replaced
               and r.year == year and (not quarter or r.quarter == quarter)
               and (not campus_id or r.campus_id == campus_id)]
    reports.sort(key=lambda r: (r.endorsed_at or r.created_at, r.id))
    packages = ConsolidatedReport.query.filter_by(year=year).order_by(ConsolidatedReport.id.desc()).all()
    packages = [p for p in packages if not quarter or p.quarter == quarter]
    packaged = {report_id for p in packages if p.status == 'endorsed'
                for report_id in p.selected_report_ids or []}
    receipts = {row.submission_id for row in OvpreiReceipt.query.all()}
    queue = []

    def report_url(report):
        return url_for('workspaces.reports', year=year, quarter=quarter,
                       campus_id=campus_id or '', record=report.id)

    def add(record, title, campus, task, status, label, url, note):
        queue.append(dict(reference=record.reference, version=record.version,
            title=title, campus=campus, task=task, status=status, label=label, url=url, note=note))

    for report in reports:
        if report.status == 'endorsed' and report.id not in packaged:
            add(report, report.title, names.get(report.campus_id, 'Campus'),
                'Verify the endorsed campus version for university reporting', 'Endorsed by campus',
                'Review campus report', report_url(report), 'Review evidence and results before consolidation.')
        elif report.status == 'submitted' and report.id not in receipts:
            add(report, report.title, names.get(report.campus_id, 'Campus'),
                'Record the receipt for the submitted campus report', 'Submitted',
                'Record receipt', report_url(report), 'Onward submission is recorded; receipt is pending.')

    for package in packages:
        frozen = package.frozen or {}
        if campus_id and not any(s.get('campus_id') == campus_id for s in frozen.get('sources', [])):
            continue
        if package.status == 'draft':
            task, label, status = 'Review source versions and endorse the saved package', 'Continue consolidation', 'Draft consolidation'
        elif package.status == 'endorsed' and not frozen.get('onward_submission'):
            task, label, status = 'Record the onward submission reference', 'Record submission', 'Endorsed package'
        elif package.status == 'endorsed' and not frozen.get('package_receipt'):
            task, label, status = 'Record the package receipt', 'Record receipt', 'Submitted package'
        elif package.status == 'endorsed' and not frozen.get('package_receipt', {}).get('reviewed_at'):
            task, label, status = 'Review receipt evidence and resolve corrections', 'Review receipt', 'Receipt recorded'
        else:
            continue
        add(package, 'University consolidated package', 'University-wide', task, status, label,
            url_for('workspaces.reports', tab='consolidation', year=year, quarter=quarter,
                    campus_id=campus_id or '', consolidation_id=package.id),
            'University package containing the selected campus.' if campus_id else 'Uses current endorsed campus versions.')

    masters = ProposalMasterlist.query.join(ProposalCall).filter(ProposalCall.year == year).all()
    replaced_masters = {m.replaces_id for m in masters if m.replaces_id}
    for master in masters:
        if (master.id not in replaced_masters and master.status == 'endorsed'
                and (not campus_id or master.campus_id == campus_id)):
            add(master, 'Campus proposal masterlist', names.get(master.campus_id, 'Campus'),
                'Check institutional approval evidence or return for correction', 'Awaiting approval',
                'Review campus masterlist', url_for('workspaces.annual', year=year, tab='masterlist',
                    campus_id=campus_id or '', record=master.id), f'{year} annual cycle')
    for memo in CallMemorandum.query.filter_by(status='draft').all():
        memo_year = memo.year or memo.created_at.year
        if memo_year == year and (not campus_id or not memo.target_campuses or campus_id in memo.target_campuses):
            add(memo, memo.title, 'University-wide', 'Prepare and release the call memorandum to campuses',
                'Draft', 'Review call memorandum', url_for('workspaces.annual', year=year, tab='call', record=memo.id),
                'Release enables Coordinators to set up and open campus submission periods.')

    rows = []
    for campus in visible:
        figures = next((r for r in comparison['campus_rows'] if r['campus'] == campus.name), {})
        campus_reports = [r for r in reports if r.campus_id == campus.id]
        rows.append(dict(id=campus.id, name=campus.name, commitment=figures.get('commitment'),
            accomplishment=figures.get('accomplishment'), reports=campus_reports,
            tasks=[q for q in queue if q['campus'] == campus.name],
            url=url_for('workspaces.home', year=year, quarter=quarter, campus_id=campus.id)))
    covered = len({r.campus_id for r in reports})
    return dict(queue=queue, rows=rows, covered=covered, missing=len(visible) - covered,
        total=len(visible), report_url=report_url,
        reports_url=url_for('workspaces.reports', year=year, quarter=quarter, campus_id=campus_id or ''),
        consolidation_url=url_for('workspaces.reports', tab='consolidation', year=year,
                                  quarter=quarter, campus_id=campus_id or ''))
