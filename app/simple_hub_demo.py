"""Guarded demo seed for the throwaway local SQLite hub only.

Refuses every target except the explicitly approved disposable path.
No production, preview, live or arbitrary database can be seeded by this module.
"""
from datetime import timedelta
from io import BytesIO
from pathlib import Path
import uuid

from flask import current_app

from app.models import db
from app.models.event import Attendance, Campus, Event, Milestone, Registration
from app.models.simple_hub import (CallMemorandum, ProposalCall, DepartmentProposal,
                                   ProposalMasterlist, ProposalMasterlistItem, ApprovalRecord,
                                   HubActivityLink, EvidenceTemplate, HubReport, HubReportItem)
from app.services import hub_reports, hub_tracking
from app.services.activity_workflow import local_now

APPROVED_DB = Path(r'C:\Users\arlro\AppData\Local\Temp\opencode\psu_local_hub.db')
MARKER_REFERENCE = 'MEM-DEMO-CALL'


class SeedRefused(Exception):
    pass


def _check_target(database):
    if not database:
        raise SeedRefused('An explicit --database is required.')
    try:
        actual = Path(str(database)).resolve()
    except (TypeError, ValueError, OSError):
        raise SeedRefused('Invalid database path.') from None
    bound = Path(str(db.engine.url.database)).resolve() if db.engine.url.database else None
    if bound is None or actual != bound or actual != APPROVED_DB.resolve():
        raise SeedRefused('Refusing to seed any database except the approved throwaway local hub.')
    if db.engine.dialect.name != 'sqlite' or not actual.name.endswith('.db'):
        raise SeedRefused('The approved target must be SQLite.')


def _pdf(title):
    from reportlab.platypus import SimpleDocTemplate, Paragraph
    from reportlab.lib.styles import getSampleStyleSheet
    stream = BytesIO()
    SimpleDocTemplate(stream, pagesize=(612, 792)).build(
        [Paragraph(title, getSampleStyleSheet()['Normal'])])
    return stream.getvalue()


def _store_pdf(title, content):
    folder = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
    folder.mkdir(parents=True, exist_ok=True)
    name = uuid.uuid4().hex + '.pdf'
    (folder / name).write_bytes(content)
    return {'path': name, 'name': title + '.pdf'}


def seed_simple_hub_demo(database):
    """Seed a coherent two-campus journey. Idempotent via a marker memorandum."""
    _check_target(database)
    if CallMemorandum.query.filter_by(reference=MARKER_REFERENCE).first():
        return 'already-seeded'
    campuses = Campus.query.order_by(Campus.id).limit(2).all()
    if len(campuses) < 2:
        raise SeedRefused('Two official campuses are required.')
    director = db.session.query(__import__('app.models.user', fromlist=['User']).User).filter_by(
        email='director@psu.edu').first()
    coordinator = db.session.query(__import__('app.models.user', fromlist=['User']).User).filter_by(
        email='coordinator@psu.edu').first()
    volunteer = db.session.query(__import__('app.models.user', fromlist=['User']).User).filter_by(
        email='student@psu.edu').first()
    if not (director and coordinator and volunteer):
        raise SeedRefused('Seed demo accounts are missing.')
    if volunteer.sex is None:
        volunteer.sex = 'male'  # throwaway demo only; keeps the volunteer login usable
    c1, c2 = campuses[0], campuses[1]
    now = local_now()

    memo_doc = _store_pdf('Outreach call memorandum', _pdf('Outreach call memorandum'))
    memo = CallMemorandum(reference=MARKER_REFERENCE, title='2026 Outreach Call',
        target_campuses=[c1.id, c2.id], document=memo_doc, status='released',
        released_at=now, released_by_id=director.id)
    db.session.add(memo)
    db.session.flush()
    hub_tracking.record_action(memo.reference, 1, 'released', 'Released call memorandum',
                               actor_id=director.id)

    calls = []
    for campus in (c1, c2):
        call = ProposalCall(reference=f'CALL-DEMO-{campus.id}', memorandum_id=memo.id,
            campus_id=campus.id, opens_at=now - timedelta(days=2),
            deadline_at=now + timedelta(days=14),
            public_token=f'demo-token-{campus.id}', is_open=True, created_by_id=director.id)
        db.session.add(call)
        calls.append(call)
    db.session.flush()
    for call in calls:
        hub_tracking.record_action(call.reference, 1, 'open',
                                   'Submission period opened', actor_id=director.id)

    def proposal(reference, version, campus_id, note=None, replaces_id=None, receipt=None):
        document = _store_pdf(reference + ' proposal', _pdf(reference + ' proposal'))
        row = DepartmentProposal(reference=reference, version=version,
            call_id=calls[0].id if campus_id == c1.id else calls[1].id,
            campus_id=campus_id, department_name=f'Demo Office {campus_id}',
            proponent='Demo Proponent', contact='extension@psu.edu',
            email='extension@psu.edu', document=document, status='submitted',
            replaces_id=replaces_id, receipt_token=receipt or 'receipt-' + reference,
            submitted_at=now - timedelta(days=1))
        if note:
            row.decision_note = note
        db.session.add(row)
        db.session.flush()
        hub_tracking.record_action(row.reference, version, 'submitted',
                                   'Submitted proposal', actor_label='Demo Office')
        return row

    first = proposal('DP-DEMO-C1', 1, c1.id)
    returned = proposal('DP-DEMO-C1R', 1, c1.id, note='Add the budget page and signatories.')
    returned.status = 'returned'
    hub_tracking.record_action(returned.reference, 1, 'returned',
                               'Returned with correction notes',
                               reason=returned.decision_note, actor_id=coordinator.id)
    revision = proposal('DP-DEMO-C1R', 2, c1.id, replaces_id=returned.id,
                        receipt=returned.receipt_token)
    second = proposal('DP-DEMO-C2', 1, c2.id)
    for row in (first, revision, second):
        row.status = 'accepted'
        row.decided_at = now
        row.decided_by_id = coordinator.id
        hub_tracking.record_action(row.reference, row.version, 'accepted',
                                   'Accepted for consolidation', actor_id=coordinator.id)

    draft_list = ProposalMasterlist(reference='ML-DEMO-C1-DRAFT', version=1,
        call_id=calls[0].id, campus_id=c1.id, status='draft')
    db.session.add(draft_list)
    db.session.flush()
    db.session.add(ProposalMasterlistItem(masterlist_id=draft_list.id,
        proposal_id=first.id, proposal_version=1))

    full_list = ProposalMasterlist(reference='ML-DEMO-C1', version=1,
        call_id=calls[0].id, campus_id=c1.id, status='endorsed',
        endorsed_at=now, endorsed_by_id=coordinator.id)
    db.session.add(full_list)
    db.session.flush()
    for row in (first, revision):
        db.session.add(ProposalMasterlistItem(masterlist_id=full_list.id,
            proposal_id=row.id, proposal_version=row.version))
        row.status = 'endorsed'
    hub_tracking.record_action(full_list.reference, 1, 'endorsed',
                               'Endorsed masterlist to Director', actor_id=coordinator.id)

    incomplete = ProposalMasterlist(reference='ML-DEMO-C2', version=1,
        call_id=calls[1].id, campus_id=c2.id, status='endorsed',
        endorsed_at=now, endorsed_by_id=coordinator.id)
    db.session.add(incomplete)
    db.session.flush()
    db.session.add(ProposalMasterlistItem(masterlist_id=incomplete.id,
        proposal_id=second.id, proposal_version=1))
    second.status = 'endorsed'

    approval_doc = _store_pdf('Institutional approval', _pdf('Institutional approval evidence'))
    for masterlist, rows in ((full_list, (first, revision)), (incomplete, (second,))):
        for row in rows:
            if masterlist is incomplete and row is second:
                continue  # deliberate incomplete coverage demo
            record = ApprovalRecord(masterlist_id=masterlist.id, proposal_id=row.id,
                approving_authority='Office of the President',
                approval_reference='BOR Resolution 2026-14',
                approval_date=now.date(), covered_revision=row.version,
                document=approval_doc, recorded_by_id=director.id)
            db.session.add(record)
            hub_tracking.record_action(row.reference, row.version, 'endorsed',
                'Recorded institutional approval evidence', reason=record.approval_reference,
                actor_id=director.id)
    db.session.flush()

    full_list.status = 'confirmed'
    full_list.confirmed_at = now
    full_list.confirmed_by_id = director.id
    full_list.confirmation_reference = 'CONFIRM-DEMO-001'
    for row in (first, revision):
        row.status = 'confirmed'
        hub_tracking.record_action(row.reference, row.version, 'confirmed',
            'Institutional approval confirmed', reason=full_list.confirmation_reference,
            actor_id=director.id)
    hub_tracking.record_action(full_list.reference, 1, 'confirmed',
        'Confirmed institutional approval', reason=full_list.confirmation_reference,
        actor_id=director.id)

    def activity(title, start, end, campus_id, link_ref, proposal_row, status='approved',
                 external=False):
        event = Event(title=title, description=title + ' demo details.', date=start,
            end_date=end, slots=10, category='Environment', campus_id=campus_id,
            lifecycle_status=status, created_by_id=coordinator.id,
            proposal_document=proposal_row.document)
        db.session.add(event)
        db.session.flush()
        link = HubActivityLink(reference=link_ref, event_id=event.id,
            proposal_id=proposal_row.id, proposal_version=proposal_row.version,
            campus_id=campus_id, is_external_agency=external)
        if external:
            link.presidential_approval_reference = 'PRES-DEMO-2026-01'
            link.presidential_approval_date = now.date()
            link.endorsement_reference = 'ENDORSE-DEMO-01'
            link.report_deadline_note = 'Five working days after the activity ends.'
            hub_reports.record_report_deadline(link)
        db.session.add(link)
        db.session.flush()
        hub_tracking.record_action(link.reference, 1,
            'activity_draft' if status == 'draft' else 'activity_published',
            'Created activity from confirmed proposal', actor_id=coordinator.id)
        return event

    draft_activity = activity('Demo outreach draft', now + timedelta(days=3),
        now + timedelta(days=3, hours=2), c1.id, 'ACT-DEMO-DRAFT', first, status='draft')
    published = activity('Demo health outreach', now + timedelta(days=5),
        now + timedelta(days=5, hours=2), c1.id, 'ACT-DEMO-PUBLISHED', revision)
    external_event = activity('Demo agency engagement', now + timedelta(days=7),
        now + timedelta(days=7, hours=2), c2.id, 'ACT-DEMO-EXTERNAL', second, external=True)
    ended = activity('Demo completed outreach', now - timedelta(days=12),
        now - timedelta(days=12) + timedelta(hours=2),
        c1.id, 'ACT-DEMO-ENDED', revision)
    db.session.add(Milestone(event_id=ended.id, filename='terminal-report.pdf',
        upload_path=approval_doc['path'], category='terminal_report',
        uploaded_by_id=coordinator.id))
    registration = Registration(event_id=ended.id, user_id=volunteer.id, status='completed')
    db.session.add(registration)
    db.session.flush()
    db.session.add(Attendance(registration_id=registration.id, event_id=ended.id,
                              user_id=volunteer.id, status='present'))

    for kind in hub_reports.FORM_KINDS:
        db.session.add(EvidenceTemplate(kind=kind, title=hub_reports.FORM_LABELS[kind],
            version=1, document=_store_pdf(hub_reports.FORM_LABELS[kind],
                _pdf(hub_reports.FORM_LABELS[kind]))))
    statuses = {
        'proposal': {'status': 'required', 'reason': '', 'document': approval_doc},
        'post_evaluation': {'status': 'required', 'reason': '', 'document': approval_doc},
        'impact_analysis': {'status': 'not_applicable', 'reason': 'No impact study this quarter.'},
        'terminal_report': {'status': 'required', 'reason': '', 'document': approval_doc},
        'client_survey': {'status': 'not_applicable', 'reason': 'No client survey administered.'},
    }
    expected = {'beneficiaries': '80', 'beneficiary_groups': '2',
                'volunteers': '15', 'services': '3', 'outcomes': 'Cleaner campus grounds'}
    actual = {'beneficiaries': '65', 'beneficiary_groups': '2',
              'reported_volunteers': '12', 'services': '3',
              'outcomes': 'Cleaner campus grounds', 'challenges': 'Weather delays',
              'recommendations': 'Schedule earlier next quarter',
              'survey_summary': 'No survey administered',
              'documented_hours': 'Not documented'}
    quarter = hub_reports.quarter_for(now.date())

    def report(reference, status, version=1, source=None):
        row = HubReport(reference=reference, version=version, campus_id=c1.id,
            year=now.year, quarter=quarter, scope='quarterly',
            title=f'{now.year} Q{quarter} demo accomplishments', status=status,
            replaces_id=source.id if source else None, activity_ids=[ended.id],
            form_statuses=statuses, expected=expected, actual=actual)
        if status == 'endorsed':
            row.endorsed_at = now
            row.endorsed_by_id = coordinator.id
            row.ovprei_reference = 'OVPREI-DEMO-001'
            row.ovprei_submitted_at = now
        db.session.add(row)
        db.session.flush()
        db.session.add(HubReportItem(report_id=row.id, activity_id=ended.id,
            category='Environment', conducted=True,
            evidence_versions={'terminal_report': {'name': 'terminal-report.pdf', 'version': 1,
                                                    'path': approval_doc['path']}}))
        hub_tracking.record_action(row.reference, version,
            'report_endorsed' if status == 'endorsed' else 'report_draft',
            'Endorsed report version' if status == 'endorsed' else 'Generated quarterly draft',
            actor_id=coordinator.id)
        if status == 'endorsed':
            row.frozen = hub_reports.build_frozen(row)
            hub_tracking.record_action(row.reference, version, 'report_submitted',
                'Recorded onward submission to OVPREI', reason=row.ovprei_reference,
                actor_id=director.id)
        return row

    report(f'QR-DEMO-{now.year}-Q{quarter}-DRAFT', 'draft')
    report(f'QR-DEMO-{now.year}-Q{quarter}', 'endorsed')
    db.session.commit()
    return f'seeded: memo={memo.reference}, calls={len(calls)}, proposals=5, masterlists=3, reports=2'
