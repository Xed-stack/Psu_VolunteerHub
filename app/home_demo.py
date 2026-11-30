"""Guarded verification seed for the isolated React preview database.

Fills only the unconfigured planning figures used by the Home screen. It never
resets or deletes records and refuses every database outside `tmp/react-preview-*`.
"""
from pathlib import Path

from app.models import db
from app.models.simple_hub import CallMemorandum, ProposalCall

ROOT = Path(__file__).resolve().parents[1]
MARKER_REFERENCE = 'MEM-DEMO-CALL'
DEMO_TARGET = 20
DEMO_COMMITMENTS = (8, 12)


class SeedRefused(Exception):
    pass


def _check_target(database):
    if not database:
        raise SeedRefused('An explicit --database is required.')
    try:
        actual = Path(str(database)).resolve()
    except (TypeError, ValueError, OSError):
        raise SeedRefused('Invalid database path.') from None
    bound = Path(str(db.engine.url.database)).resolve() if db.engine.url.database else None
    if bound is None or actual != bound:
        raise SeedRefused('The path must match the app database exactly.')
    if db.engine.dialect.name != 'sqlite' or actual.suffix != '.sqlite':
        raise SeedRefused('The approved target must be SQLite.')
    preview_root = (ROOT / 'tmp').resolve()
    if (actual.name != 'preview.sqlite' or actual.parent.parent != preview_root
            or not actual.parent.name.startswith('react-preview-')):
        raise SeedRefused('Refusing to seed any database except an isolated React preview.')
    return actual


def seed_home_demo(database):
    """Add demo target and commitment figures to an already seeded preview."""
    _check_target(database)
    memo = CallMemorandum.query.filter_by(reference=MARKER_REFERENCE).first()
    if memo is None:
        raise SeedRefused('Run seed-simple-hub-demo on this preview before this seed.')
    changed = []
    if memo.university_target is None:
        memo.university_target = DEMO_TARGET
        changed.append('university target')
    commitments = dict(zip(memo.target_campuses or [], DEMO_COMMITMENTS))
    for call in ProposalCall.query.filter_by(memorandum_id=memo.id).all():
        if call.campus_commitment is None and call.campus_id in commitments:
            call.campus_commitment = commitments[call.campus_id]
            changed.append(call.reference)
    if changed:
        db.session.commit()
        return 'updated: ' + ', '.join(changed)
    return 'already-seeded'
