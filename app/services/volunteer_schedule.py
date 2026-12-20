"""Volunteer schedule checks and single-activity calendar downloads."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import aliased

from app.models.event import Event, Registration


def listing_conflict(user_id):
    """Correlate each result with the volunteer's other confirmed activities."""
    booked = aliased(Event)
    return (select(booked.id).join(Registration, Registration.event_id == booked.id)
            .where(Registration.user_id == user_id, Registration.status == 'confirmed',
                   booked.lifecycle_status == 'approved', booked.id != Event.id,
                   or_(booked.date < Event.end_date,
                       and_(Event.end_date.is_(None), booked.date <= Event.date)),
                   or_(booked.end_date > Event.date,
                       and_(booked.end_date.is_(None), booked.date >= Event.date)))
            .correlate(Event).exists())


def conflicts(event, user_id):
    # When a time range is unknown, only compare its recorded start.
    starts_before_end = (Event.date < event.end_date if event.end_date
                         else Event.date <= event.date)
    return (Event.query.join(Registration, Registration.event_id == Event.id)
            .filter(Registration.user_id == user_id, Registration.status == 'confirmed',
                    Event.id != event.id, Event.lifecycle_status == 'approved',
                    starts_before_end,
                    (Event.end_date > event.date) |
                    (Event.end_date.is_(None) & (Event.date >= event.date)))
            .order_by(Event.date, Event.id).all())


def _text(value):
    value = ' '.join((value or '').split())
    return value.replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,')


def _fold(line):
    """Fold iCalendar lines at 75 octets without splitting UTF-8 characters."""
    size = 0
    parts = []
    for char in line:
        width = len(char.encode('utf-8'))
        if size + width > 75:
            parts.append('\r\n ')
            size = 1
        parts.append(char)
        size += width
    return ''.join(parts)


def calendar_file(event):
    def utc(value):
        local = value.replace(tzinfo=timezone(timedelta(hours=8)))
        return local.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')

    lines = [
        'BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//PSU//Volunteer Hub//EN',
        'BEGIN:VEVENT', f'UID:activity-{event.id}@volunteer.psu.edu.ph',
        datetime.now(timezone.utc).strftime('DTSTAMP:%Y%m%dT%H%M%SZ'),
        'DTSTART:' + utc(event.date),
    ]
    if event.end_date and event.end_date > event.date:
        lines.append('DTEND:' + utc(event.end_date))
    lines.append('SUMMARY:' + _text(event.title))
    if event.location:
        lines.append('LOCATION:' + _text(event.location))
    lines.extend(['END:VEVENT', 'END:VCALENDAR'])
    return '\r\n'.join(map(_fold, lines)) + '\r\n'
