"""Shared pytest fixtures for the consolidated Simple Hub tests."""

import io
import os
from pathlib import Path

import pytest
from flask import g

from app import create_app
from app.models import db
from app.models.event import Campus
from app.models.user import User
from app.models.simple_hub import ImplementingUnit
from app.services.activity_workflow import local_now


def pytest_addoption(parser, pluginmanager):
    if pluginmanager.is_blocked('cacheprovider'):
        parser.addini('cache_dir', 'Unused when the pytest cache is disabled')


def pytest_configure(config):
    if not config.option.basetemp and not os.environ.get('PYTEST_DEBUG_TEMPROOT'):
        temp_root = config.rootpath / 'tmp' / 'tests'
        temp_root.mkdir(parents=True, exist_ok=True)
        os.environ['PYTEST_DEBUG_TEMPROOT'] = str(temp_root)


@pytest.fixture
def hub(tmp_path):
    app = create_app('testing')
    app.config['PRIVATE_UPLOAD_FOLDER'] = str(tmp_path)
    app.config['SERVER_NAME'] = 'localhost'
    with app.app_context():
        db.create_all()
        campuses = {}
        for name in ('Lingayen', 'Urdaneta'):
            campuses[name] = Campus.query.filter_by(name=name).first()
            assert campuses[name] is not None
        users = {}
        for key, role, campus in (('director', 'director', 'Lingayen'),
                                  ('coordinator_l', 'coordinator', 'Lingayen'),
                                  ('coordinator_u', 'coordinator', 'Urdaneta'),
                                  ('volunteer', 'volunteer', 'Lingayen')):
            user = User(name=key, email=f'e2e-{key}@test.invalid', role=role,
                        campus_id=campuses[campus].id, sex='male')
            user.set_password('a-strong-password')
            db.session.add(user)
            db.session.flush()
            users[key] = user.id
        unit = ImplementingUnit(campus_id=campuses['Lingayen'].id, kind='college',
                                name='College of Arts, Sciences and Letters (CASL)',
                                is_verified=True, source='Seeded unit directory')
        db.session.add(unit)
        db.session.commit()
        folder = Path(app.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'evidence.pdf').write_bytes(b'%PDF-1.4 consolidated e2e')
        app.extra = dict(users=users, campuses=campuses, unit_id=unit.id)
        yield app


@pytest.fixture
def server_activity_pages(monkeypatch):
    """Exercise the supported server-rendered activity pages without a client bundle."""
    from app import ui
    entry = ui.vite_entry
    monkeypatch.setattr(ui, 'vite_entry', lambda name: None if name == 'ui/activities/main.tsx' else entry(name))
