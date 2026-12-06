"""Coordinator report presentation using existing endorsement rules and saved versions."""
from app.models import db
from app.models.simple_hub import HubReport, ProposalCall
from app.services import hub_reports
from app.services.activity_workflow import local_now


def readiness(report):
    checks = []
    for label, validator, section in (
        ('Applicable report evidence requirements satisfied',
         lambda: hub_reports.validate_form_statuses(report.form_statuses or {}), 'forms'),
        ('Expected and actual results recorded',
         lambda: hub_reports.validate_quarterly_results(report)
         if report.scope == 'quarterly' else None, 'results'),
    ):
        try:
            validator()
            checks.append(dict(label=label, ok=True, section=section))
        except ValueError as exc:
            checks.append(dict(label=str(exc), ok=False, section=section))
    if report.scope == 'quarterly' and report.quarter:
        included = {item.activity_id for item in report.items
                    if item.activity_id not in hub_reports.excluded_ids(report)}
        eligible = {event.id for event in hub_reports.eligible_activities(
            report.campus_id, report.year, report.quarter, local_now())}
        checks.append(dict(label='Included activities are ended, published, in this quarter, and attendance/evidence complete',
                           ok=bool(included) and included.issubset(eligible), section='activities'))
    return checks


def progress(campus_id, year):
    released = hub_reports.current_reports(HubReport.query.filter_by(
        campus_id=campus_id, year=year, scope='quarterly').filter(
            HubReport.status.in_(('endorsed', 'submitted'))).all())
    released = list({row.reference: row for row in sorted(released, key=lambda row: row.version)}.values())
    activities = set()
    for report in released:
        saved = report.frozen or {}
        if 'activities' in saved:
            activities.update(row['activity_id'] for row in saved['activities'] if row.get('activity_id'))
        else:
            activities.update(item.activity_id for item in report.items
                              if item.activity_id not in hub_reports.excluded_ids(report))
    calls = ProposalCall.query.filter_by(campus_id=campus_id).order_by(ProposalCall.id.desc()).all()
    call = next((row for row in calls if (row.year or (row.memorandum.year if row.memorandum else None)) == year), None)
    return dict(actual=len(activities), target=call.campus_commitment if call else None,
                endorsed_reports=len(released))


def relations(report):
    previous = db.session.get(HubReport, report.replaces_id) if report.replaces_id else None
    revised = HubReport.query.filter_by(replaces_id=report.id, status='draft').order_by(HubReport.version.desc()).first()
    return dict(return_reason=report.return_reason or (previous.return_reason if previous else None),
                replaces_version=previous.version if previous else None,
                revised_draft=(dict(id=revised.id, version=revised.version) if revised else None))
