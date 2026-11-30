"""Focused schema checks for the additive consolidated-design fields.

Uses only freshly created in-memory SQLite databases. No configured, preview,
production or throwaway on-disk database is opened here.
"""
from datetime import date, datetime

import pytest
from sqlalchemy import create_engine, inspect, text

from app import create_app
from app.models import db
from app.models.event import Campus, Event  # noqa: F401 (register metadata)
from app.models.user import User  # noqa: F401 (register metadata)
from app.models.simple_hub import (REPORT_STATUSES, ApprovalRecord, CallMemorandum,
                                   DepartmentProposal, HubActivityLink, HubReport,
                                   HubReportItem, ProposalCall)
from app.simple_hub_migration import migrate_consolidated_design

LEGACY_DDL = (
    'CREATE TABLE campuses (id INTEGER PRIMARY KEY, name TEXT)',
    'CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT)',
    'CREATE TABLE events (id INTEGER PRIMARY KEY, title TEXT)',
    'CREATE TABLE hub_call_memoranda (id INTEGER PRIMARY KEY, reference TEXT, version INTEGER, '
    'created_at DATETIME, title TEXT, target_campuses JSON, document JSON, status TEXT, '
    'planning_reference_title TEXT, planning_reference_identifier TEXT, '
    'university_activity_target INTEGER)',
    'CREATE TABLE hub_proposal_calls (id INTEGER PRIMARY KEY, reference TEXT, version INTEGER, '
    'created_at DATETIME, campus_id INTEGER, public_token TEXT, commitment INTEGER)',
    'CREATE TABLE hub_department_proposals (id INTEGER PRIMARY KEY, reference TEXT, '
    'version INTEGER, created_at DATETIME, call_id INTEGER, campus_id INTEGER, '
    'department_name TEXT, proponent TEXT, contact TEXT, document JSON, status TEXT, '
    'receipt_token TEXT, submitted_at DATETIME, correction_deadline DATETIME)',
    'CREATE TABLE hub_masterlists (id INTEGER PRIMARY KEY, reference TEXT, version INTEGER, '
    'created_at DATETIME, call_id INTEGER, campus_id INTEGER, status TEXT)',
    'CREATE TABLE hub_approval_records (id INTEGER PRIMARY KEY, masterlist_id INTEGER, '
    'proposal_id INTEGER, approval_reference TEXT, approval_date DATE, created_at DATETIME, '
    'proposal_version INTEGER)',
    'CREATE TABLE hub_activity_links (id INTEGER PRIMARY KEY, reference TEXT, event_id INTEGER, '
    'proposal_id INTEGER, proposal_version INTEGER, campus_id INTEGER, created_at DATETIME, '
    'cycle_year INTEGER)',
    'CREATE TABLE hub_masterlist_items (id INTEGER PRIMARY KEY, masterlist_id INTEGER, '
    'proposal_id INTEGER, proposal_version INTEGER)',
    'CREATE TABLE hub_evidence_templates (id INTEGER PRIMARY KEY, kind TEXT, title TEXT, '
    'version INTEGER, document JSON, is_active BOOLEAN, created_at DATETIME)',
    'CREATE TABLE hub_reports (id INTEGER PRIMARY KEY, reference TEXT, version INTEGER, '
    'campus_id INTEGER, year INTEGER, title TEXT, status TEXT, activity_ids JSON, '
    'form_statuses JSON, expected JSON, actual JSON, created_at DATETIME)',
    'CREATE TABLE hub_report_items (id INTEGER PRIMARY KEY, report_id INTEGER, activity_id INTEGER, '
    'category TEXT, conducted BOOLEAN, participated BOOLEAN, evidence_versions JSON, '
    'indicator_codes JSON)',
    'CREATE TABLE hub_report_exports (id INTEGER PRIMARY KEY, report_id INTEGER, format TEXT, '
    'created_at DATETIME)',
    'CREATE TABLE hub_workflow_actions (id INTEGER PRIMARY KEY, reference TEXT, version INTEGER, '
    'stage TEXT, action TEXT, created_at DATETIME)',
)

LEGACY_ROWS = (
    "INSERT INTO hub_call_memoranda (id, reference, version, created_at, title, target_campuses, "
    "document, status, planning_reference_title, planning_reference_identifier, "
    "university_activity_target) VALUES (1, 'MEM-OLD', 1, '2026-01-01', 'Old call', '[]', '{}', "
    "'released', 'Extension Agenda', 'AGENDA-OLD', 10)",
    "INSERT INTO hub_proposal_calls (id, reference, version, created_at, campus_id, public_token, "
    "commitment) VALUES (1, 'CALL-OLD', 1, '2026-01-01', 1, 'token-old', 3)",
    "INSERT INTO hub_department_proposals (id, reference, version, created_at, call_id, campus_id, "
    "department_name, proponent, contact, document, status, receipt_token, submitted_at, "
    "correction_deadline) VALUES (1, 'DP-OLD', 1, '2026-01-01', 1, 1, 'Old office', 'Proponent', "
    "'contact', '{}', 'submitted', 'receipt-old', '2026-01-01', '2026-12-01 00:00:00')",
    "INSERT INTO hub_approval_records (id, masterlist_id, proposal_id, approval_reference, "
    "approval_date, created_at, proposal_version) VALUES (1, 1, 1, 'APPROVAL-OLD', "
    "'2026-11-01', '2026-11-01 00:00:00', 1)",
    "INSERT INTO hub_activity_links (id, reference, event_id, proposal_id, proposal_version, "
    "campus_id, created_at, cycle_year) VALUES (1, 'ACT-OLD', 1, 1, 1, 1, "
    "'2026-01-01 00:00:00', 2026)",
    "INSERT INTO hub_reports (id, reference, version, campus_id, year, title, status, "
    "activity_ids, form_statuses, expected, actual, created_at) VALUES (1, 'QR-OLD', 1, 1, 2026, "
    "'Old report', 'endorsed', '[1]', '{}', '{}', '{}', '2026-01-01 00:00:00')",
    "INSERT INTO hub_report_items (id, report_id, activity_id, category, conducted, participated, "
    "evidence_versions, indicator_codes) VALUES (1, 1, 1, 'Old category', 1, 0, '{}', "
    "'[\"69-1\"]')",
)


@pytest.fixture
def app(tmp_path):
    instance = create_app('testing')
    instance.config['PRIVATE_UPLOAD_FOLDER'] = str(tmp_path)
    with instance.app_context():
        db.create_all()
        yield instance


def legacy_engine():
    engine = create_engine('sqlite:///:memory:')
    with engine.begin() as connection:
        for statement in LEGACY_DDL + LEGACY_ROWS:
            connection.exec_driver_sql(statement)
    return engine


def columns(engine, table):
    return {column['name'] for column in inspect(engine).get_columns(table)}


def scalar(engine, statement):
    with engine.connect() as connection:
        return connection.execute(text(statement)).scalar()


def test_contract_fields_persist_with_unconfigured_defaults(app):
    memo = CallMemorandum(reference='MEM-NEW', title='New call', target_campuses=[],
                          document={'path': 'memo.pdf'}, status='draft')
    call = ProposalCall(reference='CALL-NEW', campus_id=1, public_token='new-token')
    proposal = DepartmentProposal(reference='DP-NEW', call_id=1, campus_id=1,
                                  department_name='Office', proponent='P', contact='C',
                                  document={'path': 'p.pdf'}, status='submitted',
                                  receipt_token='new-receipt')
    record = ApprovalRecord(masterlist_id=1, proposal_id=1)
    link = HubActivityLink(reference='ACT-NEW', event_id=1, proposal_id=1,
                           proposal_version=1, campus_id=1)
    report = HubReport(reference='QR-NEW', campus_id=1, year=2026, title='Report')
    item = HubReportItem(report_id=1, activity_id=1, category='Category')
    db.session.add_all((memo, call, proposal, record, link, report, item))
    db.session.flush()

    assert memo.year is None and memo.university_target is None
    assert memo.planning_reference is None and memo.planning_reference_id is None
    assert memo.planning_verified is False
    assert call.campus_commitment is None
    assert proposal.college is None and proposal.department is None
    assert proposal.unit_verified is False and proposal.uncatalogued is False
    assert proposal.return_deadline is None
    assert record.approving_authority is None and record.approval_identifier is None
    assert record.decision_date is None and record.covered_revision is None
    assert record.batch_document_id is None
    assert link.campus is None and link.unit is None and link.annual_cycle is None
    assert link.participant_clearance is None and link.calendar_reference is None
    assert link.report_due_date is None
    assert report.scope == 'quarterly' and report.exclusions == []
    assert report.consolidated is False
    assert report.reporting_deadline_reference is None
    assert report.ovprei_receipt_reference is None and report.ovprei_receipt_at is None
    assert item.category_codes == []
    assert item.beneficiary_encounters is None and item.distinct_person_supported is False
    assert item.conducted is False and item.participated is False


def test_legacy_field_names_remain_usable(app):
    memo = CallMemorandum(reference='MEM-ALIAS', title='Call', target_campuses=[],
                          document={}, status='draft')
    call = ProposalCall(reference='CALL-ALIAS', campus_id=1, public_token='alias-token')
    proposal = DepartmentProposal(reference='DP-ALIAS', call_id=1, campus_id=1,
                                  department_name='Office', proponent='P', contact='C',
                                  document={}, status='submitted', receipt_token='alias-receipt')
    record = ApprovalRecord(masterlist_id=1, proposal_id=1)
    link = HubActivityLink(reference='ACT-ALIAS', event_id=1, proposal_id=1,
                           proposal_version=1, campus_id=1)
    item = HubReportItem(report_id=1, activity_id=1, category='Category')
    db.session.add_all((memo, call, proposal, record, link, item))

    memo.planning_reference_title = 'Extension Agenda'
    memo.planning_reference_identifier = 'AGENDA-TEST'
    memo.university_activity_target = 10
    call.commitment = 3
    proposal.correction_deadline = datetime(2026, 12, 1)
    record.approval_reference = 'APPROVAL-TEST'
    record.approval_date = date(2026, 11, 1)
    record.proposal_version = 2
    link.cycle_year = 2026
    item.indicator_codes = [{'group': '69', 'code': '69-1', 'label': 'Health'}]
    db.session.flush()

    assert memo.planning_reference == 'Extension Agenda'
    assert memo.planning_reference_id == 'AGENDA-TEST'
    assert memo.university_target == 10
    assert call.campus_commitment == 3
    assert proposal.return_deadline == datetime(2026, 12, 1)
    assert record.approval_identifier == 'APPROVAL-TEST'
    assert record.decision_date == date(2026, 11, 1)
    assert record.covered_revision == 2
    assert link.annual_cycle == 2026
    assert item.category_codes == [{'group': '69', 'code': '69-1', 'label': 'Health'}]


def test_superseded_is_an_allowed_report_status(app):
    assert 'superseded' in REPORT_STATUSES
    report = HubReport(reference='QR-SUPERSEDED', campus_id=1, year=2026,
                       title='Corrected report', status='superseded')
    db.session.add(report)
    db.session.commit()
    assert db.session.get(HubReport, report.id).status == 'superseded'


def test_migration_dry_run_plans_without_writing():
    engine = legacy_engine()
    before = scalar(engine, 'SELECT COUNT(*) FROM hub_call_memoranda')
    plan = migrate_consolidated_design(engine, ':memory:', dry_run=True)

    assert any(statement.startswith('CREATE TABLE hub_activity_categories') for statement in plan)
    assert 'ALTER TABLE hub_call_memoranda ADD COLUMN planning_reference JSON NULL' in plan
    assert 'ALTER TABLE hub_reports ADD COLUMN consolidated BOOLEAN NOT NULL DEFAULT 0' in plan
    assert any(statement.startswith('UPDATE hub_report_items SET category_codes = indicator_codes ')
               for statement in plan)
    assert 'planning_reference' not in columns(engine, 'hub_call_memoranda')
    assert scalar(engine, 'SELECT COUNT(*) FROM hub_call_memoranda') == before


def test_migration_applies_additively_and_is_rerunnable():
    engine = legacy_engine()
    dry_plan = migrate_consolidated_design(engine, ':memory:', dry_run=True)
    applied = migrate_consolidated_design(engine, ':memory:', dry_run=False)
    assert applied == dry_plan

    memo_columns = columns(engine, 'hub_call_memoranda')
    assert {'planning_reference', 'planning_reference_id', 'university_target'} <= memo_columns
    assert {'planning_reference_title', 'planning_reference_identifier',
            'university_activity_target'} <= memo_columns
    assert 'category_codes' in columns(engine, 'hub_report_items')
    assert 'indicator_codes' in columns(engine, 'hub_report_items')
    assert 'hub_activity_categories' in inspect(engine).get_table_names()

    assert scalar(engine, 'SELECT planning_reference FROM hub_call_memoranda') == 'Extension Agenda'
    assert scalar(engine, 'SELECT planning_reference_id FROM hub_call_memoranda') == 'AGENDA-OLD'
    assert scalar(engine, 'SELECT university_target FROM hub_call_memoranda') == 10
    assert scalar(engine, 'SELECT campus_commitment FROM hub_proposal_calls') == 3
    assert scalar(engine, 'SELECT return_deadline FROM hub_department_proposals') == '2026-12-01 00:00:00'
    assert scalar(engine, 'SELECT approval_identifier FROM hub_approval_records') == 'APPROVAL-OLD'
    assert scalar(engine, 'SELECT decision_date FROM hub_approval_records') == '2026-11-01'
    assert scalar(engine, 'SELECT covered_revision FROM hub_approval_records') == 1
    assert scalar(engine, 'SELECT annual_cycle FROM hub_activity_links') == 2026
    assert scalar(engine, 'SELECT category_codes FROM hub_report_items') == '["69-1"]'

    for table in ('hub_call_memoranda', 'hub_proposal_calls', 'hub_department_proposals',
                  'hub_approval_records', 'hub_activity_links', 'hub_reports',
                  'hub_report_items'):
        assert scalar(engine, f'SELECT COUNT(*) FROM {table}') == 1
    assert migrate_consolidated_design(engine, ':memory:', dry_run=False) == []


def test_migration_refuses_wrong_database():
    engine = legacy_engine()
    with pytest.raises(ValueError, match='exact configured database'):
        migrate_consolidated_design(engine, 'some-other-database', dry_run=True)
