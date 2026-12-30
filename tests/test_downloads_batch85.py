"""Exercise real download routes with isolated, overlapping campus reports."""
import csv
from io import BytesIO, StringIO
from zipfile import ZipFile

from openpyxl import load_workbook
from pypdf import PdfReader

from app.models import db
from app.models.simple_hub import ReportExport
from app.services import hub_reports as reports
from tests.test_consolidated_analytics import app, login, make_flow, make_report


def pdf_text(body):
    pages = PdfReader(BytesIO(body)).pages
    for page in pages:
        assert sorted(round(x) for x in (page.mediabox.width, page.mediabox.height)) == [595, 842]
    return ' '.join(page.extract_text() for page in pages)


def test_downloads_match_saved_version_and_preserve_access_and_history(app):
    with app.app_context():
        flow = make_flow(app, codes=('69-1',))
        event, report = flow['event'], flow['report']
        event.title = 'Peña & Muñoz'
        annual = make_report(app, report.campus_id, 'AR-85', event,
                             codes=('82-2',), quarter=None, scope='annual')
        package = reports.build_consolidation([annual, report], 2026)
        event.title = 'Later edit'
        db.session.commit()
        saved = package.frozen['activities'][0]
        campus = f'/hub/reports/{report.id}'
        batch = f'/hub/reports/consolidation/{package.id}/export/'
        formats = ('csv', 'xlsx', 'pdf', 'zip')
        for role in ('coordinator_a', 'coordinator_b', 'volunteer'):
            client = login(app.test_client(), app, role)
            for fmt in formats:
                assert client.get(batch + fmt).status_code == 403
            for fmt in ('pdf', 'xlsx'):
                assert client.get(f'{campus}/export/{fmt}').status_code == 403
            if role == 'coordinator_b':
                assert client.get(campus).status_code == 403
        history = ReportExport.query.filter_by(report_id=report.id)
        assert history.count() == 0
        director = login(app.test_client(), app, 'director')
        for fmt in ('pdf', 'xlsx'):
            assert director.get(f'{campus}/export/{fmt}').status_code == 200
        assert sorted((r.format, r.actor_id) for r in history) == [
            (fmt, app.extra['users']['director']) for fmt in ('pdf', 'xlsx')]
        files = {}
        for fmt in formats:
            response = director.get(batch + fmt)
            assert response.status_code == 200
            assert f'{package.reference}-v{package.version}.{fmt}' in response.headers['Content-Disposition']
            files[fmt] = response.data
        with ZipFile(BytesIO(files['zip'])) as archive:
            assert archive.read('activities.csv') == files['csv']
            assert pdf_text(archive.read('summary.pdf')) == pdf_text(files['pdf'])
            zipped = load_workbook(BytesIO(archive.read('report.xlsx')))
        book = load_workbook(BytesIO(files['xlsx']))
        assert book.sheetnames == zipped.sheetnames
        for sheet in book:
            assert list(sheet.values) == list(zipped[sheet.title].values)
            assert str(sheet.page_setup.paperSize) == sheet.PAPERSIZE_A4
        sheet = book['Activities']
        assert sheet.page_setup.fitToWidth == 1 and sheet.print_title_rows
        assert sheet.max_row == 2
        row, = csv.DictReader(StringIO(files['csv'].decode('utf-8-sig')))
        assert row['activity_title'] == sheet['A2'].value == saved['title'] == 'Peña & Muñoz'
        assert row['activity_reference'] == sheet['B2'].value == saved['reference']
        assert int(row['recorded_present']) == sheet['K2'].value == saved['recorded_present'] == 1
        assert int(row['beneficiary_encounters']) == sheet['G2'].value == saved['beneficiary_encounters'] == 5
        text = pdf_text(files['pdf'])
        assert saved['title'] in text and 'Later edit' not in text


def test_excel_continuation_preserves_words_and_unbroken_text():
    for value in ('Reading and writing. ' * 95, 'x' * 900, 'line\n' * 60):
        parts = list(reports._chunks(value))
        assert len(parts) > 1 and ''.join(parts) == value
        if ' ' in value:
            for left, right in zip(parts, parts[1:]):
                assert left.endswith(' ') or right.startswith(' ')
