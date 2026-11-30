"""Opt-in SQL-client integration checks against a disposable MySQL/MariaDB server."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from uuid import uuid4
import pytest
from sqlalchemy import create_engine, inspect, text
from app.models.workspace import ActivityProposal
from config import Config

SQL = Path(__file__).resolve().parents[1] / 'migrations/20261122_catalogue_and_proposal_storage.sql'
PORT = os.environ.get('PSU_SQL_QA_PORT')
pytestmark = pytest.mark.skipif(not PORT, reason='Set PSU_SQL_QA_PORT for a disposable loopback database server.')


@pytest.fixture
def database():
    client = shutil.which('mysql') or 'C:/xampp/mysql/bin/mysql.exe'
    if not Path(client).is_file():
        pytest.skip('MySQL command-line client is required.')
    name = 'psu_sql_update_qa_' + uuid4().hex[:12]
    server = create_engine(f'mysql+pymysql://root:@127.0.0.1:{int(PORT)}/mysql')
    with server.begin() as connection:
        connection.exec_driver_sql(f'CREATE DATABASE `{name}` CHARACTER SET utf8mb4')
    engine = create_engine(f'mysql+pymysql://root:@127.0.0.1:{int(PORT)}/{name}')
    try:
        with engine.begin() as c:
            for ddl in [
                'events (id INT PRIMARY KEY, title VARCHAR(200))',
                'partner_agencies (id INT PRIMARY KEY, name VARCHAR(200))',
                'skills (id INT PRIMARY KEY, name VARCHAR(100) UNIQUE NOT NULL)',
                'interests (id INT PRIMARY KEY, name VARCHAR(100) UNIQUE NOT NULL)',
                'activity_categories (id INT PRIMARY KEY AUTO_INCREMENT, name VARCHAR(100) UNIQUE NOT NULL)',
                'users (id INT PRIMARY KEY, password_hash VARCHAR(256))',
                'form_drafts (id INT PRIMARY KEY, payload JSON NOT NULL)',
                'attendance (id INT PRIMARY KEY, status VARCHAR(16))',
            ]:
                c.exec_driver_sql('CREATE TABLE ' + ddl + ' ENGINE=InnoDB')
            c.exec_driver_sql("INSERT INTO events VALUES (1,'Existing activity')")
            c.exec_driver_sql("INSERT INTO partner_agencies VALUES (1,'Existing agency')")
            c.exec_driver_sql("INSERT INTO users VALUES (1,'synthetic-preserved-hash')")
            c.exec_driver_sql("INSERT INTO form_drafts VALUES (1,'{\"title\":[\"Saved draft\"]}')")
            c.exec_driver_sql("INSERT INTO attendance VALUES (1,'present')")
            c.exec_driver_sql("INSERT INTO activity_categories VALUES (1,'Existing category')")
            for index, name_value in enumerate(Config.INTEREST_SKILL_MAP, 1):
                c.execute(text('INSERT INTO interests VALUES (:id,:name)'),dict(id=index,name=name_value))
            for index, name_value in enumerate(sorted({s for group in Config.INTEREST_SKILL_MAP.values() for s in group}), 1):
                c.execute(text('INSERT INTO skills VALUES (:id,:name)'),dict(id=index,name=name_value))
        def run():
            return subprocess.run([client,'--no-defaults','--host=127.0.0.1',f'--port={PORT}',
                '--user=root','--default-character-set=utf8mb4',f'--database={engine.url.database}'],
                input=SQL.read_text(encoding='utf-8'),text=True,capture_output=True,timeout=45)
        yield engine,run
    finally:
        engine.dispose()
        with server.begin() as c:
            c.exec_driver_sql(f'DROP DATABASE `{engine.url.database}`')
        server.dispose()


def snapshot(engine):
    with engine.connect() as c:
        return {table:c.exec_driver_sql(f'SELECT * FROM `{table}` ORDER BY 1').all()
                for table in ('events','partner_agencies','users','form_drafts','attendance')}


def test_sql_import_preserves_records_and_matches_models(database):
    engine,run=database
    before=snapshot(engine)
    result=run()
    assert result.returncode==0,result.stderr
    assert 'Catalogue and proposal storage ready' in result.stdout
    assert snapshot(engine)==before
    schema=inspect(engine)
    assert {c['name'] for c in schema.get_columns('activity_proposals')}==set(ActivityProposal.__table__.columns.keys())
    assert schema.get_pk_constraint('activity_proposals')['constrained_columns']==['event_id']
    assert {fk['referred_table'] for fk in schema.get_foreign_keys('activity_proposals')}=={'events','partner_agencies'}
    assert 'is_active' in {c['name'] for c in schema.get_columns('activity_categories')}
    assert 'is_active' in {c['name'] for c in schema.get_columns('skills')}
    with engine.begin() as c:
        links=set(c.exec_driver_sql('SELECT i.name,s.name FROM interest_skills l JOIN interests i ON i.id=l.interest_id JOIN skills s ON s.id=l.skill_id'))
        assert links=={(i,s) for i,skills in Config.INTEREST_SKILL_MAP.items() for s in skills}
        c.execute(ActivityProposal.__table__.insert().values(event_id=1,agency_id=1,content={'rationale':'Authored value'}))
        proposal=c.execute(ActivityProposal.__table__.select()).mappings().one()
        assert proposal['content']=={'rationale':'Authored value'}
        assert proposal['schema_version']==1 and proposal['capture']=={} and proposal['publishing_snapshot']=={}
    with engine.connect() as c:
        assert c.exec_driver_sql("SELECT name,is_active FROM activity_categories WHERE id=1").one()==('Existing category',1)
        assert c.exec_driver_sql("SELECT COUNT(*) FROM information_schema.ROUTINES WHERE ROUTINE_SCHEMA=DATABASE() AND ROUTINE_NAME='psu_update_catalogue_proposals_20261122'").scalar()==0


def test_reimport_preserves_archive_states_and_edited_links(database):
    engine,run=database
    assert run().returncode==0
    with engine.begin() as c:
        c.exec_driver_sql('UPDATE skills SET is_active=0 WHERE id=1')
        c.exec_driver_sql("UPDATE activity_categories SET is_active=0 WHERE name='General'")
        c.exec_driver_sql('DELETE FROM interest_skills')
        c.execute(ActivityProposal.__table__.insert().values(event_id=1,content={'budget_na':'yes','budget_reason':'Retain me'}))
    before=snapshot(engine)
    result=run()
    assert result.returncode==0,result.stderr
    assert snapshot(engine)==before
    with engine.connect() as c:
        assert c.exec_driver_sql('SELECT COUNT(*) FROM interest_skills').scalar()==0
        assert c.exec_driver_sql('SELECT is_active FROM skills WHERE id=1').scalar()==0
        assert c.exec_driver_sql("SELECT is_active FROM activity_categories WHERE name='General'").scalar()==0
        assert json.loads(c.exec_driver_sql('SELECT content FROM activity_proposals').scalar())['budget_reason']=='Retain me'


def test_missing_prerequisite_stops_before_application_schema_changes(database):
    engine,run=database
    with engine.begin() as c:
        c.exec_driver_sql('DROP TABLE partner_agencies')
    before=set(inspect(engine).get_table_names())
    result=run()
    assert result.returncode!=0 and 'Existing PSU activity' in result.stderr
    assert set(inspect(engine).get_table_names())==before
    assert 'is_active' not in {c['name'] for c in inspect(engine).get_columns('activity_categories')}


def test_partial_existing_proposal_is_preserved_and_reported(database):
    engine,run=database
    with engine.begin() as c:
        c.exec_driver_sql('CREATE TABLE activity_proposals (event_id INT PRIMARY KEY, content JSON NOT NULL) ENGINE=InnoDB')
        c.exec_driver_sql("INSERT INTO activity_proposals VALUES (1,'{\"keep\":true}')")
    result=run()
    assert result.returncode!=0 and 'incompatible structure' in result.stderr
    assert {c['name'] for c in inspect(engine).get_columns('activity_proposals')}=={'event_id','content'}
    with engine.connect() as c:
        assert json.loads(c.exec_driver_sql('SELECT content FROM activity_proposals').scalar())=={'keep':True}


def test_incompatible_parent_ids_stop_before_application_schema_changes(database):
    engine,run=database
    with engine.begin() as c:
        c.exec_driver_sql('ALTER TABLE events MODIFY id INT UNSIGNED NOT NULL')
    result=run()
    assert result.returncode!=0 and 'Parent IDs do not match' in result.stderr
    assert 'is_active' not in {c['name'] for c in inspect(engine).get_columns('skills')}
    assert not inspect(engine).has_table('activity_proposals')
