"""Live and endorsed analytics derived from operational records, never a separate store.

Live operational values and endorsed accomplishment totals are kept apart. Missing
values stay None (unrecorded), never zero. Superseded report versions and
overlapping project, quarterly and annual reports never inflate a total.
"""
import statistics
from datetime import date, datetime, timedelta

from flask import url_for
from sqlalchemy.exc import SQLAlchemyError

from app.models.event import Campus, Event
from app.models.simple_hub import (CallMemorandum, ProposalCall, DepartmentProposal,
                                   HubActivityLink, HubReport, HubReportItem)
from app.reports import build_events_report
from app.services.activity_workflow import local_now
from app.services import hub_reports as reports
from app.services import hub_categories as categories
from app.services import hub_tracking

UNRECORDED = 'Not recorded'


def parse_filters(args):
    """Consistent campus, year, quarter and category filters for every metric."""
    from app.campuses import official_campus
    try:
        year = int(args.get('year', '') or local_now().year)
    except ValueError:
        year = local_now().year
    if not 2000 <= year <= 9998:
        year = local_now().year
    try:
        quarter = int(args.get('quarter', '') or 0)
    except ValueError:
        quarter = 0
    if quarter not in (0, 1, 2, 3, 4):
        quarter = 0
    try:
        campus_id = int(args.get('campus_id')) if args.get('campus_id') else None
    except (TypeError, ValueError):
        campus_id = None
    if campus_id is not None and official_campus(campus_id) is None:
        campus_id = None
    category = (args.get('category', '') or '').strip()[:50] or None
    start = date(year, 1, 1)
    end = date(year, 12, 31)
    if quarter:
        start = date(year, 3 * (quarter - 1) + 1, 1)
        month = 3 * quarter + 1
        end = date(year + (1 if month == 13 else 0), 1 if month == 13 else month, 1) - timedelta(days=1)
    return dict(year=year, quarter=quarter, campus_id=campus_id, category=category,
                start=start, end=end)


def _source(label, value, url, note=''):
    return dict(label=label, value=value, url=url, note=note)


def _numeric(value):
    """Only show a comparison when the recorded value is an actual number."""
    if value is None or value == '':
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _scope(filters, campus_id=None):
    return campus_id if campus_id is not None else filters['campus_id']


def _campuses(filters, campus_id=None):
    scope = _scope(filters, campus_id)
    query = Campus.query
    if scope:
        query = query.filter(Campus.id == scope)
    return query.order_by(Campus.name).all()


def _current_reports(filters, campus_id=None):
    """Only current endorsed/submitted versions; corrections replace earlier ones."""
    scope = _scope(filters, campus_id)
    query = HubReport.query.filter(HubReport.status.in_(('endorsed', 'submitted', 'superseded')))
    if scope:
        query = query.filter_by(campus_id=scope)
    if filters['year']:
        query = query.filter_by(year=filters['year'])
    if filters['quarter']:
        query = query.filter_by(quarter=filters['quarter'])
    return reports.current_reports(query.all())


def _activity_keys(frozen, report):
    """One key per underlying activity, so multi-goal and reused rows count once."""
    keys = set()
    activities = frozen.get('activities')
    if isinstance(activities, list) and activities:
        for activity in activities:
            key = activity.get('activity_id')
            if key is None:
                key = activity.get('reference')
            if key is not None:
                keys.add(('activity', str(key)))
        return keys
    overall = _numeric(frozen.get('overall_count'))
    saved_ids = {str(key) for key in (report.activity_ids or []) if key is not None}
    if overall is not None and len(saved_ids) == overall:
        return {('activity', key) for key in saved_ids}
    return None


def _grouped_category_counts(counts):
    """Group 69 and 82 totals stay separate; codes and labels are retained."""
    groups = []
    for group, (title, items) in categories.GROUPS.items():
        codes = [dict(code=code, label=label, count=counts.get(code, 0),
                      url=url_for('hub.activities')) for code, label in items]
        groups.append(dict(group=group, title=title, codes=codes,
                           total=sum(row['count'] for row in codes),
                           url=url_for('hub.activities')))
    return groups


def live_metrics(filters, campus_id=None, *, include_views=True, include_drafts=True):
    """Metrics read directly from proposals, activities, registrations and reports."""
    scope_campus = _scope(filters, campus_id)
    now = local_now()
    rows, summary = build_events_report(
        campus_id=scope_campus,
        start_date=filters['start'].isoformat() if filters['start'] else None,
        end_date=filters['end'].isoformat() if filters['end'] else None,
        category=filters['category'], now=now, include_summary=True)
    base = dict(year=filters['year'], period='quarterly' if filters['quarter'] else 'annual',
                segment=filters['quarter'] or 1,
                campus_id=scope_campus or '', category=filters['category'] or '')
    activity_url = url_for('workspace.report_results', view='activities', **base)
    participation_url = url_for('workspace.report_results', view='participation', **base)
    call_ids = [row.id for row in ProposalCall.query.filter(hub_tracking.call_cycle() == filters['year'])]
    proposal_query = DepartmentProposal.query.filter(
        DepartmentProposal.call_id.in_(call_ids or [-1]))
    if scope_campus:
        proposal_query = proposal_query.filter_by(campus_id=scope_campus)
    proposals = proposal_query.all()
    confirmed = [row for row in proposals if row.status == 'confirmed']
    pending = [row for row in proposals if row.status not in ('confirmed',)]
    decisions = [row for row in proposals if row.submitted_at and row.decided_at]
    durations = [(row.decided_at - row.submitted_at).total_seconds() / 86400
                 for row in decisions]
    processing = round(statistics.median(durations), 1) if durations else None
    proposal_url = url_for('hub.proposals') if campus_id else url_for('hub.tracking_list')

    campus_groups = {}
    category_groups = {}
    sdg_groups = {}
    sex_groups = {}
    unit_groups = {}
    event_ids = [row['event_id'] for row in rows]
    for row in rows:
        campus_name = row['campus'] or 'Unassigned'
        campus_groups[campus_name] = campus_groups.get(campus_name, 0) + 1
        category = row['category'] or 'Unassigned'
        category_groups[category] = category_groups.get(category, 0) + 1
        for goal in (row['sdgs'] or '').split(', '):
            if goal and goal != 'Not tagged':
                sdg_groups[goal] = sdg_groups.get(goal, 0) + 1
    links = (HubActivityLink.query.filter(HubActivityLink.event_id.in_(event_ids)).all()
             if event_ids else [])
    # Sex-disaggregated verified presence across the in-scope activities.
    if event_ids:
        from app.models import db
        from sqlalchemy import case, cast, String, func
        from app.services.workspace_reports import SEX_LABELS
        from app.models.user import User
        from app.models.event import ExternalParticipant, Attendance, Registration
        recorded_sex = case((Registration.user_id.isnot(None), cast(User.sex, String)),
                            else_=cast(ExternalParticipant.sex, String))
        sex_bucket = case((recorded_sex.in_(tuple(SEX_LABELS)), recorded_sex),
                          else_='unrecorded')
        sex_rows = (db.session.query(sex_bucket, func.count(Attendance.id))
                    .select_from(Attendance)
                    .join(Registration, Attendance.registration_id == Registration.id)
                    .outerjoin(User, User.id == Registration.user_id)
                    .outerjoin(ExternalParticipant,
                               ExternalParticipant.id == Registration.external_participant_id)
                    .filter(Attendance.status == 'present',
                            Registration.status.in_(('confirmed', 'completed')),
                            Attendance.event_id.in_(event_ids))
                    .group_by(sex_bucket).all())
        for key, label in SEX_LABELS.items():
            sex_groups[label] = 0
        for bucket, count in sex_rows:
            label = SEX_LABELS.get(bucket)
            if label is not None:
                sex_groups[label] = sex_groups.get(label, 0) + (count or 0)
    for link in links:
        unit = link.unit or (link.proposal.department_name if link.proposal else None) or 'Unassigned'
        unit_groups[unit] = unit_groups.get(unit, 0) + 1
    evidence_query = HubReport.query.filter_by(status='draft', year=filters['year'])
    if scope_campus:
        evidence_query = evidence_query.filter_by(campus_id=scope_campus)
    if filters['quarter']:
        evidence_query = evidence_query.filter_by(quarter=filters['quarter'])
    evidence_missing = evidence_query.all() if include_drafts else []
    missing_forms = sum(1 for report in evidence_missing for value in
                        (report.form_statuses or {}).values()
                        if isinstance(value, dict) and value.get('status') == 'required'
                        and not value.get('document'))
    due = HubActivityLink.query.filter(HubActivityLink.report_due_date.isnot(None),
                                       HubActivityLink.report_due_date < now.date()).count()

    report_query = HubReport.query
    if not include_drafts:
        report_query = report_query.filter(HubReport.status.in_(('endorsed', 'submitted')))
    if scope_campus:
        report_query = report_query.filter_by(campus_id=scope_campus)
    if filters['year']:
        report_query = report_query.filter_by(year=filters['year'])
    scoped_reports = report_query.all()
    report_ids = [report.id for report in scoped_reports]
    items = (HubReportItem.query.filter(HubReportItem.report_id.in_(report_ids)).all()
             if report_ids else [])
    encounters = sum(item.beneficiary_encounters or 0 for item in items)
    distinct_rows = sum(1 for item in items if item.distinct_person_supported)
    period_groups = {}
    for report in scoped_reports:
        period = (report.frozen or {}).get('period') or (
            f'{report.year} Q{report.quarter}' if report.quarter else str(report.year))
        count = len((report.frozen or {}).get('activities') or [])
        period_groups[period] = period_groups.get(period, 0) + count

    target = (summary['total_target_participants']
              if any(row['target_participants'] is not None for row in rows) else UNRECORDED)
    attended = summary.get('total_attended') or 0
    result = dict(
        proposals=[
            _source('Proposals recorded', len(proposals), proposal_url),
            _source('Confirmed proposals', len(confirmed), proposal_url),
            _source('Awaiting a decision', len(pending), proposal_url),
            _source('Median processing days', processing, proposal_url,
                    (f'Submission to campus decision · n = {len(decisions)} decided proposals.'
                     if decisions else 'No proposals have both a submission and a decision date.')),
        ],
        activities=[
            _source('Activities in scope', summary.get('event_count', 0), activity_url),
            _source('Conducted activities', sum(1 for row in rows if row['ended']), activity_url),
            _source('Registrations', summary.get('total_registrations', 0), participation_url),
            _source('Verified presence records', attended, participation_url,
                    'Presence evidence only. Not impact, satisfaction or service hours.'),
            _source('Target vs verified presence', f'{target} / {attended}', participation_url),
        ],
        groups=[
            ('Campus', campus_groups, activity_url),
            ('Category', category_groups, activity_url),
            ('Sustainable Development Goal', sdg_groups, activity_url),
            ('Sex', sex_groups, activity_url),
        ],
        gaps=[
            _source('Required forms without a document', missing_forms,
                    url_for('hub_reports.index'), 'Live draft reports only.'),
            _source('External reports past the five-day due date', due,
                    url_for('hub.activities')),
        ],
        coverage=[
            _source('Verified presence records', attended, participation_url,
                    'Presence evidence only. Not impact, satisfaction or service hours.'),
            _source('Beneficiary encounters recorded', encounters,
                    url_for('hub_reports.index'),
                    'Encounter counts unless distinct-person evidence exists.'),
            _source('Activities with distinct-person evidence', distinct_rows,
                    url_for('hub_reports.index'),
                    'Only these support a distinct-person claim.'),
        ],
        unit_groups=unit_groups,
        period_groups=period_groups,
    )
    # Named views are attached here because the analytics route already passes
    # live_metrics() to the template; no route change is needed.
    if include_views:
        result['views'] = analytics_views(filters, campus_id, live=result,
                                          endorsed=endorsed_metrics(filters, campus_id))
    return result


def endorsed_metrics(filters, campus_id=None):
    """Official totals come only from frozen, current endorsed versions."""
    scope_campus = _scope(filters, campus_id)
    rows = _current_reports(filters, scope_campus)
    totals = {}
    code_meta = {}
    seen_activities = {}
    counted_categories = set()
    legacy_codes = {}
    activity_keys = set()
    campus_keys = {}
    campus_reports = {}
    counts = {}
    entries = []
    for report in rows:
        frozen = report.frozen or {}
        if not frozen:
            continue
        counts['frozen'] = counts.get('frozen', 0) + 1
        for category, count in (frozen.get('totals') or {}).items():
            for activity in frozen.get('activities') or []:
                identity = activity.get('activity_id') or activity.get('reference')
                if identity is None or activity.get('category') != category:
                    continue
                key = (category, str(identity))
                if key in counted_categories:
                    count = max(0, count - 1)
                counted_categories.add(key)
            totals[category] = totals.get(category, 0) + count
        for row in frozen.get('category_totals') or []:
            code = row.get('code')
            if not code:
                continue
            code_meta.setdefault(code, dict(
                group=row.get('group') or code.split('-', 1)[0], code=code,
                label=row.get('label') or categories.LABELS.get(code, code)))
        activities = frozen.get('activities') or []
        for activity in activities:
            code_key = activity.get('activity_id')
            if code_key is None:
                code_key = activity.get('reference')
            if code_key is not None:
                key = ('activity', str(code_key))
                codes = [code for code in activity.get('categories') or [] if code]
                if codes:
                    seen_activities[key] = list(dict.fromkeys(
                        seen_activities.get(key, []) + codes))
                else:
                    seen_activities.setdefault(key, [])
        if not activities:
            for row in frozen.get('category_totals') or []:
                code = row.get('code')
                if code:
                    legacy_codes[code] = legacy_codes.get(code, 0) + (row.get('count') or 0)
        keys = _activity_keys(frozen, report)
        campus_reports.setdefault(report.campus_id, []).append((keys, _numeric(frozen.get('overall_count'))))
        if keys is not None:
            activity_keys.update(keys)
            campus_keys.setdefault(report.campus_id, set()).update(keys)
        if frozen.get('distinct_person_supported'):
            counts['distinct'] = True
        entries.append(_source(
            f'{report.reference} v{report.version}', report.status.replace('_', ' ').title(),
            url_for('hub_reports.detail', report_id=report.id),
            f'{frozen.get("period", "Period not recorded")} · '
            f'{len(frozen.get("activities", []))} activities.'))

    superseded = []
    prior_query = HubReport.query.filter(HubReport.status == 'superseded')
    if scope_campus:
        prior_query = prior_query.filter_by(campus_id=scope_campus)
    if filters['year']:
        prior_query = prior_query.filter_by(year=filters['year'])
    if filters['quarter']:
        prior_query = prior_query.filter_by(quarter=filters['quarter'])
    for report in prior_query.all():
        superseded.append(_source(
            f'{report.reference} v{report.version}', 'Superseded',
            url_for('hub_reports.detail', report_id=report.id),
            'Corrected by a newer version. Listed for history, not added to totals.'))

    category_counts = {}
    for codes in seen_activities.values():
        for code in dict.fromkeys(codes):
            meta = code_meta.setdefault(code, dict(
                group=code.split('-', 1)[0], code=code,
                label=categories.LABELS.get(code, code)))
            entry = category_counts.setdefault(code, dict(meta, count=0))
            entry['count'] += 1
    for code, count in legacy_codes.items():
        meta = code_meta.setdefault(code, dict(
            group=code.split('-', 1)[0], code=code, label=categories.LABELS.get(code, code)))
        category_counts.setdefault(code, dict(meta, count=0))['count'] += count

    recorded = bool(counts.get('frozen'))
    campus_counts = {campus: len(keys) for campus, keys in campus_keys.items()}
    unidentified = 0
    unknown_count = False
    for campus, versions in campus_reports.items():
        if any(keys is None for keys, count in versions):
            count = versions[0][1] if len(versions) == 1 else None
            campus_counts[campus] = count
            if count is None:
                unknown_count = True
            else:
                unidentified += count
    return dict(
        reports=entries,
        totals=totals,
        category_totals=[category_counts[code] for code in sorted(category_counts)],
        overall_count=len(activity_keys) + unidentified if recorded and not unknown_count else None,
        campus_counts=campus_counts,
        beneficiary_encounters=_endorsed_measure(rows, 'beneficiary_encounters', 'beneficiary_encounters'),
        distinct_person_supported=bool(counts.get('distinct')) if recorded else None,
        attendance_verified=_endorsed_measure(rows, 'attendance_verified', 'recorded_present'),
        reported_volunteers=_endorsed_measure(rows, 'reported_volunteers', 'reported_volunteers'),
        superseded=superseded,
    )


def _endorsed_measure(reports_rows, report_field, activity_field):
    rows = sorted((row for row in reports_rows if row.frozen),
                  key=lambda row: (row.endorsed_at or datetime.min, row.id), reverse=True)
    if report_field == 'reported_volunteers':
        # Prefer quarterly figures only when they fully account for the annual activities.
        quarterly = {}
        for row in rows:
            if row.scope == 'quarterly':
                keys = _activity_keys(row.frozen, row)
                if keys and len(keys) == row.frozen.get('overall_count'):
                    quarterly.setdefault((row.campus_id, row.year), set()).update(keys)

        def covered(row):
            if row.scope != 'annual':
                return False
            keys = _activity_keys(row.frozen, row)
            return (keys and len(keys) == row.frozen.get('overall_count')
                    and keys.issubset(quarterly.get((row.campus_id, row.year), set())))

        rows = [row for row in rows if not covered(row)]
    if not rows:
        return None
    if len(rows) == 1:
        return _numeric(rows[0].frozen.get(report_field))
    per_activity = {}
    detail_count = 0
    for row in rows:
        activities = row.frozen.get('activities') or []
        if _numeric(row.frozen.get('overall_count')) != len(activities):
            return None
        detail_count += len(activities)
        for activity in activities:
            identity = activity.get('activity_id')
            if identity is None:
                identity = activity.get('reference')
            if identity is None:
                return None
            per_activity.setdefault(str(identity), _numeric(activity.get(activity_field)))
    if all(value is not None for value in per_activity.values()):
        return sum(per_activity.values())
    if len(per_activity) == detail_count:
        report_values = [_numeric(row.frozen.get(report_field)) for row in rows]
        if all(value is not None for value in report_values):
            return sum(report_values)
    return None


def _bundle(filters, campus_id=None, live=None, endorsed=None):
    if live is None:
        live = live_metrics(filters, campus_id)
    if endorsed is None:
        endorsed = endorsed_metrics(filters, campus_id)
    return live, endorsed


def _planning_reference(memo, url):
    descriptor = memo.planning_reference if memo else None
    title = descriptor.get('title') if isinstance(descriptor, dict) else descriptor
    title = title or 'Extension Agenda'
    identifier = memo.planning_reference_id if memo else None
    document = memo.planning_reference_document if memo else None
    configured = bool(identifier and document)
    return dict(
        title=title, identifier=identifier, configured=configured,
        verified=bool(memo.planning_verified) if memo else False, url=url,
        label=(f'{title} · identifier {identifier}' if configured
               else f'{title} document and identifier not supplied'),
        note=('Verified planning reference' if configured and memo.planning_verified
              else 'Unverified until the document and identifier are supplied.'))


def comparison_metrics(filters, campus_id=None, live=None, endorsed=None):
    """Targets, commitments and accomplishments compared without mutating either."""
    live, endorsed = _bundle(filters, campus_id, live, endorsed)
    scope_campus = _scope(filters, campus_id)
    memo_year = hub_tracking.memorandum_year()
    memo = CallMemorandum.query.filter(memo_year == filters['year']).order_by(
        CallMemorandum.created_at.desc(), CallMemorandum.id.desc()).first()
    memo_url = url_for('hub.call_detail', call_id=memo.id) if memo else url_for('hub.calls')
    target_value = _numeric(memo.university_target) if memo else None
    target = _source('University activity target', target_value, memo_url,
                     'Missing target is unrecorded, not zero.')

    call_query = ProposalCall.query.filter(hub_tracking.call_cycle() == filters['year'])
    if scope_campus:
        call_query = call_query.filter_by(campus_id=scope_campus)
    by_campus = {}
    for call in call_query.order_by(ProposalCall.id).all():
        by_campus[call.campus_id] = call

    commitments = []
    recorded = []
    for campus in _campuses(filters, scope_campus):
        call = by_campus.get(campus.id)
        value = _numeric(call.campus_commitment) if call else None
        url = url_for('hub.proposals', call_id=call.id) if call else url_for('hub.calls')
        commitments.append(dict(campus=campus.name, campus_id=campus.id, value=value,
                                url=url, note=('Commitment submitted by Coordinator'
                                               if value is not None else 'Commitment not submitted')))
        if value is not None:
            recorded.append(value)
    commitment_sum = sum(recorded) if recorded else None
    difference = (commitment_sum - target_value
                  if commitment_sum is not None and target_value is not None else None)

    accomplishment = endorsed['overall_count']
    vs_target = (accomplishment - target_value
                 if accomplishment is not None and target_value is not None else None)
    vs_commitment = (commitment_sum - accomplishment
                     if commitment_sum is not None and accomplishment is not None else None)
    campus_rows = []
    for row in commitments:
        result = endorsed['campus_counts'].get(row['campus_id'])
        campus_rows.append(dict(
            campus=row['campus'], commitment=row['value'], accomplishment=result,
            difference=(result - row['value']
                        if result is not None and row['value'] is not None else None),
            url=row['url'], note=row['note']))

    approved_value = live['proposals'][1]['value']
    confirmed_ids = [row.id for row in DepartmentProposal.query.filter_by(
        status='confirmed').all()]
    if scope_campus:
        confirmed_ids = [row.id for row in DepartmentProposal.query.filter(
            DepartmentProposal.status == 'confirmed',
            DepartmentProposal.campus_id == scope_campus).all()]
    linked = (HubActivityLink.query.filter(
        HubActivityLink.proposal_id.in_(confirmed_ids)).count() if confirmed_ids else 0)
    activity_url = url_for('hub.activities')
    return dict(
        target=target,
        commitments=commitments,
        commitment_sum=_source('Summed campus commitments', commitment_sum,
                               url_for('hub.calls'),
                               'Only submitted commitments are added; none is zero.'),
        difference=_source('Commitments minus university target', difference,
                           memo_url, 'A positive difference is overachievement, not a cap.'),
        overachievement=difference is not None and difference > 0,
        planning=_planning_reference(memo, memo_url),
        accomplishment=_source('Documented completed activities', accomplishment,
                               url_for('hub_reports.index'),
                               'Current endorsed versions; one activity counted once.'),
        accomplishment_vs_target=_source('Accomplishments minus university target', vs_target,
                                         url_for('hub_reports.index'),
                                         'Only shown when both values are recorded.'),
        commitment_vs_accomplishment=_source('Commitments minus accomplishments', vs_commitment,
                                             url_for('hub_reports.index'),
                                             'Only shown when both values are recorded.'),
        campus_rows=campus_rows,
        proposal_processing=live['proposals'][3],
        awaiting_decision=live['proposals'][2],
        approved_vs_linked=_source('Confirmed proposals / linked activities',
                                   f'{approved_value} / {linked}', activity_url,
                                   'An approved proposal is not itself an accomplished activity.'),
        activity_url=activity_url,
    )


def needs_attention_metrics(filters, campus_id=None, live=None, endorsed=None):
    """Derived gaps, deadlines and history that need a decision or an explanation."""
    live, endorsed = _bundle(filters, campus_id, live, endorsed)
    scope_campus = _scope(filters, campus_id)
    now = local_now()
    incomplete = []
    for row in reports.incomplete_activities(scope_campus, filters['year'],
                                             filters['quarter'] or None):
        event = row['event']
        incomplete.append(dict(
            event_id=event.id,
            campus_id=event.campus_id,
            category=event.category,
            title=event.title,
            reference=hub_tracking.reference_for_activity(event.id),
            reasons=row['reasons'],
            url=url_for('workspace.activity', event_id=event.id)))

    overdue_query = ProposalCall.query.filter(ProposalCall.is_open.is_(True),
                                              ProposalCall.deadline_at.isnot(None),
                                              ProposalCall.deadline_at < now)
    if scope_campus:
        overdue_query = overdue_query.filter_by(campus_id=scope_campus)
    overdue = [_source(row.reference, 'Overdue',
                       url_for('hub.proposals', call_id=row.id),
                       f'Explicit submission deadline {row.deadline_at:%d %b %Y, %I:%M %p}.')
               for row in overdue_query.all()]

    current_ids = {report.campus_id for report in _current_reports(filters, scope_campus)}
    reporting = []
    for campus in _campuses(filters, scope_campus):
        deadline = reports.deadline_for(campus.id, filters['year'],
                                        filters['quarter'] or None)
        reporting.append(dict(
            campus=campus.name,
            value='Endorsed report in scope' if campus.id in current_ids
                  else 'No endorsed report in scope',
            deadline=deadline['label'], reference=deadline['reference'],
            url=url_for('hub_reports.index')))

    deadline = reports.deadline_for(scope_campus, filters['year'], filters['quarter'] or None)
    try:
        from app.services import hub_calendar
        calendar_configured = hub_calendar.is_configured()
    except SQLAlchemyError:
        calendar_configured = False
    unconfigured = [
        _source('Reporting deadline', deadline['label'], url_for('hub_reports.index'),
                deadline['reference'] or 'No dated, referenced deadline recorded.'),
        _source('University calendar', ('Configured' if calendar_configured
                                        else 'University calendar not configured'),
                url_for('hub.activities'),
                'No holiday is counted until a calendar file is supplied.'),
        _source('Retention and private-link expiry', 'Not configured',
                url_for('hub.tracking_list'),
                'No automatic deletion period may be invented.'),
    ]

    follow_up = [dict(label=metric['label'], value=metric['value'], url=metric['url'],
                      note=metric['note']) for metric in live['gaps']]
    for row in incomplete:
        if any('evidence' in reason.lower() or 'form' in reason.lower()
               for reason in row['reasons']):
            follow_up.append(dict(label=row['title'], value='Evidence incomplete',
                                  url=row['url'], note='; '.join(row['reasons'])))

    return dict(
        gaps=list(live['gaps']),
        incomplete=incomplete,
        overdue=overdue,
        reporting_completeness=reporting,
        unconfigured=unconfigured,
        superseded=list(endorsed['superseded']),
        evidence_follow_up=follow_up,
        beneficiary_basis=('Beneficiary figures are encounters unless distinct-person '
                           'evidence exists. Attendance never implies impact, '
                           'satisfaction or service hours.'),
    )


def _percent(part, whole):
    if part is None or not whole:
        return None
    return round(part / whole * 100, 1)


def quarterly_trends(filters, campus_id=None):
    """Q1-Q4 points from the same live and endorsed sources as the overview."""
    scope_campus = _scope(filters, campus_id)
    year = filters['year']
    points = []
    for quarter in (1, 2, 3, 4):
        month = 3 * quarter + 1
        start = date(year, 3 * (quarter - 1) + 1, 1)
        end = date(year + (1 if month == 13 else 0),
                   1 if month == 13 else month, 1) - timedelta(days=1)
        quarter_filters = dict(filters, quarter=quarter, category=None, start=start, end=end)
        live = live_metrics(quarter_filters, scope_campus, include_views=False)
        endorsed = endorsed_metrics(quarter_filters, scope_campus)
        activity_values = {row['label']: row['value'] for row in live['activities']}
        points.append(dict(
            quarter=quarter,
            label=f'Q{quarter} {year}',
            activities=activity_values.get('Activities in scope'),
            conducted=activity_values.get('Conducted activities'),
            verified_presence=activity_values.get('Verified presence records'),
            beneficiaries=endorsed['beneficiary_encounters'],
            endorsed_activities=endorsed['overall_count'],
            endorsed_reports=len(endorsed['reports']),
            url=url_for('workspace.report_results', view='activities', year=year,
                        period='quarterly', segment=quarter, campus_id=scope_campus or '',
                        category=''),
        ))
    return dict(
        points=points,
        basis=('Live activities and verified presence; beneficiaries from current '
               'endorsed and submitted reports. Each measure uses its own scale.'),
    )


def commitment_attainment(filters, campus_id=None, comparison=None):
    """Per-campus endorsed accomplishment as a percentage of the commitment."""
    scope_campus = _scope(filters, campus_id)
    if comparison is None:
        comparison = comparison_metrics(filters, scope_campus)
    rows = []
    for row in comparison['campus_rows']:
        commitment = row['commitment']
        accomplishment = row['accomplishment']
        rows.append(dict(
            campus=row['campus'],
            commitment=commitment,
            accomplishment=accomplishment,
            attainment=_percent(accomplishment, commitment),
            difference=(accomplishment - commitment
                        if isinstance(accomplishment, (int, float))
                        and isinstance(commitment, (int, float)) else None),
            url=row['url'],
        ))
    commitment_sum = _numeric(comparison['commitment_sum']['value'])
    accomplishment = _numeric(comparison['accomplishment']['value'])
    recorded = [row for row in rows if row['attainment'] is not None]
    return dict(
        rows=rows,
        overall=dict(
            commitment=commitment_sum,
            accomplishment=accomplishment,
            attainment=_percent(accomplishment, commitment_sum),
            difference=(accomplishment - commitment_sum
                        if commitment_sum is not None and accomplishment is not None else None),
        ),
        campuses_recorded=len(recorded),
        at_or_above=sum(row['attainment'] >= 100 for row in recorded),
        below=sum(row['attainment'] < 100 for row in recorded),
        basis=('Attainment is endorsed accomplishments divided by the campus commitment; '
               'unrecorded values stay blank.'),
    )


def proposal_funnel(filters, campus_id=None):
    """Proposal stages through linked, conducted and reported activities."""
    scope_campus = _scope(filters, campus_id)
    call_ids = [row.id for row in ProposalCall.query.filter(hub_tracking.call_cycle() == filters['year'])]
    proposal_query = DepartmentProposal.query.filter(
        DepartmentProposal.call_id.in_(call_ids or [-1]))
    if scope_campus:
        proposal_query = proposal_query.filter_by(campus_id=scope_campus)
    proposals = proposal_query.all()
    recorded_ids = {row.id for row in proposals}
    decided_ids = {row.id for row in proposals if row.decided_at}
    confirmed_ids = {row.id for row in proposals if row.status == 'confirmed'}

    links = (HubActivityLink.query.filter(
        HubActivityLink.proposal_id.in_(confirmed_ids or [-1])).all())
    linked_ids = {row.proposal_id for row in links}
    event_ids = {row.event_id for row in links}
    ended_ids = {row.id for row in Event.query.filter(
        Event.id.in_(event_ids or [-1]), Event.lifecycle_status == 'approved',
        Event.end_date.isnot(None), Event.end_date <= local_now()).all()}
    conducted_ids = {row.proposal_id for row in links if row.event_id in ended_ids}

    report_query = HubReport.query.filter(
        HubReport.year == filters['year'],
        HubReport.status.in_(('endorsed', 'submitted')))
    if scope_campus:
        report_query = report_query.filter_by(campus_id=scope_campus)
    if filters['quarter']:
        report_query = report_query.filter_by(quarter=filters['quarter'])
    report_ids = [row.id for row in report_query.all()]
    reported_event_ids = {row[0] for row in HubReportItem.query.filter(
        HubReportItem.report_id.in_(report_ids or [-1])).with_entities(
            HubReportItem.activity_id).distinct().all()}
    reported_ids = {row.proposal_id for row in links if row.event_id in reported_event_ids}

    proposal_url = url_for('hub.proposals')
    activity_url = url_for('hub.activities')
    report_url = url_for('workspaces.reports', tab='reports', year=filters['year'],
                         quarter=filters['quarter'], campus_id=scope_campus or '')
    stages = [
        dict(key='recorded', label='Proposals recorded', count=len(recorded_ids),
             rate=None, url=proposal_url),
        dict(key='decided', label='Proposals decided', count=len(decided_ids),
             rate=_percent(len(decided_ids), len(recorded_ids)), url=proposal_url),
        dict(key='confirmed', label='Proposals confirmed', count=len(confirmed_ids),
             rate=_percent(len(confirmed_ids), len(decided_ids)), url=proposal_url),
        dict(key='linked', label='Linked to an activity', count=len(linked_ids),
             rate=_percent(len(linked_ids), len(confirmed_ids)), url=activity_url),
        dict(key='conducted', label='Proposal delivered', count=len(conducted_ids),
             rate=_percent(len(conducted_ids), len(linked_ids)), url=activity_url),
        dict(key='reported', label='In a report in scope', count=len(reported_ids),
             rate=_percent(len(reported_ids), len(conducted_ids)), url=report_url),
    ]
    return dict(
        stages=stages,
        overall_rate=_percent(len(reported_ids), len(recorded_ids)),
        basis=('Each stage counts proposals. The final stage counts confirmed proposals '
               'with at least one activity in an endorsed or submitted report for the period.'),
    )


def overview_metrics(filters, campus_id=None, live=None, endorsed=None):
    """Headline live and endorsed values with results by each requested dimension."""
    live, endorsed = _bundle(filters, campus_id, live, endorsed)
    comparison = comparison_metrics(filters, campus_id, live=live, endorsed=endorsed)
    needs = needs_attention_metrics(filters, campus_id, live=live, endorsed=endorsed)
    endorsed_url = url_for('hub_reports.index')
    return dict(
        headline=[
            comparison['accomplishment'],
            comparison['target'],
            _source('Beneficiary encounters', endorsed['beneficiary_encounters'],
                    endorsed_url, 'Encounters unless distinct-person evidence exists.'),
            _source('Distinct-person evidence recorded',
                    endorsed['distinct_person_supported'], endorsed_url,
                    'Only recorded evidence supports a distinct-person claim.'),
        ],
        live=live,
        endorsed=endorsed,
        category_groups=_grouped_category_counts(
            {row['code']: row['count'] for row in endorsed['category_totals']}),
        overall_count=endorsed['overall_count'],
        results_by=[
            ('Campus', live['groups'][0][1], live['groups'][0][2]),
            ('Category', live['groups'][1][1], live['groups'][1][2]),
            ('Sustainable Development Goal', live['groups'][2][1], live['groups'][2][2]),
            ('Sex', live['groups'][3][1], live['groups'][3][2]),
            ('Implementing unit', live['unit_groups'], url_for('hub.activities')),
            ('Reporting period', live['period_groups'], endorsed_url),
        ],
        coverage=live['coverage'],
        reporting_completeness=needs['reporting_completeness'],
        beneficiary_basis=needs['beneficiary_basis'],
    )


def analytics_views(filters, campus_id=None, live=None, endorsed=None):
    """The three named views. Every number keeps its scoped source link."""
    live, endorsed = _bundle(filters, campus_id, live, endorsed)
    return dict(
        overview=overview_metrics(filters, campus_id, live=live, endorsed=endorsed),
        comparisons=comparison_metrics(filters, campus_id, live=live, endorsed=endorsed),
        needs_attention=needs_attention_metrics(filters, campus_id, live=live,
                                                endorsed=endorsed),
    )
