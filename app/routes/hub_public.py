"""Public department submission and private receipt status. No account is required."""
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime

from flask import Blueprint, abort, redirect, render_template, request, url_for

from app.models import db
from app.models.event import Campus
from app.models.simple_hub import DepartmentProposal, ImplementingUnit, ProposalCall
from app.services import hub_documents as docs
from app.services import hub_tracking as tracking
from app.services.activity_workflow import save_document
from app.models.notification import notify_campus_coordinators, workflow_message

public_bp = Blueprint('public', __name__, url_prefix='/public')

# shortcut: process-local rate limit, replace with shared store before multi-worker deployment.
_ATTEMPTS = defaultdict(deque)
_LOCK = threading.Lock()
_TEXT_FIELDS = {'department_name': 150, 'proponent': 150, 'contact': 200, 'email': 150,
                'title': 200, 'planning_alignment': 2000, 'college': 120, 'department': 150,
                'raw_unit_name': 150}


def _limited(key, limit=10, window=60):
    now = time.monotonic()
    with _LOCK:
        entries = _ATTEMPTS[key]
        while entries and entries[0] <= now - window:
            entries.popleft()
        if len(entries) >= limit:
            return True
        entries.append(now)
        return False


def _call(token):
    return ProposalCall.query.filter_by(public_token=token).first_or_404()


def _submission(call, values, document, previous=None):
    unit = db.session.get(ImplementingUnit, values['unit_id']) if values['unit_id'] else None
    uncatalogued = bool(values['raw_unit_name']) and unit is None
    proposal = DepartmentProposal(
        reference=tracking.next_reference(DepartmentProposal, 'DP'),
        version=(previous.version + 1) if previous else 1,
        call_id=call.id, campus_id=call.campus_id,
        department_name=values['department_name'], proponent=values['proponent'],
        contact=values['contact'], email=values['email'], document=document,
        title=values['title'] or None, planning_alignment=values['planning_alignment'] or None,
        unit_id=unit.id if unit else None,
        raw_unit_name=values['raw_unit_name'] if uncatalogued else None,
        college=values['college'] or None, department=values['department'] or None,
        uncatalogued=uncatalogued, unit_verified=False,
        receipt_token=previous.receipt_token if previous else secrets.token_urlsafe(24),
        replaces_id=previous.id if previous else None)
    db.session.add(proposal)
    db.session.flush()
    tracking.record_action(proposal.reference, proposal.version, 'submitted',
                           'Resubmitted a revised proposal' if previous else 'Submitted proposal',
                           actor_label=values['department_name'])
    return proposal


def _form_values():
    values = {key: request.form.get(key, '').strip()[:limit]
              for key, limit in _TEXT_FIELDS.items()}
    raw_unit = request.form.get('unit_id', '').strip()
    values['unit_id'] = int(raw_unit) if raw_unit.isdigit() else None
    return values


def _validate(values, call):
    errors = {}
    if not values['department_name']:
        errors['department_name'] = 'Enter your department or office name.'
    if not values['proponent']:
        errors['proponent'] = 'Enter the proponent name.'
    if not values['contact']:
        errors['contact'] = 'Enter a contact number or address.'
    if not values['email'] or '@' not in values['email']:
        errors['email'] = 'Enter a valid contact email.'
    if values['unit_id'] and not db.session.get(ImplementingUnit, values['unit_id']):
        errors['unit_id'] = 'Choose a listed implementing unit.'
    elif (values['unit_id'] and
          db.session.get(ImplementingUnit, values['unit_id']).campus_id != call.campus_id):
        errors['unit_id'] = 'Choose a unit listed for this campus.'
    return errors


def _form_context(call, values, errors, heading, previous=None, document_error=None,
                  attempted=False):
    campus = db.session.get(Campus, call.campus_id)
    units = ImplementingUnit.query.filter_by(campus_id=call.campus_id).order_by(
        ImplementingUnit.kind, ImplementingUnit.name).all()
    year = call.year or (call.memorandum.year if call.memorandum else None)
    return dict(call=call, values=values, errors=errors, heading=heading, previous=previous,
                campus_name=campus.name if campus else 'Your campus',
                planning_year=year, units=units, attempted=attempted)


@public_bp.route('/proposals/<token>', methods=['GET', 'POST'])
def submit(token):
    call = _call(token)
    now = datetime.utcnow()
    if not call.is_open or call.deadline_at is None or now > call.deadline_at:
        return render_template('public/closed.html', call=call), 410
    if now < (call.opens_at or now):
        return render_template('public/closed.html', call=call), 410
    if request.method == 'POST':
        if _limited(f'submit:{call.id}:{request.remote_addr or "unknown"}'):
            abort(429, description='Too many submissions. Wait a moment and try again.')
        values = _form_values()
        errors = _validate(values, call)
        try:
            document, _ = save_document(request.files.get('proposal'))
        except ValueError as exc:
            errors['proposal'] = str(exc)
            document = None
        if not errors:
            proposal = _submission(call, values, document)
            notify_campus_coordinators(call.campus_id, 'New department proposal submitted',
                workflow_message(f'{proposal.reference} v{proposal.version} from {proposal.department_name} is ready for review.',
                    'proposal', proposal.id, call.campus_id), 'workflow', commit=False)
            db.session.commit()
            return render_template('public/receipt.html', proposal=proposal, call=call,
                                   status_url=url_for('public.status',
                                                      token=proposal.receipt_token))
    else:
        values = dict.fromkeys(_TEXT_FIELDS, '')
        values['unit_id'] = None
        errors = {}
    return render_template('public/form.html',
                           **_form_context(call, values, errors,
                                           'Submit a Department Proposal',
                                           attempted=request.method == 'POST'))


@public_bp.route('/proposals/status/<token>')
def status(token):
    proposal = DepartmentProposal.query.filter_by(receipt_token=token).order_by(
        DepartmentProposal.version.desc()).first_or_404()
    versions = DepartmentProposal.query.filter_by(receipt_token=token).order_by(
        DepartmentProposal.version).all()
    doc_token = docs.make_token('proposal', proposal, public=True)
    call = db.session.get(ProposalCall, proposal.call_id)
    now = datetime.utcnow()
    revision_open = bool(proposal.status == 'returned' and call and call.is_open
        and not (call.deadline_at and now > call.deadline_at)
        and not (proposal.return_deadline and now > proposal.return_deadline))
    return render_template('public/status.html', proposal=proposal, versions=versions,
        view_url=docs.viewer_url(doc_token, request.full_path.rstrip('?')),
        download_url=url_for('hub.document_download', token=doc_token),
        actions=tracking.timeline(proposal.reference),
        state=tracking.tracking_state(proposal), revision_open=revision_open)


@public_bp.route('/proposals/status/<token>/revise', methods=['GET', 'POST'])
def revise(token):
    previous = DepartmentProposal.query.filter_by(receipt_token=token).order_by(
        DepartmentProposal.version.desc()).first_or_404()
    call = db.session.get(ProposalCall, previous.call_id)
    now = datetime.utcnow()
    if (previous.status != 'returned' or not call.is_open
            or now > (call.deadline_at or now)
            or (previous.return_deadline and now > previous.return_deadline)):
        return render_template('public/closed.html', call=call, revision=True), 410
    if request.method == 'POST':
        if _limited(f'revise:{previous.id}:{request.remote_addr or "unknown"}'):
            abort(429, description='Too many submissions. Wait a moment and try again.')
        values = _form_values()
        errors = _validate(values, call)
        upload = request.files.get('proposal')
        if previous.requires_new_pdf and not (upload and upload.filename):
            errors['proposal'] = 'A new PDF is required for this correction.'
        try:
            document, _ = save_document(upload)
        except ValueError as exc:
            errors['proposal'] = str(exc)
            document = None
        if not errors:
            proposal = _submission(call, values, document, previous=previous)
            notify_campus_coordinators(call.campus_id, 'Proposal revision resubmitted',
                workflow_message(f'{proposal.reference} v{proposal.version} from {proposal.department_name} is ready for review.',
                    'proposal', proposal.id, call.campus_id), 'workflow', commit=False)
            db.session.commit()
            return redirect(url_for('public.status', token=proposal.receipt_token))
    else:
        values = {key: getattr(previous, key, '') or '' for key in _TEXT_FIELDS}
        values['unit_id'] = previous.unit_id
        errors = {}
    return render_template('public/form.html',
                           **_form_context(call, values, errors,
                                           'Submit a Revised Proposal', previous,
                                           attempted=request.method == 'POST'))
