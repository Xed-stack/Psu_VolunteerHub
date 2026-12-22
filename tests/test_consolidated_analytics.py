"""Phase A analytics views, category totals, dedupe and tracking-state checks."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from threading import Barrier
from pathlib import Path

import pytest
from flask import g, render_template_string

from app import create_app
from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.user import User
from app.models.simple_hub import (ActivityEvidenceDecision, CallMemorandum, ProposalCall, DepartmentProposal,
                                   HubActivityLink, HubReport, HubReportItem)
from app.services import hub_analytics, hub_categories, hub_reports as reports, hub_tracking


@pytest.fixture
def app(tmp_path):
    instance = create_app('testing')
    instance.config['PRIVATE_UPLOAD_FOLDER'] = str(tmp_path)
    instance.config['SERVER_NAME'] = 'localhost'
    with instance.app_context():
        db.create_all()
        campuses = Campus.query.order_by(Campus.id).limit(2).all()
        users = {}
        for key, role, campus_id in (('director', 'director', campuses[0].id),
                                     ('coordinator_a', 'coordinator', campuses[0].id),
                                     ('coordinator_b', 'coordinator', campuses[1].id),
                                     ('volunteer', 'volunteer', campuses[0].id)):
            user = User(name=key, email=f'{key}@test.com', role=role,
                        campus_id=campus_id, sex='male')
            user.set_password('a-strong-password')
            db.session.add(user)
            db.session.flush()
            users[key] = user.id
        db.session.commit()
        instance.extra = dict(users=users, campus_a=campuses[0].id,
                              campus_b=campuses[1].id)
        yield instance


def login(client, app, key):
    g.pop('_login_user', None)
    user = db.session.get(User, app.extra['users'][key])
    with client.session_transaction() as session:
        session['_user_id'] = str(user.id)
        session['_fresh'] = True
        session['auth_version'] = user.auth_version
    return client


def entries(*codes):
    return [dict(group=code.split('-', 1)[0], code=code,
                 label=hub_categories.LABELS[code]) for code in codes]


def make_report(app, campus_id, ref, event, codes=(), status='endorsed',
                quarter=4, scope='quarterly', supersedes_id=None):
    report = HubReport(reference=ref, version=1, campus_id=campus_id, year=2026,
                       quarter=quarter, scope=scope, title=ref, status=status,
                       activity_ids=[event.id], supersedes_id=supersedes_id,
                       expected={'beneficiaries': '100'},
                       actual={'reported_volunteers': '12'})
    db.session.add(report)
    db.session.flush()
    db.session.add(HubReportItem(
        report_id=report.id, activity_id=event.id, category='Health', conducted=True,
        category_codes=entries(*codes), beneficiary_encounters=5,
        distinct_person_supported=False,
        evidence_versions={'terminal_report': {'name': 'evidence.pdf'}}))
    db.session.commit()
    report.frozen = reports.build_frozen(report)
    db.session.commit()
    return report


def make_flow(app, campus_id=None, ref='a', commitment=12, target=10, codes=()):
    campus_id = campus_id or app.extra['campus_a']
    memo = CallMemorandum(
        reference=f'MEM-{ref}', title='Call', target_campuses=[campus_id],
        document={'name': 'call.pdf', 'path': 'proposal.pdf'}, status='released',
        year=2026, university_target=target,
        planning_reference={'title': 'Extension Agenda'},
        planning_reference_id='EA-2026',
        planning_reference_document={'name': 'agenda.pdf'}, planning_verified=True)
    call = ProposalCall(reference=f'CALL-{ref}', campus_id=campus_id,
                        public_token=f'x-{ref}', is_open=True, year=2026,
                        campus_commitment=commitment,
                        opens_at=datetime.utcnow() - timedelta(days=5),
                        deadline_at=datetime.utcnow() + timedelta(days=5))
    db.session.add_all([memo, call])
    db.session.flush()
    proposal = DepartmentProposal(
        reference=f'DP-{ref}', version=1, call_id=call.id, campus_id=campus_id,
        department_name='Office', proponent='P', contact='c', email='a@b.c',
        receipt_token=f'r-{ref}', status='confirmed',
        submitted_at=datetime.utcnow() - timedelta(days=2),
        decided_at=datetime.utcnow() - timedelta(days=1),
        document={'name': 'proposal.pdf', 'path': 'proposal.pdf'})
    db.session.add(proposal)
    event = Event(title=f'Completed outreach {ref}', description='Activity.',
                  date=datetime(2026, 11, 10, 9, 0), end_date=datetime(2026, 11, 11, 17, 0),
                  slots=10, category='Health', campus_id=campus_id,
                  lifecycle_status='approved')
    db.session.add(event)
    db.session.flush()
    folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'milestones'
    folder.mkdir(exist_ok=True)
    (folder / 'evidence.pdf').write_bytes(b'%PDF-1.4 sample')
    upload = Milestone(event_id=event.id, filename='evidence.pdf',
                       upload_path='milestones/evidence.pdf', category='terminal_report')
    db.session.add(upload)
    db.session.flush()
    db.session.add(ActivityEvidenceDecision(activity_id=event.id, kind='terminal_report',
        status='required', document=dict(milestone_id=upload.id, name=upload.filename,
                                         verified_at=datetime.utcnow().isoformat())))
    registration = Registration(event_id=event.id, user_id=app.extra['users']['volunteer'],
                                status='completed')
    db.session.add(registration)
    db.session.flush()
    db.session.add(Attendance(registration_id=registration.id, event_id=event.id,
                               user_id=app.extra['users']['volunteer'], status='present'))
    hub_categories.set_categories(event.id, codes)
    link = HubActivityLink(reference=f'ACT-{ref}', event_id=event.id,
                           proposal_id=proposal.id, proposal_version=1,
                           campus_id=campus_id, unit='Office')
    db.session.add(link)
    db.session.commit()
    report = make_report(app, campus_id, f'QR-{ref}', event, codes)
    return dict(memo=memo, call=call, proposal=proposal, event=event,
                link=link, report=report)


def filters_for(app, campus_id=None, quarter=4):
    return hub_analytics.parse_filters({'year': '2026', 'quarter': str(quarter),
                                        'campus_id': str(campus_id or app.extra['campus_a'])})


def test_three_named_views_render_with_source_links(app):
    with app.app_context():
        data = make_flow(app, codes=('69-1',))
        filters = filters_for(app)
        views = hub_analytics.analytics_views(filters, app.extra['campus_a'])
        assert set(views) == {'overview', 'comparisons', 'needs_attention'}
        assert views['overview']['overall_count'] == 1
        for metric in views['overview']['headline'] + views['overview']['live']['gaps']:
            assert metric['url']
        assert views['comparisons']['target']['value'] == 10
        assert views['needs_attention']['beneficiary_basis']

        coordinator = login(app.test_client(), app, 'coordinator_a')
        overview = coordinator.get('/hub/analytics?year=2026&quarter=4')
        assert overview.status_code == 302
        assert '/workspaces/reports?tab=analytics' in overview.location
        screen = coordinator.get(overview.location)
        assert screen.status_code == 200 and b'Analytics' in screen.data
        data = coordinator.get('/api/v1/workspaces/analytics?year=2026&quarter=4').json
        assert data['endorsed']['activities'] == 1
        assert data['annual']['metrics'][0]['value'] == 10
        assert data['attention']['queue_url']

        other = login(app.test_client(), app, 'coordinator_b')
        assert other.get('/api/v1/workspaces/analytics?year=2026&quarter=4').json[
            'endorsed']['activities'] is None
        assert login(app.test_client(), app, 'volunteer').get('/hub/analytics').status_code == 403
        assert login(app.test_client(), app, 'director').get(
            '/api/v1/workspaces/analytics?year=2026&quarter=4').status_code == 200


def test_category_totals_separate_with_one_overall_count(app):
    with app.app_context():
        make_flow(app, codes=('69-1', '69-2', '69-3', '82-1'))
        filters = filters_for(app)
        views = hub_analytics.analytics_views(filters, app.extra['campus_a'])
        totals = {row['code']: row['count']
                  for row in views['overview']['endorsed']['category_totals']}
        assert totals == {'69-1': 1, '69-2': 1, '69-3': 1, '82-1': 1}
        groups = {row['group']: row for row in views['overview']['category_groups']}
        assert groups['69']['total'] == 3 and groups['82']['total'] == 1
        assert groups['69']['codes'][0]['code'] == '69-1'
        assert views['overview']['overall_count'] == 1
        assert views['comparisons']['accomplishment']['value'] == 1


def test_saving_categories_keeps_existing_codes_without_duplicate_rows(app):
    with app.app_context():
        event = make_flow(app, codes=('69-1', '69-2'))['event']
        hub_categories.set_categories(event.id, ['69-1', '82-2', '69-1'])
        db.session.commit()
        assert hub_categories.codes_for(event.id) == ['69-1', '82-2']


def test_quarterly_reference_includes_quarter_before_uniqueness_check(app):
    with app.app_context():
        first = HubReport(reference='QR-Q4-2026-0001', campus_id=app.extra['campus_a'],
            year=2026, quarter=4, scope='quarterly', title='Existing')
        db.session.add(first)
        db.session.commit()
        assert hub_tracking.next_reference(HubReport, 'QR-Q4', year=2026) == 'QR-Q4-2026-0002'


def test_reference_allocation_serializes_independent_transactions(tmp_path, monkeypatch):
    from config import TestingConfig

    database = (tmp_path / 'references.sqlite').as_posix()
    monkeypatch.setattr(TestingConfig, 'SQLALCHEMY_DATABASE_URI', 'sqlite:///' + database)
    instance = create_app('testing')
    with instance.app_context():
        campus_id = Campus.query.order_by(Campus.id).first().id
    start = Barrier(2)

    def create_report():
        with instance.app_context():
            start.wait(timeout=5)
            reference = hub_tracking.next_reference(HubReport, 'QR-Q4', year=2026)
            db.session.add(HubReport(reference=reference, campus_id=campus_id,
                year=2026, quarter=4, title='Concurrent report'))
            db.session.commit()
            return reference

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert set(workers.map(lambda _: create_report(), range(2))) == {
            'QR-Q4-2026-0001', 'QR-Q4-2026-0002'}


def test_superseded_and_overlapping_reports_count_once(app):
    with app.app_context():
        data = make_flow(app, codes=('69-1',))
        # A corrected version supersedes the first; an annual report reuses the activity.
        old = data['report']
        new = make_report(app, app.extra['campus_a'], 'QR-a-v2', data['event'],
                          codes=('69-1',), supersedes_id=old.id)
        old.status = 'superseded'
        annual = make_report(app, app.extra['campus_a'], 'AR-a', data['event'],
                             codes=('69-1',), quarter=4, scope='annual')
        db.session.commit()
        filters = filters_for(app)
        endorsed = hub_analytics.endorsed_metrics(filters, app.extra['campus_a'])
        assert endorsed['overall_count'] == 1
        assert endorsed['totals'] == {'Health': 1}
        assert {row['value'] for row in endorsed['superseded']} == {'Superseded'}
        assert not any(row['label'].startswith(old.reference + ' ')
                       for row in endorsed['reports'])
        assert any(new.reference in row['label'] for row in endorsed['reports'])
        assert any(annual.reference in row['label'] for row in endorsed['reports'])
        assert {row['code']: row['count'] for row in endorsed['category_totals']} == {'69-1': 1}


def test_overlapping_report_categories_merge_for_same_activity(app):
    with app.app_context():
        data = make_flow(app, codes=('69-1',))
        make_report(app, app.extra['campus_a'], 'AR-extra-category', data['event'],
                    codes=('82-2',), quarter=4, scope='annual')
        endorsed = hub_analytics.endorsed_metrics(
            filters_for(app), app.extra['campus_a'])
        assert {row['code'] for row in endorsed['category_totals']} == {'69-1', '82-2'}


def test_consolidation_exports_share_deduplicated_activity_detail(app):
    from openpyxl import load_workbook

    with app.app_context():
        original = make_flow(app, codes=('69-1',))
        event = original['event']
        event.title = '=1+2'
        annual = make_report(app, app.extra['campus_a'], 'AR-overlap', event,
                             codes=('82-2',), quarter=None, scope='annual')
        consolidation = reports.build_consolidation([annual, original['report']], 2026)
        db.session.commit()
        saved = consolidation.frozen
        assert saved['reference'] == consolidation.reference
        assert saved['overall_count'] == 1
        assert saved['beneficiary_encounters'] == 5
        assert saved['attendance_verified'] == 1
        assert saved['reported_volunteers'] is None
        assert saved['activities'][0]['categories'] == ['69-1', '82-2']
        assert len(saved['evidence_index']) == 1
        from pypdf import PdfReader
        appendix = PdfReader(reports.export_pdf(saved)).pages[-1].extract_text().split('Activity appendix')[1]
        assert 'Campus' in appendix and saved['activities'][0]['campus'] in appendix
        book = load_workbook(reports.export_xlsx(saved))
        assert book['Activities'].max_row == 2
        assert book['Activities']['A2'].value == '=1+2'
        assert book['Activities']['A2'].data_type == 's'
        assert book['Activities']['J2'].value == '69-1, 82-2'
        assert book['Campus Comparison']['B2'].value == 1
        assert book['Categories'].max_row == 3
        assert book['Means of Verification'].max_row == 2


def test_missing_values_unrecorded_and_overachievement_not_clamped(app):
    with app.app_context():
        data = make_flow(app, commitment=None, target=None, codes=('69-1',))
        filters = filters_for(app)
        comparison = hub_analytics.comparison_metrics(filters, app.extra['campus_a'])
        assert comparison['target']['value'] is None
        assert comparison['commitment_sum']['value'] is None
        assert comparison['difference']['value'] is None
        assert comparison['overachievement'] is False
        page = login(app.test_client(), app, 'coordinator_a').get(
            '/api/v1/workspaces/analytics?year=2026&quarter=0').json
        assert page['annual']['metrics'][0]['value'] is None
        assert page['annual']['metrics'][1]['value'] is None

        data['memo'].university_target = 10
        data['call'].campus_commitment = 12
        db.session.commit()
        comparison = hub_analytics.comparison_metrics(filters, app.extra['campus_a'])
        assert comparison['target']['value'] == 10
        assert comparison['commitment_sum']['value'] == 12
        assert comparison['difference']['value'] == 2
        assert comparison['overachievement'] is True
        data = login(app.test_client(), app, 'coordinator_a').get(
            '/api/v1/workspaces/analytics?year=2026&quarter=0').json
        assert [metric['value'] for metric in data['annual']['metrics'][:2]] == [10, 12]


def test_tracking_state_and_component_rules(app):
    with app.app_context():
        data = make_flow(app, codes=('69-1',))
        call = data['call']
        state = hub_tracking.tracking_state(call)
        assert state['stage'] == 'Open for Submission'
        assert state['responsible'] == 'department'
        assert state['overdue'] is False and state['deadline'] is not None
        assert state['history'] == []
        hub_tracking.record_action(call.reference, 1, 'opened',
                                   'Opened campus submission period',
                                   actor_label='Director')
        db.session.flush()
        state = hub_tracking.tracking_state(call)
        assert len(state['history']) == 1
        assert state['history'][0]['action'] == 'Opened campus submission period'
        assert state['waiting_since'] == state['history'][0]['created_at']
        assert 'Approval' not in state['next_action']
        strip = ("{% import 'hub/components.html' as c %}"
                 "{{ c.tracking_strip('CALL-a', state) }}")
        with app.test_request_context('/'):
            rendered = render_template_string(strip, state=state)
        assert 'Current stage' in rendered and 'Open for Submission' in rendered
        assert 'Actor, time, action and revision history' in rendered
        assert 'Revision 1' in rendered
        assert 'Opening a submission period does not record approval.' in rendered
        assert 'Overdue' not in rendered

        call.deadline_at = datetime.utcnow() - timedelta(days=1)
        db.session.commit()
        state = hub_tracking.tracking_state(call)
        assert state['overdue'] is True
        with app.test_request_context('/'):
            assert 'Overdue' in render_template_string(strip, state=state)
        call.is_open = False
        db.session.commit()
        assert hub_tracking.tracking_state(call)['overdue'] is False


def annual_filters(app, campus_id=None):
    args = {'year': '2026', 'quarter': '0'}
    if campus_id:
        args['campus_id'] = str(campus_id)
    return hub_analytics.parse_filters(args)


def test_quarterly_trends_use_conducted_activities_and_leave_unrecorded_quarters_blank(app):
    with app.app_context():
        def points(campus_id):
            data = hub_analytics.quarterly_trends(annual_filters(app), campus_id)
            return data, {point['quarter']: point for point in data['points']}

        _, before = points(app.extra['campus_a'])
        make_flow(app, ref='q4', codes=('69-1',))
        trends, quarters = points(app.extra['campus_a'])
        assert [point['label'] for point in trends['points']] == [
            'Q1 2026', 'Q2 2026', 'Q3 2026', 'Q4 2026']
        assert quarters[4]['activities'] == before[4]['activities'] + 1
        assert quarters[4]['conducted'] == before[4]['conducted'] + 1
        assert quarters[4]['verified_presence'] == before[4]['verified_presence'] + 1
        assert quarters[4]['beneficiaries'] == (before[4]['beneficiaries'] or 0) + 5
        assert before[4]['endorsed_activities'] is None
        assert quarters[4]['endorsed_activities'] == 1
        assert quarters[4]['endorsed_reports'] == before[4]['endorsed_reports'] + 1
        # The flow's November activity and Q4 report leave Q1-Q3 untouched.
        for quarter in (1, 2, 3):
            assert quarters[quarter]['activities'] == before[quarter]['activities']
            assert quarters[quarter]['conducted'] == before[quarter]['conducted']
            assert quarters[quarter]['verified_presence'] == before[quarter]['verified_presence']
            assert quarters[quarter]['beneficiaries'] == before[quarter]['beneficiaries']
            assert quarters[quarter]['endorsed_reports'] == before[quarter]['endorsed_reports']
        assert all(point['url'] for point in trends['points'])
        assert 'Each measure uses its own scale' in trends['basis']

        _, other = points(app.extra['campus_b'])
        assert other[4]['conducted'] == 0
        assert other[4]['beneficiaries'] is None
        assert other[4]['endorsed_reports'] == 0


def test_commitment_attainment_is_per_campus_and_missing_commitment_stays_blank(app):
    with app.app_context():
        name_a = db.session.get(Campus, app.extra['campus_a']).name
        name_b = db.session.get(Campus, app.extra['campus_b']).name
        make_flow(app, ref='attained', commitment=12, codes=('69-1',))
        make_flow(app, campus_id=app.extra['campus_b'], ref='missing',
                  commitment=None, codes=('82-1',))
        attainment = hub_analytics.commitment_attainment(annual_filters(app))
        rows = {row['campus']: row for row in attainment['rows']}
        assert rows[name_a]['commitment'] == 12
        assert rows[name_a]['accomplishment'] == 1
        assert rows[name_a]['attainment'] == 8.3
        assert rows[name_a]['difference'] == -11
        assert rows[name_b]['commitment'] is None
        assert rows[name_b]['accomplishment'] == 1
        assert rows[name_b]['attainment'] is None
        assert rows[name_b]['difference'] is None
        assert attainment['overall'] == {'commitment': 12, 'accomplishment': 2,
                                         'attainment': 16.7, 'difference': -10}
        assert attainment['campuses_recorded'] == 1
        assert attainment['at_or_above'] == 0
        assert attainment['below'] == 1
        assert 'unrecorded values stay blank' in attainment['basis']


def test_proposal_funnel_reports_each_stage_and_empty_year(app):
    with app.app_context():
        make_flow(app, ref='funnel', codes=('69-1',))
        funnel = hub_analytics.proposal_funnel(filters_for(app))
        assert {stage['key']: stage['count'] for stage in funnel['stages']} == {
            'recorded': 1, 'decided': 1, 'confirmed': 1,
            'linked': 1, 'conducted': 1, 'reported': 1}
        rates = {stage['key']: stage['rate'] for stage in funnel['stages']}
        assert rates['recorded'] is None
        assert {rates[key] for key in ('decided', 'confirmed', 'linked',
                                       'conducted', 'reported')} == {100.0}
        assert funnel['overall_rate'] == 100.0
        assert all(stage['url'] for stage in funnel['stages'])
        assert 'Each stage counts proposals' in funnel['basis']

        empty = hub_analytics.proposal_funnel(hub_analytics.parse_filters(
            {'year': '2025', 'quarter': '4',
             'campus_id': str(app.extra['campus_a'])}))
        assert [stage['count'] for stage in empty['stages']] == [0, 0, 0, 0, 0, 0]
        assert all(stage['rate'] is None for stage in empty['stages'])
        assert empty['overall_rate'] is None


def test_analytics_api_exposes_trends_attainment_and_funnel(app):
    with app.app_context():
        make_flow(app, ref='api', commitment=12, codes=('69-1',))
        client = login(app.test_client(), app, 'director')
        data = client.get('/api/v1/workspaces/analytics?year=2026&quarter=4').json
        assert [point['quarter'] for point in data['trends']['points']] == [1, 2, 3, 4]
        assert data['trends']['points'][3]['conducted'] == 1
        assert data['trends']['points'][3]['beneficiaries'] == 5
        assert data['attainment']['overall'] == {'commitment': 12, 'accomplishment': 1,
                                                 'attainment': 8.3, 'difference': -11}
        stages = {stage['key']: stage['count'] for stage in data['funnel']['stages']}
        assert stages['recorded'] == 1 and stages['reported'] == 1
        assert data['funnel']['overall_rate'] == 100.0


def test_attention_links_to_campus_drafts_without_exposing_them_to_director(app):
    with app.app_context():
        flow = make_flow(app, ref='attention')
        report = flow['report']
        report.status = 'draft'
        db.session.commit()
        path = '/api/v1/workspaces/analytics?view=needs_attention&year=2026'
        coordinator = login(app.test_client(), app, 'coordinator_a')
        response = coordinator.get(f'{path}&quarter=4')
        assert response.status_code == 200
        findings = response.json['attention']['findings']
        draft = next(row for row in findings if row['reference'] == 'QR-attention v1')
        assert draft['priority'] == 'medium'
        assert coordinator.get(draft['url']).status_code in (200, 302)
        assert all(row['reference'] != draft['reference'] for row in
                   coordinator.get(f'{path}&quarter=3').json['attention']['findings'])
        director = login(app.test_client(), app, 'director')
        findings = director.get(f"{path}&quarter=4&campus_id={app.extra['campus_a']}").json['attention']['findings']
        assert all(row['reference'] != draft['reference'] for row in findings)
        assert any(row['reference'] == 'Q4 2026 report coverage' for row in findings)


def test_strict_approval_coverage_and_reference_sequence(app):
    with app.app_context():
        data = make_flow(app, codes=('69-1',))
        from app.models.simple_hub import ProposalMasterlist, ProposalMasterlistItem
        masterlist = ProposalMasterlist(reference='ML-1', call_id=data['call'].id,
                                        campus_id=app.extra['campus_a'], status='endorsed')
        db.session.add(masterlist)
        db.session.flush()
        db.session.add(ProposalMasterlistItem(masterlist_id=masterlist.id,
                                              proposal_id=data['proposal'].id,
                                              proposal_version=1))
        db.session.commit()
        assert hub_tracking.coverage(masterlist)['complete'] is False
        from app.models.simple_hub import ApprovalRecord
        db.session.add(ApprovalRecord(masterlist_id=masterlist.id,
                                      proposal_id=data['proposal'].id,
                                      approval_identifier='APP-1',
                                      decision_date=datetime.utcnow().date(),
                                      covered_revision=1,
                                      document={'name': 'authority.pdf'}))
        db.session.commit()
        assert hub_tracking.coverage(masterlist)['complete'] is True
        assert hub_tracking.coverage(masterlist, strict=True)['complete'] is False
        record = ApprovalRecord.query.filter_by(masterlist_id=masterlist.id).first()
        record.approving_authority = 'Office of the Chancellor'
        db.session.commit()
        assert hub_tracking.coverage(masterlist, strict=True)['complete'] is True
        reference = hub_tracking.next_reference(HubReport, 'QR', year=2026)
        assert reference.startswith('QR-2026-')
        assert reference not in {data['report'].reference}
        seeded = [HubReport(reference=f'TEST-2026-{number:04d}',
            campus_id=app.extra['campus_a'], year=2026, quarter=4,
            scope='quarterly', title='Reference') for number in (1, 2, 3, 4)]
        db.session.add_all(seeded)
        db.session.commit()
        assert hub_tracking.next_reference(HubReport, 'TEST', year=2026) == 'TEST-2026-0005'
