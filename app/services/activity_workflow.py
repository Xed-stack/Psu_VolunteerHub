"""Shared schedule and private-document rules for activity workspaces."""
import io
import json
import re
import uuid
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from xml.etree import ElementTree
from flask import abort, current_app
from werkzeug.utils import secure_filename


def local_now():
    return datetime.now(timezone(timedelta(hours=8))).replace(tzinfo=None)


def schedule_version(event):
    from itsdangerous import URLSafeSerializer

    signer = URLSafeSerializer(current_app.secret_key, salt='activity-schedule')
    return signer.dumps([event.id, event.campus_id, event.date.isoformat(),
                         event.end_date.isoformat() if event.end_date else None,
                         (event.cancellation_deadline or event.date).isoformat()])


def activity_edit_version(event):
    """Keep editable content out of the URL and signup review tokens."""
    from itsdangerous import Signer
    from app.services.activity_fields import primary_agency

    audience = event.audience or {}
    values = [
        schedule_version(event), event.title, event.description, event.location,
        event.category, event.slots, event.target_participants, event.conducting_department,
        primary_agency(event), audience.get('expected_partner_participants'),
        audience.get('expected_partner_agency_id'), event.cover_image_path,
        sorted((skill.id, skill.name) for skill in event.required_skills_rel),
        sorted(goal.id for goal in event.sdgs),
    ]
    signer = Signer(current_app.secret_key, salt='activity-edit')
    return signer.get_signature(json.dumps(values)).decode('ascii')


def activity_ended(event, now=None):
    """Older activities without an end time close at their scheduled start."""
    return (now or local_now()) >= (event.end_date or event.date)


POST_ACTIVITY_FORMS = ('post_evaluation', 'terminal_report', 'client_survey')


def can_verify_evidence(event, kind, document, role, now=None):
    """Allow review of required post-activity forms without reopening evidence decisions."""
    if not document or document.get('correction_requested_at'):
        return False
    if not activity_ended(event, now) or document.get('replaces_milestone_id'):
        return True
    return (role == 'coordinator' and kind in POST_ACTIVITY_FORMS
            and event.lifecycle_status == 'approved' and not document.get('verified_at'))


ATTENDANCE_HOURS = ('Attendance opens 30 minutes before the scheduled start and closes at '
                    'midnight after the scheduled end date (Philippine time).')


def attendance_changes(form):
    if form.get('mark_all_attended'):
        abort(400)
    try:
        if 'attendance_changes' in form:
            rows = json.loads(form['attendance_changes'])
            if not isinstance(rows, list) or not rows or any(
                not isinstance(row, list) or len(row) != 3 or type(row[0]) is not int
                or row[1] not in ('present', 'absent') or row[2] not in ('', 'present', 'absent', 'excused')
                for row in rows
            ):
                abort(400)
            ids, statuses, originals = zip(*rows)
            expected = dict(zip(ids, originals))
        else:
            ids = [int(value) for value in form.getlist('registration_id')]
            statuses = form.getlist('status')
            if len(ids) > 100:
                abort(400)
            originals = form.getlist('original_status')
            if originals and (len(originals) != len(ids) or any(
                    value not in ('', 'present', 'absent', 'excused') for value in originals)):
                abort(400)
            if any(value not in ('', 'present', 'absent', 'excused') for value in statuses):
                abort(400)
            # Older forms can mark a blank row but cannot replace an existing mark.
            expected = {identity: original for identity, original, status in
                        zip(ids, originals or [''] * len(ids), statuses) if status}
    except (ValueError, TypeError):
        abort(400)
    if len(ids) != len(set(ids)) or len(statuses) != len(ids):
        abort(400)
    return ids, statuses, expected


def attendance_conflict(rows, expected):
    return any(
        row.id in expected and expected[row.id] != (row.attendance_record.status if row.attendance_record else '')
        for row in rows)


def attendance_start(event):
    return event.date - timedelta(minutes=30)


def attendance_close(event):
    return datetime.combine(event.end_date.date() + timedelta(days=1), datetime.min.time())


def attendance_open(event, now=None):
    now = now or local_now()
    return (event.lifecycle_status == 'approved' and event.end_date is not None
            and event.end_date > event.date
            and attendance_start(event) <= now < attendance_close(event))


def external_registration_open(event, now=None):
    now = now or local_now()
    return event.lifecycle_status == 'approved' and (
        now < event.date if event.end_date is None
        else event.end_date > event.date and now < event.end_date)


def validate_cover(content, filename):
    from PIL import Image, UnidentifiedImageError
    suffix = Path(filename).suffix.lower()
    if suffix not in ('.jpg','.jpeg','.png','.webp') or len(content) > 5 * 1024 * 1024:
        raise ValueError('Choose a JPEG, PNG, or WebP cover image up to 5 MB.')
    try:
        with Image.open(io.BytesIO(content)) as image:
            detected = image.format
            image.verify()
        if suffix not in {'JPEG':('.jpg','.jpeg'),'PNG':('.png',),'WEBP':('.webp',)}.get(detected,()):
            raise ValueError('The image contents must match its filename.')
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError('Choose a valid cover image.') from exc


def stage_cover(file):
    content = file.read(5 * 1024 * 1024 + 1)
    suffix = Path(file.filename).suffix.lower()
    name = (secure_filename(Path(file.filename).stem)[:120] or 'cover') + suffix
    validate_cover(content,name)
    folder = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'draft-uploads'
    folder.mkdir(parents=True,exist_ok=True)
    stored = uuid.uuid4().hex
    (folder / stored).write_bytes(content)
    return dict(path=stored,name=name)


def docx_text(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            info = archive.getinfo('word/document.xml')
            if info.file_size > 5 * 1024 * 1024:
                raise ValueError('The document text is too large.')
            root = ElementTree.fromstring(archive.read(info))
            return '\n'.join(''.join(p.itertext()) for p in root.iter(
                '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p'))
    except (KeyError, zipfile.BadZipFile, ElementTree.ParseError, RuntimeError, OSError) as exc:
        raise ValueError('Choose a valid DOCX document.') from exc


def save_document(file):
    if not file or not file.filename:
        raise ValueError('Choose a PDF or DOCX document.')
    name = secure_filename(file.filename)
    suffix = Path(name).suffix.lower()
    data = file.read(10 * 1024 * 1024 + 1)
    if len(data) > 10 * 1024 * 1024:
        raise ValueError('Documents must be 10 MB or smaller.')
    text = ''
    if suffix == '.pdf' and data.startswith(b'%PDF-'):
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data))
            text = '\n'.join(page.extract_text() or '' for page in reader.pages[:50])
        except Exception:
            # Scanned/encrypted proposals remain attachable for manual review.
            text = ''
    elif suffix == '.docx' and zipfile.is_zipfile(io.BytesIO(data)):
        text = docx_text(data)
    else:
        raise ValueError('Choose a valid PDF or DOCX document.')
    folder = Path(current_app.config['PRIVATE_UPLOAD_FOLDER']) / 'proposals'
    folder.mkdir(parents=True, exist_ok=True)
    stored = uuid.uuid4().hex + suffix
    (folder / stored).write_bytes(data)
    fields = {}
    for key, label in [('title', '(?:activity title|title)'), ('location', '(?:venue|location)'),
                       ('description', '(?:description|rationale)')]:
        match = re.search(r'^\s*' + label + r'\s*:\s*(.+)$', text, re.I | re.M)
        if match:
            fields[key] = match.group(1).strip()[:2000 if key == 'description' else 200]
    for key, label in [('date', '(?:start date|start)'), ('end_date', '(?:end date|end)')]:
        match = re.search(r'^\s*' + label + r'\s*:\s*(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2})', text, re.I | re.M)
        if match:
            fields[key] = match.group(1).replace(' ', 'T')
    return {'path': stored, 'name': name, 'readable': bool(text.strip())}, fields
