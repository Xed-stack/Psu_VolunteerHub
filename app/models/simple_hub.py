"""Additive records for the Simple PSU Outreach and Volunteer Hub workflow."""
from datetime import datetime

from app.models import db


# Report states used by the workflow. 'superseded' keeps the earlier frozen
# row reachable without letting it count again in totals.
REPORT_STATUSES = ('draft', 'returned', 'endorsed', 'submitted', 'superseded')


class _Versioned:
    """Shared search reference and revision number for workflow documents."""

    reference = db.Column(db.String(40), nullable=False, index=True)
    version = db.Column(db.Integer, nullable=False, default=1, server_default='1')
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    @property
    def is_approved(self):
        return self.status == 'confirmed'


class CallMemorandum(_Versioned, db.Model):
    __tablename__ = 'hub_call_memoranda'
    __table_args__ = (db.UniqueConstraint('reference', 'version', name='uq_hub_memo_ref'),)

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    target_campuses = db.Column(db.JSON, nullable=False, default=list)
    document = db.Column(db.JSON, nullable=False)
    status = db.Column(db.String(16), nullable=False, default='draft')
    released_at = db.Column(db.DateTime, nullable=True)
    released_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    year = db.Column(db.Integer, nullable=True)
    # Title or descriptor only; the document and identifier stay unconfigured
    # until the Extension Agenda is actually supplied.
    planning_reference = db.Column(db.JSON, nullable=True)
    planning_reference_title = db.synonym('planning_reference')
    planning_reference_id = db.Column(db.String(120), nullable=True)
    planning_reference_identifier = db.synonym('planning_reference_id')
    planning_reference_document = db.Column(db.JSON, nullable=True)
    priority_summary = db.Column(db.Text, nullable=True)
    university_target = db.Column(db.Integer, nullable=True)
    university_activity_target = db.synonym('university_target')
    planning_verified = db.Column(db.Boolean, nullable=False, default=False,
                                  server_default=db.false())


class ProposalCall(_Versioned, db.Model):
    __tablename__ = 'hub_proposal_calls'
    __table_args__ = (db.UniqueConstraint('reference', 'version', name='uq_hub_call_ref'),)

    id = db.Column(db.Integer, primary_key=True)
    memorandum_id = db.Column(db.Integer, db.ForeignKey(
        'hub_call_memoranda.id', ondelete='RESTRICT'), nullable=True)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='RESTRICT'), nullable=False)
    opens_at = db.Column(db.DateTime, nullable=True)
    deadline_at = db.Column(db.DateTime, nullable=True)
    public_token = db.Column(db.String(64), nullable=False, unique=True, index=True)
    is_open = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    year = db.Column(db.Integer, nullable=True)
    campus_memorandum = db.Column(db.JSON, nullable=True)
    received_memorandum = db.Column(db.Boolean, nullable=False, default=False,
                                    server_default=db.false())
    campus_commitment = db.Column(db.Integer, nullable=True)
    commitment = db.synonym('campus_commitment')
    commitment_submitted_at = db.Column(db.DateTime, nullable=True)
    memorandum = db.relationship('CallMemorandum', backref='calls')


class DepartmentProposal(_Versioned, db.Model):
    __tablename__ = 'hub_department_proposals'
    __table_args__ = (
        db.UniqueConstraint('reference', 'version', name='uq_hub_proposal_ref'),
        db.UniqueConstraint('receipt_token', 'version', name='uq_hub_receipt_version'),
    )

    id = db.Column(db.Integer, primary_key=True)
    call_id = db.Column(db.Integer, db.ForeignKey(
        'hub_proposal_calls.id', ondelete='RESTRICT'), nullable=False)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='RESTRICT'), nullable=False)
    department_name = db.Column(db.String(150), nullable=False)
    proponent = db.Column(db.String(150), nullable=False)
    contact = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(150), nullable=False, default='')
    document = db.Column(db.JSON, nullable=False)
    status = db.Column(db.String(16), nullable=False, default='submitted')
    replaces_id = db.Column(db.Integer, db.ForeignKey(
        'hub_department_proposals.id', ondelete='RESTRICT'), nullable=True)
    receipt_token = db.Column(db.String(64), nullable=False, index=True)
    submitted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    decision_note = db.Column(db.Text, nullable=True)
    decided_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    decided_at = db.Column(db.DateTime, nullable=True)
    title = db.Column(db.String(200), nullable=True)
    planning_alignment = db.Column(db.Text, nullable=True)
    unit_id = db.Column(db.Integer, db.ForeignKey('hub_implementing_units.id',
                                                  ondelete='RESTRICT'), nullable=True)
    raw_unit_name = db.Column(db.String(150), nullable=True)
    college = db.Column(db.String(120), nullable=True)
    department = db.Column(db.String(150), nullable=True)
    unit_verified = db.Column(db.Boolean, nullable=False, default=False,
                              server_default=db.false())
    uncatalogued = db.Column(db.Boolean, nullable=False, default=False,
                             server_default=db.false())
    return_deadline = db.Column(db.DateTime, nullable=True)
    correction_deadline = db.synonym('return_deadline')
    requires_new_pdf = db.Column(db.Boolean, nullable=False, default=False,
                                 server_default=db.false())
    review_findings = db.Column(db.JSON, nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)
    call = db.relationship('ProposalCall', backref='proposals')


class ProposalMasterlist(_Versioned, db.Model):
    __tablename__ = 'hub_masterlists'
    __table_args__ = (db.UniqueConstraint('reference', 'version', name='uq_hub_list_ref'),)

    id = db.Column(db.Integer, primary_key=True)
    call_id = db.Column(db.Integer, db.ForeignKey(
        'hub_proposal_calls.id', ondelete='RESTRICT'), nullable=False)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='RESTRICT'), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='draft')
    replaces_id = db.Column(db.Integer, db.ForeignKey(
        'hub_masterlists.id', ondelete='RESTRICT'), nullable=True)
    endorsed_at = db.Column(db.DateTime, nullable=True)
    endorsed_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    return_note = db.Column(db.Text, nullable=True)
    confirmed_at = db.Column(db.DateTime, nullable=True)
    confirmed_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    confirmation_reference = db.Column(db.String(120), nullable=True)
    call = db.relationship('ProposalCall', backref='masterlists')


class ProposalMasterlistItem(db.Model):
    __tablename__ = 'hub_masterlist_items'
    __table_args__ = (db.UniqueConstraint('masterlist_id', 'proposal_id', name='uq_hub_list_item'),)

    id = db.Column(db.Integer, primary_key=True)
    masterlist_id = db.Column(db.Integer, db.ForeignKey(
        'hub_masterlists.id', ondelete='CASCADE'), nullable=False)
    proposal_id = db.Column(db.Integer, db.ForeignKey(
        'hub_department_proposals.id', ondelete='RESTRICT'), nullable=False)
    proposal_version = db.Column(db.Integer, nullable=False)
    masterlist = db.relationship('ProposalMasterlist', backref='items')
    proposal = db.relationship('DepartmentProposal')


class ApprovalRecord(db.Model):
    __tablename__ = 'hub_approval_records'
    __table_args__ = (db.UniqueConstraint('masterlist_id', 'proposal_id', name='uq_hub_coverage'),)

    id = db.Column(db.Integer, primary_key=True)
    masterlist_id = db.Column(db.Integer, db.ForeignKey(
        'hub_masterlists.id', ondelete='CASCADE'), nullable=False)
    proposal_id = db.Column(db.Integer, db.ForeignKey(
        'hub_department_proposals.id', ondelete='RESTRICT'), nullable=False)
    # All four coverage fields are nullable so an incomplete record can be
    # stored; the coverage service decides whether it satisfies the gate.
    approval_identifier = db.Column(db.String(120), nullable=True)
    approval_reference = db.synonym('approval_identifier')
    decision_date = db.Column(db.Date, nullable=True)
    approval_date = db.synonym('decision_date')
    covered_revision = db.Column(db.Integer, nullable=True)
    proposal_version = db.synonym('covered_revision')
    document = db.Column(db.JSON, nullable=True)
    recorded_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    approving_authority = db.Column(db.String(120), nullable=True)
    batch_document_id = db.Column(db.Integer, db.ForeignKey(
        'hub_approval_documents.id', ondelete='RESTRICT'), nullable=True)
    approval_document_id = db.synonym('batch_document_id')
    proposal = db.relationship('DepartmentProposal')


class HubActivityLink(db.Model):
    """Traceability from a confirmed proposal to activities created from it."""

    __tablename__ = 'hub_activity_links'
    __table_args__ = (db.UniqueConstraint('event_id', name='uq_hub_activity_event'),)

    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), nullable=False, unique=True, index=True)
    event_id = db.Column(db.Integer, db.ForeignKey('events.id', ondelete='CASCADE'), nullable=False)
    proposal_id = db.Column(db.Integer, db.ForeignKey(
        'hub_department_proposals.id', ondelete='RESTRICT'), nullable=False)
    proposal_version = db.Column(db.Integer, nullable=False)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='RESTRICT'), nullable=False)
    is_external_agency = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    presidential_approval_reference = db.Column(db.String(120), nullable=True)
    presidential_approval_date = db.Column(db.Date, nullable=True)
    endorsement_reference = db.Column(db.String(120), nullable=True)
    report_deadline_days = db.Column(db.Integer, nullable=False, default=5, server_default='5')
    report_due_date = db.Column(db.Date, nullable=True)
    report_deadline_note = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    campus = db.Column(db.String(120), nullable=True)
    unit = db.Column(db.String(150), nullable=True)
    annual_cycle = db.Column(db.Integer, nullable=True)
    cycle_year = db.synonym('annual_cycle')
    planning_alignment = db.Column(db.Text, nullable=True)
    participant_clearance = db.Column(db.JSON, nullable=True)
    calendar_reference = db.Column(db.String(120), nullable=True)
    unit_id = db.Column(db.Integer, db.ForeignKey('hub_implementing_units.id',
                                                  ondelete='RESTRICT'), nullable=True)
    proposal = db.relationship('DepartmentProposal')
    event = db.relationship('Event')


class EvidenceTemplate(db.Model):
    """Working copy of a supplied form. Never published as the final official format."""

    __tablename__ = 'hub_evidence_templates'
    __table_args__ = (db.UniqueConstraint('kind', 'version', name='uq_hub_template_kind_version'),)

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(30), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    version = db.Column(db.Integer, nullable=False, default=1)
    document = db.Column(db.JSON, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True, server_default=db.true())
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class HubReport(db.Model):
    """Project, quarterly or annual report with frozen endorsed versions.

    Status is one of REPORT_STATUSES; superseded versions stay readable but
    are excluded from current endorsed totals.
    """

    __tablename__ = 'hub_reports'
    __table_args__ = (db.UniqueConstraint('reference', 'version', name='uq_hub_report_ref'),)

    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), nullable=False, index=True)
    version = db.Column(db.Integer, nullable=False, default=1, server_default='1')
    scope = db.Column(db.String(12), nullable=False, default='quarterly')
    title = db.Column(db.String(200), nullable=False)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='RESTRICT'), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    quarter = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(16), nullable=False, default='draft')
    replaces_id = db.Column(db.Integer, db.ForeignKey('hub_reports.id', ondelete='RESTRICT'), nullable=True)
    supersedes_id = db.Column(db.Integer, db.ForeignKey('hub_reports.id', ondelete='RESTRICT'), nullable=True)
    activity_ids = db.Column(db.JSON, nullable=False, default=list)
    form_statuses = db.Column(db.JSON, nullable=False, default=dict)
    expected = db.Column(db.JSON, nullable=False, default=dict)
    actual = db.Column(db.JSON, nullable=False, default=dict)
    frozen = db.Column(db.JSON, nullable=True)
    calculation_version = db.Column(db.String(30), nullable=True)
    endorsed_at = db.Column(db.DateTime, nullable=True)
    endorsed_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    return_reason = db.Column(db.Text, nullable=True)
    ovprei_reference = db.Column(db.String(120), nullable=True)
    ovprei_submitted_at = db.Column(db.DateTime, nullable=True)
    reporting_deadline_reference = db.Column(db.String(120), nullable=True)
    ovprei_receipt_reference = db.Column(db.String(120), nullable=True)
    ovprei_receipt_at = db.Column(db.DateTime, nullable=True)
    exclusions = db.Column(db.JSON, nullable=True, default=list)
    consolidated = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    beneficiary_basis = db.Column(db.String(20), nullable=True)
    distinct_person_evidence = db.Column(db.JSON, nullable=True)


class HubReportItem(db.Model):
    __tablename__ = 'hub_report_items'
    __table_args__ = (db.UniqueConstraint('report_id', 'activity_id', name='uq_hub_report_activity'),)

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey('hub_reports.id', ondelete='CASCADE'), nullable=False)
    activity_id = db.Column(db.Integer, db.ForeignKey('events.id', ondelete='RESTRICT'), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    conducted = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    participated = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    evidence_versions = db.Column(db.JSON, nullable=False, default=dict)
    category_codes = db.Column(db.JSON, nullable=True, default=list)
    indicator_codes = db.synonym('category_codes')
    beneficiary_encounters = db.Column(db.Integer, nullable=True)
    distinct_person_supported = db.Column(db.Boolean, nullable=False, default=False,
                                          server_default=db.false())
    report = db.relationship('HubReport', backref='items')
    event = db.relationship('Event')


class ReportExport(db.Model):
    __tablename__ = 'hub_report_exports'

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey('hub_reports.id', ondelete='CASCADE'), nullable=False)
    format = db.Column(db.String(8), nullable=False)
    actor_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class WorkflowAction(db.Model):
    """Append-only action timeline. Tracking state is derived from these rows."""

    __tablename__ = 'hub_workflow_actions'

    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), nullable=False, index=True)
    version = db.Column(db.Integer, nullable=False, default=1)
    stage = db.Column(db.String(24), nullable=False)
    action = db.Column(db.String(80), nullable=False)
    actor_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='SET NULL'))
    actor_label = db.Column(db.String(120), nullable=False, default='Department')
    reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class ImplementingUnit(db.Model):
    """Verified campus/college/department records. Submission never creates one."""

    __tablename__ = 'hub_implementing_units'

    id = db.Column(db.Integer, primary_key=True)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='RESTRICT'),
                          nullable=False, index=True)
    parent_id = db.Column(db.Integer, db.ForeignKey('hub_implementing_units.id',
                                                    ondelete='RESTRICT'), nullable=True)
    kind = db.Column(db.String(24), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    is_verified = db.Column(db.Boolean, nullable=False, default=False,
                            server_default=db.false())
    source = db.Column(db.String(120), nullable=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class ProposalUnitReview(db.Model):
    """Coordinator findings for one submitted proposal."""

    __tablename__ = 'hub_proposal_unit_reviews'

    id = db.Column(db.Integer, primary_key=True)
    proposal_id = db.Column(db.Integer, db.ForeignKey(
        'hub_department_proposals.id', ondelete='CASCADE'), nullable=False, index=True)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    campus_owned = db.Column(db.Boolean, nullable=True)
    complete = db.Column(db.Boolean, nullable=True)
    aligned = db.Column(db.Boolean, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    verified_unit_id = db.Column(db.Integer, db.ForeignKey(
        'hub_implementing_units.id', ondelete='RESTRICT'), nullable=True)
    uncatalogued_unverified = db.Column(db.Boolean, nullable=False, default=False,
                                        server_default=db.false())
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class ApprovalDocument(db.Model):
    """One authorization document may cover several proposal revisions."""

    __tablename__ = 'hub_approval_documents'

    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(120), nullable=False)
    document = db.Column(db.JSON, nullable=False)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class HubActivityClearance(db.Model):
    __tablename__ = 'hub_activity_clearances'

    id = db.Column(db.Integer, primary_key=True)
    link_id = db.Column(db.Integer, db.ForeignKey(
        'hub_activity_links.id', ondelete='CASCADE'), nullable=False, index=True)
    participant_name = db.Column(db.String(150), nullable=False)
    clearance_reference = db.Column(db.String(120), nullable=True)
    issued_at = db.Column(db.Date, nullable=True)


class HubActivityCategory(db.Model):
    """Indicator codes 69 and 82; one row per selected code per activity."""

    __tablename__ = 'hub_activity_categories'
    __table_args__ = (db.UniqueConstraint('activity_id', 'code',
                                          name='uq_hub_activity_category'),)

    id = db.Column(db.Integer, primary_key=True)
    activity_id = db.Column(db.Integer, db.ForeignKey('events.id', ondelete='CASCADE'),
                            nullable=False, index=True)
    group_code = db.Column(db.String(10), nullable=False)
    code = db.Column(db.String(30), nullable=False)
    label = db.Column(db.String(120), nullable=False)


class ActivityEvidenceDecision(db.Model):
    """Coordinator applicability decision for one form on one activity."""

    __tablename__ = 'hub_activity_evidence_decisions'
    __table_args__ = (db.UniqueConstraint('activity_id', 'kind',
                                          name='uq_hub_activity_evidence'),)

    id = db.Column(db.Integer, primary_key=True)
    activity_id = db.Column(db.Integer, db.ForeignKey('events.id', ondelete='CASCADE'),
                            nullable=False, index=True)
    kind = db.Column(db.String(30), nullable=False)
    status = db.Column(db.String(20), nullable=False)
    reason = db.Column(db.Text, nullable=True)
    document = db.Column(db.JSON, nullable=True)
    decided_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class ReportingExclusion(db.Model):
    __tablename__ = 'hub_report_exclusions'

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey('hub_reports.id', ondelete='CASCADE'),
                          nullable=False, index=True)
    activity_id = db.Column(db.Integer, db.ForeignKey('events.id', ondelete='RESTRICT'),
                            nullable=True)
    reason = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class ConsolidatedReport(db.Model):
    """Director selection of current endorsed campus versions."""

    __tablename__ = 'hub_consolidated_reports'
    __table_args__ = (db.UniqueConstraint('reference', 'version',
                                          name='uq_hub_consolidation_ref'),)

    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(40), nullable=False, index=True)
    version = db.Column(db.Integer, nullable=False, default=1, server_default='1')
    year = db.Column(db.Integer, nullable=False)
    quarter = db.Column(db.Integer, nullable=True)
    selected_report_ids = db.Column(db.JSON, nullable=False, default=list)
    frozen = db.Column(db.JSON, nullable=True)
    status = db.Column(db.String(16), nullable=False, default='draft')
    created_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class OvpreiReceipt(db.Model):
    """Receipt is a separate record from the recorded OVPREI submission."""

    __tablename__ = 'hub_ovprei_receipts'

    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(db.Integer, db.ForeignKey(
        'hub_reports.id', ondelete='RESTRICT'), nullable=False, index=True)
    reference = db.Column(db.String(120), nullable=False)
    received_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    document = db.Column(db.JSON, nullable=True)


class ReportingDeadline(db.Model):
    __tablename__ = 'hub_reporting_deadlines'

    id = db.Column(db.Integer, primary_key=True)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='RESTRICT'),
                          nullable=True)
    year = db.Column(db.Integer, nullable=False)
    quarter = db.Column(db.Integer, nullable=True)
    endorsement_due = db.Column(db.DateTime, nullable=True)
    submission_due = db.Column(db.DateTime, nullable=True)
    reference = db.Column(db.String(120), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class UniversityCalendar(db.Model):
    """Imported university calendar. Unconfigured until a file is supplied."""

    __tablename__ = 'hub_university_calendars'

    id = db.Column(db.Integer, primary_key=True)
    reference = db.Column(db.String(120), nullable=False)
    holidays = db.Column(db.JSON, nullable=False, default=list)
    is_configured = db.Column(db.Boolean, nullable=False, default=False,
                              server_default=db.false())
    document = db.Column(db.JSON, nullable=True)
    uploaded_by_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='RESTRICT'))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


TRACKED_MODELS = (CallMemorandum, ProposalCall, DepartmentProposal,
                  ProposalMasterlist, ApprovalRecord, HubActivityLink, HubReport)
