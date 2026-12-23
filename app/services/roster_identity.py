"""Activity-scoped participant matching. Never merge records based on a name."""
from unicodedata import normalize

from app.models import db
from app.models.event import Attendance, ExternalParticipant, Registration
from app.models.user import User


def key(value):
    return ' '.join(normalize('NFKC', value or '').split()).casefold()


OCCUPIED_STATUSES = ('confirmed', 'completed')


def occupied_slots(event_id):
    return Registration.query.filter(
        Registration.event_id == event_id, Registration.status.in_(OCCUPIED_STATUSES)
    ).count()


def registration_capacity(event_id, email):
    """Check duplicate emails and occupied slots from the same locked roster."""
    rows = (db.session.query(Registration.status, User.email, ExternalParticipant.email)
            .select_from(Registration)
            .outerjoin(User, User.id == Registration.user_id)
            .outerjoin(ExternalParticipant, ExternalParticipant.id == Registration.external_participant_id)
            .filter(Registration.event_id == event_id, Registration.status != 'cancelled')
            .with_for_update().all())
    address = key(email)
    duplicate = bool(address) and any(key(user or guest) == address for _, user, guest in rows)
    occupied = sum(status in OCCUPIED_STATUSES for status, _, _ in rows)
    return duplicate, occupied


def active_people(event_id, *, lock=False):
    query = (db.session.query(Registration.id, User.name, User.email, ExternalParticipant.name,
                              ExternalParticipant.email, Attendance.status)
             .select_from(Registration)
             .outerjoin(User, User.id == Registration.user_id)
             .outerjoin(ExternalParticipant, ExternalParticipant.id == Registration.external_participant_id)
             .outerjoin(Attendance, Attendance.registration_id == Registration.id)
             .filter(Registration.event_id == event_id, Registration.status != 'cancelled'))
    if lock:
        query = query.with_for_update()
    for identity, name, email, guest_name, guest_email, status in query:
        yield identity, key(name or guest_name), key(email or guest_email), status


def roster_conflicts(event_id, rows):
    """Check the complete batch against the locked event before inserting a group."""
    emails, names, names_without_email = {}, {}, {}
    conflicts = []
    for _, name, email, _ in active_people(event_id, lock=True):
        if email:
            emails[email] = 'the activity roster'
        elif name:
            names_without_email[name] = 'the activity roster'
        if name:
            names[name] = 'the activity roster'

    for number, row in enumerate(rows, 1):
        name = key(row[0])
        email = key(row[1]) if len(row) > 1 else ''
        match = emails.get(email) if email else None
        if match:
            conflicts.append(f'Row {number} uses an email already in {match}.')
        else:
            match = (names_without_email if email else names).get(name)
            if match:
                conflicts.append(f'Row {number} matches a name in {match} without a distinct email.')
        source = f'row {number}'
        names.setdefault(name, source)
        if email:
            emails.setdefault(email, source)
        else:
            names_without_email.setdefault(name, source)
    if conflicts:
        details = ' '.join(conflicts[:5])
        if len(conflicts) > 5:
            details += f' Plus {len(conflicts) - 5} more conflicts.'
        return (details + ' No rows saved. Remove repeats or provide distinct full names and individual emails.')


def repeated_presence(event_id, changes=None):
    """Check proposed final marks, allowing corrections that remove a duplicate."""
    seen = {}
    for identity, _, email, status in active_people(event_id, lock=changes is not None):
        if not email or ((changes or {}).get(identity) or status) != 'present':
            continue
        if email in seen and (changes is None or 'present' in (changes.get(identity), changes.get(seen[email]))):
            return True
        seen[email] = identity
    return False
