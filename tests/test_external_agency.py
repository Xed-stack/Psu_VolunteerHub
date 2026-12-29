"""External roster groups record and report the represented agency."""
from datetime import timedelta
import pytest
from sqlalchemy import create_engine, text
from app.models import db
from app.models.event import Event, ExternalParticipant, Registration
from app.models.workspace import PartnerAgency, ExternalGroup
from app.services.activity_workflow import local_now
from app.external_agency_migration import migrate_external_agency
from tests.test_workspace_overhaul import app, client, actors, sign_in


def _future(client, actors):
    sign_in(client, actors)
    event = db.session.get(Event, 1)
    event.date = local_now() + timedelta(hours=1)
    event.end_date = None
    event.lifecycle_status = 'approved'
    db.session.commit()
    return event


def _agency(name='QA Agency', campus_id=1):
    agency = PartnerAgency(name=name, contact_name='QA Contact', campus_id=campus_id)
    db.session.add(agency)
    db.session.commit()
    return agency


def test_external_roster_records_selected_agency(client, app, actors):
    event = _future(client, actors)
    agency = _agency()
    form = client.get('/workspace/activities/1/external/new').text
    assert 'Unaffiliated / Other' in form and agency.name in form
    response = client.post('/workspace/activities/1/external/new', data={
        'agency_id': str(agency.id), 'group_name': 'Agency Group', 'roster': 'Agency Person'})
    assert response.status_code == 302
    group = ExternalGroup.query.filter_by(event_id=event.id, name='Agency Group').one()
    assert group.agency_id == agency.id and not group.unaffiliated
    assert group.agency_label == agency.name
    body = client.get('/workspace/activities/1/external').text
    assert agency.name in body and 'Agency Group' in body


def test_unaffiliated_and_legacy_groups_are_distinct(client, app, actors):
    _future(client, actors)
    response = client.post('/workspace/activities/1/external/new', data={
        'group_name': 'Solo Group', 'roster': 'Solo Person'})
    assert response.status_code == 302
    group = ExternalGroup.query.filter_by(name='Solo Group').one()
    assert group.agency_id is None and group.unaffiliated
    assert group.agency_label == 'Unaffiliated / Other'
    legacy = ExternalGroup(event_id=group.event_id, name='Legacy Group', agency_id=None, unaffiliated=False)
    db.session.add(legacy)
    db.session.flush()
    person = ExternalParticipant(id_number='EXT-LEGACY-TEST', name='Legacy Person', group_id=legacy.id)
    db.session.add(person)
    db.session.flush()
    db.session.add(Registration(event_id=legacy.event_id, external_participant_id=person.id, status='confirmed'))
    db.session.commit()
    body = client.get('/workspace/activities/1/external').text
    assert 'Unaffiliated / Other' in body and 'Unassigned' in body


def test_agency_must_belong_to_the_activity_campus(client, app, actors):
    _future(client, actors)
    agency = _agency('Other Campus Agency', campus_id=2)
    before = ExternalGroup.query.count()
    response = client.post('/workspace/activities/1/external/new', data={
        'agency_id': str(agency.id), 'roster': 'Wrong Campus Person'})
    assert response.status_code == 400
    assert ExternalGroup.query.count() == before


def test_reports_show_agency_for_external_participants(client, app, actors, server_activity_pages):
    event = _future(client, actors)
    agency = _agency()
    client.post('/workspace/activities/1/external/new', data={
        'agency_id': str(agency.id), 'group_name': 'Reported Group', 'roster': 'Reported Person'})
    report = client.get(f'/workspace/reports/activities/{event.id}').text
    assert 'External Participants by Agency' in report and agency.name in report
    summary = client.get('/workspace/reports/results?view=participation').text
    assert 'Participation by Agency' in summary and agency.name in summary
    assert 'Unassigned' in summary


def test_agency_migration_is_additive(tmp_path):
    database = tmp_path / 'legacy.sqlite'
    engine = create_engine(f'sqlite:///{database}')
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE partner_agencies (id INTEGER PRIMARY KEY)'))
        connection.execute(text('CREATE TABLE events (id INTEGER PRIMARY KEY)'))
        connection.execute(text('CREATE TABLE external_groups (id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, name VARCHAR(150) NOT NULL)'))
        connection.execute(text("INSERT INTO external_groups (id,event_id,name) VALUES (1,1,'Legacy Group')"))
    name = engine.url.database
    plan = migrate_external_agency(engine, name, dry_run=True)
    assert len(plan) == 3
    with engine.connect() as connection:
        assert connection.execute(text('SELECT name FROM external_groups')).scalar() == 'Legacy Group'
    migrate_external_agency(engine, name)
    with engine.connect() as connection:
        columns = {row[1] for row in connection.execute(text('PRAGMA table_info(external_groups)'))}
        assert {'agency_id', 'unaffiliated'} <= columns
        assert connection.execute(text('SELECT agency_id, unaffiliated FROM external_groups')).one() == (None, 0)
    assert migrate_external_agency(engine, name) == []
    with pytest.raises(ValueError):
        migrate_external_agency(engine, 'wrong-database')
