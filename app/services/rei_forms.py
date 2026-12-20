"""Read completed outreach forms locally. Only verified evidence supplies actual results."""
import re
from xml.etree import ElementTree
from zipfile import ZipFile

from pypdf import PdfReader

from app.services.proposal_record import BENEFICIARIES, OUTCOMES, _paragraph_text


def _layout(source):
    tables = []
    with source['path'].open('rb') as stream:
        if source['name'].lower().endswith('.docx'):
            with ZipFile(stream) as package:
                part = package.getinfo('word/document.xml')
                if part.file_size > 5 * 1024 * 1024:
                    return [], []
                root = ElementTree.fromstring(package.read(part))
            lines = [_paragraph_text(p).strip() for p in root.findall('.//{*}p')]
            for table in root.findall('.//{*}tbl'):
                tables.append([[' '.join(_paragraph_text(p).strip() for p in cell.findall('.//{*}p')).strip()
                                for cell in row.findall('{*}tc')] for row in table.findall('{*}tr')])
            return lines, tables
        pages = PdfReader(stream).pages
        if len(pages) > 50:
            return [], []
        lines = []
        for page in pages:
            block = []
            for line in (page.extract_text(extraction_mode='layout') or '').splitlines() + ['']:
                lines.append(line.strip())
                cells = re.split(r'\s*\|\s*|\s{2,}', line.strip())
                if len(cells) > 1:
                    block.append(cells)
                elif block and line.strip():
                    tables.append(block)
                    block = []
            if block:
                tables.append(block)
        return lines, tables


def _one(values):
    options = {v.strip() for v in values if v.strip()}
    if len(options) == 1:
        value = options.pop()
        if len(value) <= 2000 and any(c.isalnum() for c in value):
            return value
    return ''


def _terminal(lines, tables, labels):
    values = {}
    for label, key in labels.items():
        candidates = []
        for index, line in enumerate(lines):
            name, sep, raw = line.partition(':')
            if not sep or name.strip().casefold() != label or not raw.strip():
                continue
            following = lines[index + 1] if index + 1 < len(lines) else ''
            if (following and ':' not in following) or '  ' in raw.strip():
                candidates = []
                break
            candidates.append(raw)
        if value := _one(candidates):
            values[key] = value
    columns = {}
    for table in tables:
        for index, row in enumerate(table):
            header = [cell.casefold() for cell in row]
            if (len(header) == 5 and header[:3] == ['planned output', 'target', 'actual accomplishment results']
                    and header[3].startswith('outcome indicators') and header[4] == 'means of verification'):
                fields = {2: 'services', 3: 'outcomes'}
            elif len(header) == 4 and header[:3] == ['challenge', 'cause', 'action taken']:
                fields = {0: 'challenges'}
            elif header == ['recommendation', 'responsible unit', 'timeframe']:
                fields = {0: 'recommendations'}
            else:
                continue
            for cells in table[index + 1:]:
                if len(cells) != len(header):
                    break
                if (cells[0].casefold().startswith(('example:', 'e.g.', 'sample:'))
                        or '52 participants trained' in cells and '50 participants' in cells
                        and any('35% average knowledge gain' in cell for cell in cells)):
                    continue
                for column, key in fields.items():
                    text = cells[column].strip()
                    if text and not text.startswith(('(', '[', '_')) and any(c.isalnum() for c in text):
                        columns.setdefault(key, []).append(text)
            break
    for key, entries in columns.items():
        summary = '; '.join(dict.fromkeys(entries))
        if key not in values and len(summary) <= 2000:
            values[key] = summary
    return values


def _evaluation(text):
    values = {}
    for label, key in [('actual number of beneficiaries', 'beneficiaries'),
                       ('number of actual volunteers', 'reported_volunteers')]:
        matches = re.findall(r'(?im)\b' + label + r'[ \t]*:[ \t]*([^\n]*)', text)
        count = _one(matches)
        if re.fullmatch(r'[0-9]{1,9}', count):
            values[key] = count
    outcomes = ['Increased Access to Services', 'Improved Skills and Knowledge',
                'Distribution of Materials / Resources', 'Enhanced Facilities / Infrastructure',
                'Documented Participation', 'Partnerships and Linkages Formed', *OUTCOMES[6:]]
    for key, choices in [('beneficiary_groups', BENEFICIARIES), ('outcomes', outcomes)]:
        marked = [option for option in choices if re.search(
            r'(?:☑|☒|\[x\])\s*' + re.escape(option) + r'(?=$|\s|☐|☑|☒|\[)', text, re.I)]
        if marked:
            values[key] = ', '.join(marked)
    return values


def _rating_review(tables):
    ratings = []
    for table in tables:
        if len(table) < 3 or 'rating' not in [cell.casefold() for cell in table[0]]:
            continue
        if table[1][1:6] != ['1', '2', '3', '4', '5']:
            continue
        for row in table[2:]:
            if len(row) < 6 or not row[0]:
                continue
            marks = [i for i, cell in enumerate(row[1:6], 1)
                     if cell.strip().casefold() in ('x', '[x]', '✓', '✔', '☑', '☒', str(i))]
            ratings.append(marks[0] if len(marks) == 1 else None)
    return ratings


def read_results(source, kind, labels=None, *, review=None):
    try:
        lines, tables = _layout(source)
    except Exception:
        # Damaged, scanned or encrypted documents remain available for manual review.
        return {}
    text = '\n'.join(lines)
    if kind == 'terminal_report':
        return _terminal(lines, tables, labels or {})
    if kind == 'post_evaluation':
        if review is not None:
            review['ratings'] = _rating_review(tables)
        return _evaluation(text)
    if kind == 'client_survey':
        # Only carry the designated office's completed rating, never respondent details.
        score = _one(re.findall(r'(?im)^total score:[ \t]*([^\n]+)$', text))
        rating = _one(re.findall(r'(?im)^computed rating:[ \t]*([^\n]+)$', text))
        if review is not None:
            count = _one(re.findall(r'(?im)^(?:number of respondents|response count|total responses):[ \t]*([0-9]{1,9})[ \t]*$', text))
            review['responses'] = int(count) if count else None
            review['score'] = int(score) if re.fullmatch(r'[0-9]{1,2}', score) else None
            review['rating'] = rating if re.fullmatch(r'[0-9]{1,3}%', rating) else None
        if (re.fullmatch(r'[0-9]{1,2}', score) and 10 <= int(score) <= 50
                and rating == f'{int(score) * 2}%'):
            return {'survey_summary': f'Individual CSS rating {rating} ({score}/50)'}
    return {}
