"""Director Home uses released campus versions and existing workflow states."""
from flask import url_for
from sqlalchemy import extract

from app.models.event import Campus, Event
from app.models.simple_hub import (
    ActivityEvidenceDecision, CallMemorandum, ConsolidatedReport, HubReport,
    ProposalCall, ProposalMasterlist,
)
from app.services import director_report_review, hub_reports, hub_tracking


def replacement_updates(director_id, campus_id, year, quarter):
    rows = ActivityEvidenceDecision.query.add_entity(Event).join(
        Event, Event.id == ActivityEvidenceDecision.activity_id).filter(
        Event.lifecycle_status == 'approved', extract('year', Event.date) == year,
        ActivityEvidenceDecision.kind.in_(hub_reports.FORM_KINDS),
        ActivityEvidenceDecision.document['replacement_requested_by_id'].as_integer() == director_id)
    if campus_id:
        rows = rows.filter(Event.campus_id == campus_id)
    for decision, event in rows.order_by(Event.date.desc(), ActivityEvidenceDecision.id):
        if quarter and (event.date.month - 1) // 3 + 1 != quarter:
            continue
        doc = decision.document
        if doc.get('verified_at') or doc.get('correction_requested_at'):
            continue
        yield dict(title=event.title, form=hub_reports.FORM_LABELS.get(decision.kind, decision.kind),
                   url=url_for('workspaces.activities', year=year, record=event.id,
                               detail='documents', evidence=decision.kind, view='react'))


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
    by_id = {report.id: report for report in reports}
    queue = []

    def report_url(report):
        return url_for('workspaces.reports', year=year, quarter=quarter,
                       campus_id=campus_id or '', record=report.id)

    def add(record, title, campus, task, status, label, url, note):
        queue.append(dict(reference=record.reference, version=record.version,
            created_at=getattr(record, 'endorsed_at', None) or record.created_at,
            title=title, campus=campus, task=task, status=status, label=label, url=url, note=note))

    for entry in director_report_review.queue(year, quarter, campus_id):
        report = by_id.get(entry['id'])
        if report:
            add(report, report.title, names.get(report.campus_id, 'Campus'),
                'Verify the endorsed campus version for university reporting', 'Endorsed by campus',
                'Review campus report', report_url(report), 'Review evidence and results before consolidation.')

    for package in packages:
        frozen = package.frozen or {}
        if campus_id and not any(s.get('campus_id') == campus_id for s in frozen.get('sources', [])):
            continue
        if package.status == 'draft':
            task, label, status = 'Review source versions and endorse the saved package', 'Continue consolidation', 'Draft consolidation'
        else:
            continue
        add(package, 'University consolidated package', 'University-wide', task, status, label,
            url_for('workspaces.reports', tab='consolidation', year=year, quarter=quarter,
                    campus_id=campus_id or '', consolidation_id=package.id),
            'University package containing the selected campus.' if campus_id else 'Uses current endorsed campus versions.')

    masters = ProposalMasterlist.query.join(ProposalCall).filter(hub_tracking.call_cycle() == year).all()
    replaced_masters = {m.replaces_id for m in masters if m.replaces_id}
    for master in masters:
        if (master.id not in replaced_masters and master.status == 'endorsed'
                and (not campus_id or master.campus_id == campus_id)):
            add(master, 'Campus proposal masterlist', names.get(master.campus_id, 'Campus'),
                'Check institutional approval evidence or return for correction', 'Awaiting approval',
                'Review campus masterlist', url_for('workspaces.annual', year=year, tab='masterlist',
                    campus_id=campus_id or '', record=master.id), f'{year} annual cycle')
    existing_years = set()
    published = False
    for memo in CallMemorandum.query.filter(hub_tracking.memorandum_year().in_((year, year + 1))):
        memo_year = hub_tracking.memo_cycle(memo)
        existing_years.add(memo_year)
        targets = {int(value) for value in (memo.target_campuses or []) if str(value).isdigit()}
        if memo_year != year or (campus_id and targets and campus_id not in targets):
            continue
        if memo.status in ('released', 'published'):
            published = True
        elif memo.status == 'draft':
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
    return dict(next_call=hub_tracking.next_annual_call(year, published=published, existing_years=existing_years),
                queue=queue, rows=rows, covered=covered, missing=len(visible) - covered,
        total=len(visible), report_url=report_url,
        reports_url=url_for('workspaces.reports', year=year, quarter=quarter, campus_id=campus_id or ''),
        consolidation_url=url_for('workspaces.reports', tab='consolidation', year=year,
                                  quarter=quarter, campus_id=campus_id or ''))
