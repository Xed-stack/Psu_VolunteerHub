"""University calendar reference. No holiday is counted until a file is supplied."""
import json
from datetime import date
from pathlib import Path


def configured():
    from app.models.simple_hub import UniversityCalendar
    return UniversityCalendar.query.filter_by(is_configured=True).order_by(
        UniversityCalendar.id.desc()).first()


def holidays():
    calendar = configured()
    if calendar is None:
        return set()
    values = set()
    for value in calendar.holidays or []:
        try:
            values.add(date.fromisoformat(str(value)))
        except ValueError:
            continue
    return values


def is_configured():
    return configured() is not None


def configure(path, reference, uploaded_by_id=None):
    """Import a JSON list of ISO dates. Explicit CLI action only."""
    source = Path(path)
    if not source.is_file():
        raise ValueError('Provide a university calendar file.')
    try:
        values = json.loads(source.read_text(encoding='utf-8'))
    except (ValueError, OSError) as exc:
        raise ValueError('The calendar file must be a JSON list of ISO dates.') from exc
    if not isinstance(values, list):
        raise ValueError('The calendar file must be a JSON list of ISO dates.')
    for value in values:
        try:
            date.fromisoformat(str(value))
        except ValueError as exc:
            raise ValueError('The calendar file contains an invalid date.') from exc
    from app.models import db
    from app.models.simple_hub import UniversityCalendar
    row = UniversityCalendar(reference=reference[:120], holidays=list(values),
                             is_configured=True, uploaded_by_id=uploaded_by_id)
    db.session.add(row)
    db.session.commit()
    return row
