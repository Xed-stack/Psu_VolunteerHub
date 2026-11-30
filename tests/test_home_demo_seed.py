"""Focused checks for the isolated Home verification seed."""
import pytest

from app import create_app, home_demo
from app.models import db
from app.models.event import Campus
from app.models.simple_hub import CallMemorandum, ProposalCall


@pytest.fixture
def app(tmp_path):
    instance = create_app('testing')
    instance.config['PRIVATE_UPLOAD_FOLDER'] = str(tmp_path)
    with instance.app_context():
        db.create_all()
        campuses = Campus.query.order_by(Campus.id).limit(2).all()
        memo = CallMemorandum(reference=home_demo.MARKER_REFERENCE, title='demo call',
            target_campuses=[campus.id for campus in campuses], year=2026,
            document={'path': 'call.pdf', 'name': 'call.pdf'}, status='released')
        db.session.add(memo)
        db.session.flush()
        calls = []
        for campus in campuses:
            call = ProposalCall(reference=f'CALL-SEED-{campus.id}', memorandum_id=memo.id,
                campus_id=campus.id, year=2026, public_token=f'seed-{campus.id}',
                is_open=True)
            db.session.add(call)
            calls.append(call)
        db.session.flush()
        instance.extra = {'call_ids': [call.id for call in calls]}
        db.session.commit()
        yield instance


def test_seed_fills_missing_home_figures_once(app, monkeypatch):
    monkeypatch.setattr(home_demo, '_check_target', lambda database: None)
    result = home_demo.seed_home_demo('preview.sqlite')
    assert 'updated' in result
    memo = CallMemorandum.query.filter_by(reference=home_demo.MARKER_REFERENCE).one()
    assert memo.university_target == home_demo.DEMO_TARGET
    calls = ProposalCall.query.filter(ProposalCall.id.in_(app.extra['call_ids'])).all()
    assert sorted(call.campus_commitment for call in calls) == [8, 12]
    assert home_demo.seed_home_demo('preview.sqlite') == 'already-seeded'


def test_seed_refuses_missing_target(app):
    with pytest.raises(home_demo.SeedRefused):
        home_demo.seed_home_demo('')
