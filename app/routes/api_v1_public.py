"""Read-only JSON context for the compact prototype's public portal.

The public token is the credential. Submissions and revisions still go through
the existing account-free Flask POST routes, which own validation and rate limits.
"""
from datetime import datetime

from flask import Blueprint, jsonify, url_for

from app.models import db
from app.models.event import Campus
from app.models.simple_hub import DepartmentProposal, ImplementingUnit, ProposalCall
from app.services import hub_documents as docs
from app.services import hub_tracking as tracking

api_v1_public_bp = Blueprint('api_v1_public', __name__, url_prefix='/api/v1/public')


def _error(message, status):
    response = jsonify(error=message)
    response.status_code = status
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_public_bp.get('/submission/<token>')
def submission(token):
    call = ProposalCall.query.filter_by(public_token=token).first()
    if call is None:
        return _error('This submission link is not valid.', 404)
    now = datetime.utcnow()
    open_now = bool(call.is_open and call.deadline_at and
                    call.opens_at <= now <= call.deadline_at)
    campus = db.session.get(Campus, call.campus_id)
    units = ImplementingUnit.query.filter_by(campus_id=call.campus_id).order_by(
        ImplementingUnit.kind, ImplementingUnit.name).all()
    year = call.year or (call.memorandum.year if call.memorandum else None)
    response = jsonify(
        token=token, open=open_now, campus=campus.name if campus else 'Your campus',
        year=year, deadline=call.deadline_at.isoformat() if call.deadline_at else None,
        submit_url=url_for('public.submit', token=token),
        units=[dict(id=row.id, name=row.name, kind=row.kind) for row in units])
    response.headers['Cache-Control'] = 'no-store'
    return response


@api_v1_public_bp.get('/status/<token>')
def status(token):
    proposal = DepartmentProposal.query.filter_by(receipt_token=token).order_by(
        DepartmentProposal.version.desc()).first()
    if proposal is None:
        return _error('No submission was found for this private receipt.', 404)
    call = db.session.get(ProposalCall, proposal.call_id)
    now = datetime.utcnow()
    revision_open = bool(proposal.status == 'returned' and call and call.is_open
                         and not (call.deadline_at and now > call.deadline_at)
                         and not (proposal.return_deadline and now > proposal.return_deadline))
    doc_token = docs.make_token('proposal', proposal, public=True)
    timeline = [dict(action=entry.action, stage=entry.stage,
                     created_at=entry.created_at.isoformat() if entry.created_at else None,
                     reason=entry.reason)
                for entry in tracking.timeline(proposal.reference)
                if entry.version == proposal.version]
    versions = [dict(version=row.version, status=row.status,
                     reference=row.reference, submitted_at=(
                         row.submitted_at.isoformat() if row.submitted_at else None))
                for row in DepartmentProposal.query.filter_by(receipt_token=token).order_by(
                    DepartmentProposal.version).all()]
    response = jsonify(
        token=token, reference=proposal.reference, version=proposal.version,
        call_token=call.public_token if call else None,
        title=proposal.title or proposal.department_name, status=proposal.status,
        state=tracking.tracking_state(proposal)['stage'],
        note=proposal.decision_note or 'Receipt confirms submission only; it is separate from acceptance and approval.',
        deadline=proposal.return_deadline.isoformat() if proposal.return_deadline else None,
        requires_new_pdf=bool(proposal.requires_new_pdf),
        revision_open=revision_open,
        revise_url=url_for('public.revise', token=token),
        document_view_url=docs.viewer_url(doc_token, url_for('public.status', token=token)),
        document_download_url=url_for('hub.document_download', token=doc_token),
        timeline=timeline, versions=versions)
    response.headers['Cache-Control'] = 'no-store'
    return response
