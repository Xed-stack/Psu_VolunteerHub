"""Read model for the compact Saved Drafts register."""
from flask import Blueprint, current_app, jsonify, request, url_for
from flask_login import current_user
from werkzeug.exceptions import HTTPException
from urllib.parse import urlsplit

from app.models import db
from app.models.workspace import FormDraft
from app.models.event import Campus
from app.models.simple_hub import DepartmentProposal, HubReport

api_v1_drafts_bp = Blueprint('api_v1_drafts', __name__, url_prefix='/api/v1')


def _error(message, status):
    response = jsonify(error=message,
        sign_in_url=url_for('auth.login') if status == 401 else None)
    response.status_code = status
    return response


LABELS = {'volunteer.profile_page': 'Profile Preferences',
          'volunteer.change_name': 'Name Changes',
          'admin.settings': 'System Settings',
          'workspace.partners': 'New Partner Agency',
          'workspace.partner': 'New MOA',
          'workspace.activity_documents': 'Activity Documents and Announcement',
          'coordinator.edit_activity': 'Activity Changes',
          'admin.create_user': 'New Account',
          'admin.edit_user': 'Account Changes',
          'goals.edit': 'Annual Goal Proposal',
          'goals.evidence': 'Annual Goal Evidence',
          'workspace.document_upload': 'Activity Evidence Upload',
          'workspace.announcement_new': 'Activity Announcement'}


@api_v1_drafts_bp.get('/drafts')
def workspace():
    if not current_user.is_authenticated:
        return _error('Sign in to view saved drafts.', 401)
    rows = FormDraft.query.filter_by(
        user_id=current_user.id, campus_id=current_user.campus_id).filter(
        ~FormDraft.key.startswith('report-recovery:')).order_by(FormDraft.updated_at.desc()).limit(250).all()

    def draft_row(row):
        payload = row.payload or {}
        key = row.key
        kind = 'Other'
        title = 'Unfinished form'
        reference = f'Draft #{row.id}'
        blockers = 'Review the unfinished form before submitting.'
        exclusions = 'Draft is not part of a published record.'
        resume_url = '/workspace/drafts'
        proposal_id = None

        discard_url = None
        if key.startswith('activity:new'):
            kind = 'Activities'
            title = payload.get('title') or 'New activity'
            if isinstance(title, list):
                title = title[0] if title else 'New activity'
            proposal_id = payload.get('_hub_proposal_id')
            missing = [name for name in ('title', 'description', 'date', 'location', 'category')
                       if not payload.get(name)]
            blockers = ', '.join(name.replace('_', ' ').title() + ' not entered'
                                 for name in missing) if missing else 'Ready to review before publishing'
            exclusions = 'Not published; no public registration'
            resume_url = url_for('workspace.create_activity', step=1)
            if proposal_id:
                from app.services.hub_activity import posting_url
                resume_url = posting_url(payload)
                discard_url = url_for('workspace.drafts', key=key, draft_id=row.id,
                                      proposal=proposal_id, revision=payload.get('_hub_proposal_version'))
                reference = f"Proposal #{proposal_id} · Revision {payload.get('_hub_proposal_version', 1)}"

        elif key.startswith('form:'):
            path = key[5:]
            endpoint = None
            try:
                endpoint, values = current_app.url_map.bind('').match(urlsplit(path).path, method='GET')
            except HTTPException:
                endpoint = None
            label = LABELS.get(endpoint, 'Unfinished Form')
            title = label
            if endpoint in ('hub.proposal_new', 'hub.proposal_edit', 'proposal.create'):
                kind = 'Proposals'
                blockers = 'Proposal PDF not attached'
                exclusions = 'Private draft — Director cannot view'
            elif endpoint and ('report' in endpoint or endpoint == 'hub_reports.quarterly_new'):
                kind = 'Reports'
                blockers = 'Report draft not yet endorsed'
                exclusions = 'Campus-private until endorsed'
            resume_url = path
            if endpoint in ('workspace.partners', 'workspace.partner', 'workspace.activity_documents'):
                destination = {'workspace.partners': 'workspace.partner_new',
                               'workspace.partner': 'workspace.agreement_new'}.get(endpoint, endpoint)
                resume_url = url_for(destination, resume=key, **values)

        campus = db.session.get(Campus, row.campus_id)
        return dict(id=row.id, key=key, type=kind, title=title, reference=reference,
                    campus=campus.name if campus else 'University-wide',
                    saved_at=row.updated_at.isoformat() if row.updated_at else None,
                    blockers=blockers, exclusions=exclusions, resume_url=resume_url, discard_url=discard_url)

    drafts = [draft_row(row) for row in rows]
    campus_id = current_user.campus_id
    campus_name = current_user.campus.name if current_user.campus else 'University-wide'
    if campus_id:
        for row in DepartmentProposal.query.filter_by(campus_id=campus_id, status='draft').order_by(
                DepartmentProposal.submitted_at.desc()).limit(100).all():
            drafts.append(dict(id=f'proposal-{row.id}', key=f'proposal-{row.id}', type='Proposals',
                title=row.title or row.department_name, reference=row.reference, campus=campus_name,
                saved_at=row.submitted_at.isoformat() if row.submitted_at else None,
                blockers=('Proposal PDF not attached' if not row.document
                          else 'Awaiting campus decision'),
                exclusions='Private draft — Director cannot view',
                resume_url=url_for('workspaces.annual', tab='submissions', record=row.id)))
        for row in HubReport.query.filter_by(campus_id=campus_id, status='draft').order_by(
                HubReport.created_at.desc()).limit(100).all():
            drafts.append(dict(id=f'report-{row.id}', key=f'report-{row.id}', type='Reports',
                title=row.title, reference=f'{row.reference} v{row.version}', campus=campus_name,
                saved_at=row.created_at.isoformat() if row.created_at else None,
                blockers='Report draft not yet endorsed',
                exclusions='Campus-private until endorsed',
                resume_url=url_for('workspaces.reports', tab='reports', year=row.year,
                                   quarter=row.quarter or 0, record=row.id)))

    response = jsonify(role=current_user.role, campus_name=campus_name, drafts=drafts,
        urls=dict(overview=url_for('workspaces.home')))
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Vary'] = 'Cookie'
    return response
