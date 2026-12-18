"""Signed, authorized access to private Simple Hub documents."""
from pathlib import Path
from urllib.parse import urlsplit

from flask import abort, current_app, send_file, url_for
from flask_login import current_user
from itsdangerous import BadSignature, URLSafeSerializer
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename

from app.models import db
from app.models.simple_hub import (ApprovalDocument, CallMemorandum, DepartmentProposal, ApprovalRecord,
                                   ProposalMasterlist, HubReport, EvidenceTemplate, ConsolidatedReport)

INLINE_TYPES = {'.pdf': 'application/pdf', '.png': 'image/png', '.jpg': 'image/jpeg',
                '.jpeg': 'image/jpeg', '.webp': 'image/webp'}
KINDS = {'memorandum': CallMemorandum, 'proposal': DepartmentProposal,
         'coverage': ApprovalRecord, 'report_form': HubReport, 'template': EvidenceTemplate,
         'consolidation_receipt': ConsolidatedReport}
LABELS = {'memorandum': 'Call Memorandum', 'proposal': 'Department Proposal',
          'coverage': 'Approval Evidence', 'report_form': 'Report Evidence',
          'template': 'Working Form Template', 'consolidation_receipt': 'Consolidation receipt'}


class DocumentProblem(Exception):
    def __init__(self, message, status=404):
        super().__init__(message)
        self.message = message
        self.status = status


def _serializer():
    return URLSafeSerializer(current_app.config['SECRET_KEY'], salt='psu-simple-hub-document-v1')


def make_token(kind, record, public=False, key=None):
    """Signed reference to a stored descriptor. No private path is embedded."""
    return _serializer().dumps(dict(k=kind, i=int(record.id), v=int(getattr(record, 'version', None) or 1),
                                    p=bool(public), r=record.receipt_token if public else '',
                                    y=key or ''))


def viewer_url(token, return_to=None):
    values = dict(token=token)
    if return_to:
        values['return_to'] = return_to
    return url_for('hub.document_viewer', **values)


def safe_return(value):
    """Accept only internal staff or public application paths as a return link."""
    default = url_for('hub.tracking_list')
    if not value or not value.startswith('/') or value.startswith('//') or '\\' in value:
        return default
    if len(value) > 2048 or any(ord(char) < 32 for char in value):
        return default
    try:
        endpoint, _ = current_app.url_map.bind('').match(urlsplit(value).path, method='GET')
    except HTTPException:
        return default
    if not endpoint.startswith(('hub.', 'public.', 'workspaces.', 'hub_reports.')) or endpoint in (
            'hub.document_viewer', 'hub.document_file', 'hub.document_download'):
        return default
    return value


def _campus_id(kind, record):
    if kind == 'coverage':
        masterlist = db.session.get(ProposalMasterlist, record.masterlist_id)
        return masterlist.campus_id if masterlist else None
    return getattr(record, 'campus_id', None)


def _authorize(kind, record, claims):
    if claims.get('p'):
        if kind != 'proposal' or record.receipt_token != claims.get('r'):
            raise DocumentProblem('This submission link is no longer valid.')
        return
    if not current_user.is_authenticated:
        raise DocumentProblem('Sign in to open this document.', 401)
    role = current_user.role
    if kind == 'consolidation_receipt':
        if role not in ('director', 'admin'):
            raise DocumentProblem('Only the Director can access package receipt evidence.', 403)
        return
    campus_id = _campus_id(kind, record)
    if role == 'coordinator':
        if not campus_id or current_user.campus_id != campus_id:
            raise DocumentProblem('This document belongs to another campus.', 403)
        return
    if role in ('director', 'admin'):
        if kind == 'memorandum' and record.status != 'released':
            raise DocumentProblem('This memorandum has not been released.', 403)
        if kind == 'proposal' and record.status not in ('endorsed', 'confirmed'):
            raise DocumentProblem('This proposal has not been endorsed for Director review.', 403)
        if kind == 'report_form' and record.status not in ('endorsed', 'submitted', 'superseded'):
            raise DocumentProblem('This report version has not been endorsed.', 403)
        return
    raise DocumentProblem('Your role cannot open internal documents.', 403)


def _descriptor(kind, record, key=''):
    if kind == 'consolidation_receipt':
        return ((record.frozen or {}).get('package_receipt') or {}).get('document')
    if kind == 'report_form':
        item = (record.form_statuses or {}).get(key, {})
        document = item.get('document') if isinstance(item, dict) else None
    else:
        document = record.document if isinstance(record.document, dict) else None
        if kind == 'coverage' and not document and record.batch_document_id:
            batch = db.session.get(ApprovalDocument, record.batch_document_id)
            document = batch.document if batch else None
    if kind == 'proposal' and not document:
        raise DocumentProblem('No proposal file is attached to this revision.')
    return document


def resolve(token):
    try:
        claims = _serializer().loads(token)
    except (BadSignature, ValueError, TypeError):
        raise DocumentProblem('This document link is invalid. Open it from its record.') from None
    kind = claims.get('k')
    if kind not in KINDS:
        raise DocumentProblem('Unknown document reference.')
    record = db.session.get(KINDS[kind], claims.get('i'))
    if record is None:
        raise DocumentProblem('The document record no longer exists.')
    if int(claims.get('v', 1)) != int(getattr(record, 'version', None) or 1):
        raise DocumentProblem('This link refers to an older revision. Open the current record.', 409)
    _authorize(kind, record, claims)
    descriptor = _descriptor(kind, record, claims.get('y', ''))
    if not descriptor or not descriptor.get('name') or not descriptor.get('path'):
        raise DocumentProblem('No document is attached to this record.')
    path = private_file(descriptor['path'])
    if not path:
        raise DocumentProblem('The document file could not be found. Ask the uploader to provide it again.')
    suffix = Path(str(descriptor['name'])).suffix.lower()
    mime = INLINE_TYPES.get(suffix)
    return dict(kind=kind, record=record, reference=getattr(record, 'reference', ''),
                version=int(getattr(record, 'version', None) or 1), name=str(descriptor['name']), path=path,
                mime=mime, inline=bool(mime),
                label=LABELS[kind])


def private_file(stored, folder='proposals'):
    base = (Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / folder).resolve()
    path = (base / Path(str(stored or '')).name).resolve()
    if path.parent == base and path.is_file():
        return path


def serve(document, download=False):
    name = secure_filename(document['name']) or 'document'
    response = send_file(document['path'], mimetype=document['mime'] or 'application/octet-stream',
                         as_attachment=download, download_name=name)
    disposition = 'attachment' if download or not document['inline'] else 'inline'
    response.headers['Content-Disposition'] = f'{disposition}; filename="{name}"'
    response.headers['Cache-Control'] = 'no-store'
    return response


def pdf_label_values(stream, labels, limit):
    """Suggest only unambiguous single-line fields from readable evidence."""
    from pypdf import PdfReader

    lines = []
    try:
        pages = PdfReader(stream).pages
        if len(pages) > 50:
            return {}
        for page in pages:
            lines.extend((page.extract_text(extraction_mode='layout') or '').splitlines())
            lines.append('')
    except Exception:  # Scanned, malformed or encrypted evidence still allows manual entry.
        return {}
    return _label_values(lines, labels, limit)


def planning_values(upload):
    labels = {
        'planning reference id': 'planning_reference_id',
        'planning reference identifier': 'planning_reference_id',
        'extension agenda identifier': 'planning_reference_id',
        'extension agenda id': 'planning_reference_id',
        'university activity target': 'university_target',
        'university target': 'university_target',
    }
    if upload.filename.lower().endswith('.pdf'):
        values = pdf_label_values(upload.stream, labels, 120)
    else:
        from .activity_workflow import docx_text
        try:
            lines = docx_text(upload.read()).splitlines()
        except ValueError:
            return {}
        values = _label_values(lines, labels, 120)
    target = values.get('university_target', '')
    if not (target.isascii() and target.isdecimal() and len(target) <= 9 and int(target) > 0):
        values.pop('university_target', None)
    return values


def _label_values(lines, labels, limit):
    candidates = {}
    for index, line in enumerate(lines):
        label, separator, raw = line.partition(':')
        key = labels.get(label.strip().casefold())
        if key and separator and raw.strip():
            following = lines[index + 1].strip() if index + 1 < len(lines) else ''
            # An unlabeled continuation may belong to the preceding value.
            value = '' if following and ':' not in following else raw.strip()
            candidates.setdefault(key, set()).add(value)
    values = {}
    for key, options in candidates.items():
        if len(options) == 1:
            value = next(iter(options))
            if len(value) <= limit and '  ' not in value and any(char.isalnum() for char in value):
                values[key] = value
    return values
