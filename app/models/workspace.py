"""Persistent campus workspaces and private activity documents."""
from datetime import datetime
from app.models import db


class FormDraft(db.Model):
    __tablename__ = 'form_drafts'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='CASCADE'))
    key = db.Column(db.String(160), nullable=False)
    payload = db.Column(db.JSON, nullable=False, default=dict)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('user_id', 'key', name='uq_form_draft_user_key'),)


class PartnerAgency(db.Model):
    __tablename__ = 'partner_agencies'
    id = db.Column(db.Integer, primary_key=True)
    campus_id = db.Column(db.Integer, db.ForeignKey('campuses.id', ondelete='RESTRICT'), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    contact_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(50))
    agreements = db.relationship('PartnerAgreement', backref='agency', lazy='selectin')


class PartnerAgreement(db.Model):
    __tablename__ = 'partner_agreements'
    id = db.Column(db.Integer, primary_key=True)
    agency_id = db.Column(db.Integer, db.ForeignKey('partner_agencies.id', ondelete='RESTRICT'), nullable=False)
    reference = db.Column(db.String(150), nullable=False)
    valid_from = db.Column(db.Date, nullable=False)
    valid_until = db.Column(db.Date, nullable=False)
    document = db.Column(db.JSON, nullable=False)


class ActivityProposal(db.Model):
    __tablename__ = 'activity_proposals'
    event_id = db.Column(db.Integer, db.ForeignKey('events.id', ondelete='RESTRICT'), primary_key=True)
    agency_id = db.Column(db.Integer, db.ForeignKey('partner_agencies.id', ondelete='RESTRICT'))
    schema_version = db.Column(db.Integer, nullable=False, default=1)
    content = db.Column(db.JSON, nullable=False)
    capture = db.Column(db.JSON, nullable=False, default=dict)
    publishing_snapshot = db.Column(db.JSON, nullable=False, default=dict)
    partnership_document = db.Column(db.JSON)
    event = db.relationship('Event', backref=db.backref('proposal_record', uselist=False, lazy='select'))


class ExternalGroup(db.Model):
    __tablename__ = 'external_groups'
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey('events.id', ondelete='RESTRICT'), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    agency_id = db.Column(db.Integer, db.ForeignKey('partner_agencies.id', ondelete='SET NULL'))
    unaffiliated = db.Column(db.Boolean, nullable=False, default=False)
    agency = db.relationship('PartnerAgency')

    @property
    def agency_label(self):
        if self.agency_id and self.agency:
            return self.agency.name
        return 'Unaffiliated / Other' if self.unaffiliated else 'Unassigned'
