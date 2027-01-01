"""Local and production launchers must use their intended database lifecycle."""
import runpy
from pathlib import Path

import pytest
import app as application
from sqlalchemy.exc import OperationalError
from app.models import db
from config import DevelopmentConfig, ProductionConfig


@pytest.fixture
def production_settings(monkeypatch):
    monkeypatch.setattr(ProductionConfig, 'SQLALCHEMY_DATABASE_URI', 'sqlite:///:memory:')
    monkeypatch.setattr(ProductionConfig, 'SQLALCHEMY_ENGINE_OPTIONS', {})
    monkeypatch.setattr(ProductionConfig, 'SECRET_KEY', 'isolated-production-startup-test-only')


@pytest.mark.parametrize('environment_selected', [False, True])
def test_production_startup_does_not_touch_database(monkeypatch, production_settings, environment_selected):
    def forbidden(*args, **kwargs):
        pytest.fail('Production startup attempted database initialization/seeding')
    monkeypatch.setattr(db, 'create_all', forbidden)
    for name in ('_seed_campuses', '_seed_interests_skills', '_seed_sdgs', '_seed_events', '_seed_users'):
        monkeypatch.setattr(application, name, forbidden)
    monkeypatch.setenv('APP_ENV', 'production')
    instance = application.create_app() if environment_selected else application.create_app('production')
    assert not instance.debug
    assert instance.config['SESSION_COOKIE_SECURE']
    with instance.app_context():
        assert db.inspect(db.engine).get_table_names() == []


@pytest.mark.parametrize('setting', ['SECRET_KEY', 'SQLALCHEMY_DATABASE_URI'])
def test_missing_production_settings_fail_closed(monkeypatch, production_settings, setting):
    monkeypatch.setattr(ProductionConfig, setting, None)
    with pytest.raises(ValueError):
        application.create_app('production')


def test_unknown_environment_does_not_fall_back_to_development(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'prodution')
    with pytest.raises(ValueError, match='APP_ENV'):
        application.create_app()


def test_wsgi_always_selects_production(monkeypatch):
    sentinel = object()
    calls = []
    def factory(environment):
        calls.append(environment)
        return sentinel
    monkeypatch.setattr(application, 'create_app', factory)
    monkeypatch.setenv('APP_ENV', 'development')
    result = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'wsgi.py'))
    assert calls == ['production'] and result['app'] is sentinel


def test_flask_cli_loads_package_factory(monkeypatch, production_settings):
    from flask.cli import ScriptInfo

    monkeypatch.setenv('APP_ENV', 'production')
    instance = ScriptInfo(app_import_path='app:create_app').load_app()
    assert instance.config['APP_ENV'] == 'production'
    assert not instance.debug
    assert 'seed-2026' in instance.cli.commands


def test_development_keeps_local_demo_initialization(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'development')
    monkeypatch.setattr(DevelopmentConfig, 'SQLALCHEMY_DATABASE_URI', 'sqlite:///:memory:')
    instance = application.create_app()
    assert instance.debug
    with instance.app_context():
        assert application.User.query.count() == 6
        assert application.Event.query.count() == 9


def test_windows_seed_builds_four_quarters_and_refuses_reseed(monkeypatch, tmp_path):
    from app.models.simple_hub import ConsolidatedReport

    database = tmp_path / 'demo.db'
    monkeypatch.setattr(DevelopmentConfig, 'SQLALCHEMY_DATABASE_URI', 'sqlite:///' + database.as_posix())
    monkeypatch.setattr(DevelopmentConfig, 'PRIVATE_UPLOAD_FOLDER', str(tmp_path / 'private'))
    instance = application.create_app('development')
    runner = instance.test_cli_runner()
    args = ['seed-2026', '--database', str(database), '--yes']
    result = runner.invoke(args=args)
    assert result.exit_code == 0, result.exception or result.output
    with instance.app_context():
        reports = ConsolidatedReport.query.filter_by(year=2026, status='endorsed').all()
        assert sorted(row.quarter for row in reports) == [1, 2, 3, 4]
        assert all(row.selected_report_ids for row in reports)
    repeat = runner.invoke(args=args)
    assert repeat.exit_code != 0 and 'already exist' in repeat.output


@pytest.mark.parametrize('code', [2002, 2003, 2006, 2013])
def test_production_recovers_from_brief_database_outage(
        monkeypatch, production_settings, caplog, code):
    inspect_database = db.inspect
    attempts, pauses = [], []

    def temporarily_unavailable(engine):
        attempts.append(1)
        if len(attempts) < 3:
            raise OperationalError(None, None, Exception(code, 'private-driver-details'))
        return inspect_database(engine)

    def no_schema_writes(*args, **kwargs):
        pytest.fail('Startup retry attempted to create tables')

    monkeypatch.setattr(db, 'inspect', temporarily_unavailable)
    monkeypatch.setattr(db, 'create_all', no_schema_writes)
    monkeypatch.setattr(application, 'sleep', pauses.append)
    instance = application.create_app('production')

    assert len(attempts) == 3
    assert pauses == [2, 2]
    assert 'private-driver-details' not in caplog.text
    with instance.app_context():
        assert inspect_database(db.engine).get_table_names() == []


def test_production_still_fails_when_database_never_recovers(
        monkeypatch, production_settings):
    attempts, pauses = [], []
    failure = OperationalError(None, None, Exception(2002, 'connection refused'))

    def unavailable(engine):
        attempts.append(1)
        raise failure

    monkeypatch.setattr(db, 'inspect', unavailable)
    monkeypatch.setattr(application, 'sleep', pauses.append)
    with pytest.raises(OperationalError) as raised:
        application.create_app('production')
    assert raised.value is failure
    assert len(attempts) == 5
    assert pauses == [2, 2, 2, 2]


@pytest.mark.parametrize('code', [1045, 1049, 1146, 'database is locked'])
def test_production_does_not_retry_permanent_or_non_mysql_errors(
        monkeypatch, production_settings, code):
    attempts, pauses = [], []
    failure = OperationalError(None, None, Exception(code, 'permanent failure'))

    def invalid_configuration(engine):
        attempts.append(1)
        raise failure

    monkeypatch.setattr(db, 'inspect', invalid_configuration)
    monkeypatch.setattr(application, 'sleep', pauses.append)
    with pytest.raises(OperationalError) as raised:
        application.create_app('production')
    assert raised.value is failure
    assert len(attempts) == 1
    assert not pauses


def test_production_retries_catalogue_connection_failure_with_fresh_session(
        monkeypatch, production_settings):
    from types import SimpleNamespace
    import app.campuses as campuses

    sessions, pauses = [], []

    def validate():
        sessions.append(db.session())
        assert db.session.execute(db.text('SELECT 1')).scalar() == 1
        if len(sessions) == 1:
            raise OperationalError(None, None, Exception(2013, 'connection lost'))

    monkeypatch.setattr(db, 'inspect', lambda engine: SimpleNamespace(has_table=lambda name: True))
    monkeypatch.setattr(campuses, 'validate_catalogue', validate)
    monkeypatch.setattr(application, 'sleep', pauses.append)
    application.create_app('production')
    assert len(sessions) == 2
    assert sessions[0] is not sessions[1]
    assert pauses == [2]


def test_production_does_not_skip_invalid_catalogue(monkeypatch, production_settings):
    from types import SimpleNamespace
    import app.campuses as campuses

    pauses = []

    def invalid_catalogue():
        raise ValueError('Unsupported PSU campus records')

    monkeypatch.setattr(db, 'inspect', lambda engine: SimpleNamespace(has_table=lambda name: True))
    monkeypatch.setattr(campuses, 'validate_catalogue', invalid_catalogue)
    monkeypatch.setattr(application, 'sleep', pauses.append)
    with pytest.raises(ValueError, match='Unsupported PSU campus records'):
        application.create_app('production')
    assert not pauses


@pytest.fixture
def waking_database(monkeypatch, production_settings):
    instance = application.create_app('production')
    pauses, attempts, writes = [], [], []
    failures = []
    monkeypatch.setattr(application, 'sleep', pauses.append)
    with instance.app_context():
        engine = db.engine
        engine.dispose()
        dialect = engine.dialect
        connect = dialect.connect
        monkeypatch.setattr(dialect, 'name', 'mysql')

        def delayed_connect(*args, **kwargs):
            attempts.append(1)
            if failures:
                raise dialect.dbapi.OperationalError(failures.pop(0), 'PRIVATE connection details')
            return connect(*args, **kwargs)

        monkeypatch.setattr(dialect, 'connect', delayed_connect)

    @instance.route('/check-connection', methods=['GET', 'POST'])
    def probe():
        writes.append(1)
        return str(db.session.execute(db.text('SELECT 1')).scalar())

    instance.config['WTF_CSRF_ENABLED'] = False
    return instance.test_client(), failures, pauses, attempts, writes


def test_running_worker_waits_for_mysql_without_replaying_request(waking_database):
    client, failures, pauses, attempts, writes = waking_database
    failures.extend([2002, 2003])
    response = client.post('/check-connection')
    assert response.status_code == 200 and response.data == b'1'
    assert pauses == [2, 2] and len(attempts) == 3 and len(writes) == 1


@pytest.mark.parametrize('accept', ['text/html', 'application/json'])
def test_unavailable_mysql_returns_retryable_response_then_recovers(waking_database, accept):
    client, failures, pauses, attempts, writes = waking_database
    failures.extend([2002] * 5)
    response = client.get('/check-connection', headers={'Accept': accept})
    assert response.status_code == 503
    assert response.headers['Retry-After'] == '5'
    assert response.cache_control.no_store and b'PRIVATE' not in response.data
    assert response.mimetype == accept
    assert pauses == [2] * 4 and len(attempts) == 5
    assert client.get('/check-connection').status_code == 200


def test_running_worker_does_not_retry_invalid_credentials(waking_database):
    client, failures, pauses, attempts, writes = waking_database
    failures.append(1045)
    response = client.get('/check-connection')
    assert response.status_code == 500 and not pauses and len(attempts) == 1
