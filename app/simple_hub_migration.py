"""Explicit additive migrations for Simple Hub tables. No startup hook or data rewrite."""
from sqlalchemy import inspect

from app.models import db
from app.models.simple_hub import (CallMemorandum, ProposalCall, DepartmentProposal,
                                   ProposalMasterlist, ProposalMasterlistItem,
                                   ApprovalRecord, HubActivityLink, EvidenceTemplate,
                                   HubReport, HubReportItem, ReportExport, WorkflowAction,
                                   ImplementingUnit, ProposalUnitReview, ApprovalDocument,
                                   HubActivityClearance, HubActivityCategory,
                                   ActivityEvidenceDecision, ReportingExclusion,
                                   ConsolidatedReport, OvpreiReceipt, ReportingDeadline,
                                   UniversityCalendar)

TABLES = (CallMemorandum, ProposalCall, DepartmentProposal, ProposalMasterlist,
          ProposalMasterlistItem, ApprovalRecord, HubActivityLink, EvidenceTemplate,
          HubReport, HubReportItem, ReportExport, WorkflowAction, ImplementingUnit,
          ProposalUnitReview, ApprovalDocument, HubActivityClearance, HubActivityCategory,
          ActivityEvidenceDecision, ReportingExclusion, ConsolidatedReport, OvpreiReceipt,
          ReportingDeadline, UniversityCalendar)

BASE_TABLES = ('campuses', 'users', 'events', 'hub_call_memoranda', 'hub_proposal_calls',
               'hub_department_proposals', 'hub_masterlists', 'hub_approval_records',
               'hub_activity_links', 'hub_reports', 'hub_report_items')

# (table, new column, SQL type/default, legacy column to copy from).
# Legacy columns are retained; nothing is dropped or rewritten.
COLUMNS = (
    ('hub_call_memoranda', 'planning_reference', 'JSON NULL', 'planning_reference_title'),
    ('hub_call_memoranda', 'planning_reference_id', 'VARCHAR(120) NULL',
     'planning_reference_identifier'),
    ('hub_call_memoranda', 'university_target', 'INTEGER NULL', 'university_activity_target'),
    ('hub_proposal_calls', 'campus_commitment', 'INTEGER NULL', 'commitment'),
    ('hub_department_proposals', 'college', 'VARCHAR(120) NULL', None),
    ('hub_department_proposals', 'department', 'VARCHAR(150) NULL', None),
    ('hub_department_proposals', 'unit_verified', 'BOOLEAN NOT NULL DEFAULT 0', None),
    ('hub_department_proposals', 'uncatalogued', 'BOOLEAN NOT NULL DEFAULT 0', None),
    ('hub_department_proposals', 'return_deadline', 'DATETIME NULL', 'correction_deadline'),
    ('hub_approval_records', 'approval_identifier', 'VARCHAR(120) NULL', 'approval_reference'),
    ('hub_approval_records', 'decision_date', 'DATE NULL', 'approval_date'),
    ('hub_approval_records', 'covered_revision', 'INTEGER NULL', 'proposal_version'),
    ('hub_approval_records', 'batch_document_id', 'INTEGER NULL', 'approval_document_id'),
    ('hub_activity_links', 'campus', 'VARCHAR(120) NULL', None),
    ('hub_activity_links', 'unit', 'VARCHAR(150) NULL', None),
    ('hub_activity_links', 'annual_cycle', 'INTEGER NULL', 'cycle_year'),
    ('hub_activity_links', 'participant_clearance', 'JSON NULL', None),
    ('hub_activity_links', 'calendar_reference', 'VARCHAR(120) NULL', None),
    ('hub_reports', 'supersedes_id', 'INTEGER NULL', None),
    ('hub_reports', 'reporting_deadline_reference', 'VARCHAR(120) NULL', None),
    ('hub_reports', 'ovprei_receipt_reference', 'VARCHAR(120) NULL', None),
    ('hub_reports', 'ovprei_receipt_at', 'DATETIME NULL', None),
    ('hub_reports', 'exclusions', 'JSON NULL', None),
    ('hub_reports', 'consolidated', 'BOOLEAN NOT NULL DEFAULT 0', None),
    ('hub_report_items', 'category_codes', 'JSON NULL', 'indicator_codes'),
    ('hub_report_items', 'beneficiary_encounters', 'INTEGER NULL', None),
    ('hub_report_items', 'distinct_person_supported', 'BOOLEAN NOT NULL DEFAULT 0', None),
)


def _check_target(engine, database):
    if not database or database != engine.url.database:
        raise ValueError('The exact configured database name is required.')
    if engine.dialect.name not in ('sqlite', 'mysql', 'mariadb'):
        raise ValueError('Only SQLite, MySQL and MariaDB are supported.')


def migrate_simple_hub(engine, database, dry_run=False):
    _check_target(engine, database)
    existing = set(inspect(engine).get_table_names())
    if not {'campuses', 'users', 'events'} <= existing:
        raise ValueError('The existing campus, user and activity schema is required.')
    missing = [table for table in TABLES if table.__tablename__ not in existing]
    if not missing:
        return []
    if not dry_run:
        with engine.begin() as connection:
            db.metadata.create_all(connection, tables=[table.__table__ for table in TABLES])
    return [f'CREATE TABLE {table.__tablename__} (additive Simple Hub record)'
            for table in missing]


def migrate_consolidated_design(engine, database, dry_run=False):
    """Add the consolidated-design fields and tables without touching records.

    Existing rows keep their values; legacy column names are copied into the
    contract-named columns and retained. 'superseded' is a status value in the
    VARCHAR column, so no enum or check constraint needs changing.
    """
    _check_target(engine, database)
    inspector = inspect(engine)
    existing = set(inspector.get_table_names())
    if not set(BASE_TABLES) <= existing:
        raise ValueError('Run the Simple Hub migration first; its tables are required.')
    missing = [table.__tablename__ for table in TABLES
               if table.__tablename__ not in existing]
    statements = []
    if missing:
        statements.extend(f'CREATE TABLE {name} (additive consolidated design record)'
                          for name in missing)
        # A newly created table already has every contract field from the model.
        affected = set(existing)
    else:
        affected = existing
    for table, column, definition, legacy in COLUMNS:
        if table not in affected:
            continue
        columns = {item['name'] for item in inspector.get_columns(table)}
        if column in columns:
            continue
        statements.append(f'ALTER TABLE {table} ADD COLUMN {column} {definition}')
        if legacy and legacy in columns:
            statements.append(
                f'UPDATE {table} SET {column} = {legacy} '
                f'WHERE {column} IS NULL AND {legacy} IS NOT NULL')
    if not dry_run and statements:
        with engine.begin() as connection:
            if missing:
                db.metadata.create_all(connection,
                                       tables=[table.__table__ for table in TABLES])
            for statement in statements:
                if statement.startswith(('ALTER TABLE', 'UPDATE')):
                    connection.exec_driver_sql(statement)
    return statements
