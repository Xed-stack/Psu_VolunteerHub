"""Generated downloads must stay readable and faithful to the saved version."""
import csv
from copy import deepcopy
from datetime import datetime
from io import BytesIO, StringIO
from zipfile import ZipFile

from openpyxl import load_workbook
from pypdf import PdfReader

from app.services import hub_reports as reports


def snapshot():
    activity = dict(title='=1+2', reference='A-1', campus='Lingayen', category='Education',
                    start='2026-11-04T09:30:00', categories=['69-1', '82-2'],
                    conducted=True, participated=None, recorded_present=0,
                    beneficiary_encounters=None, evidence_versions={'terminal_report': {
                        'name': 'Report.pdf', 'path': 'private/should-never-appear.pdf'}})
    return dict(title='Literacy & outreach', campus='Lingayen', reference='QR-1',
                period='2026 Q4', status='endorsed', version=3, scope='quarterly',
                overall_count=1, activities=[activity], attendance_verified=0,
                expected={'volunteers': '15', 'outcomes': 'Reading practice'},
                actual={'reported_volunteers': '0', 'outcomes': 'Reading <A> & B',
                        'recommendations': '=1+1', 'private_note': 'should-never-appear'},
                evidence_index=[dict(activity='A-1', kind='terminal_report',
                                     document='Report.pdf', version=2)])


def test_report_preserves_unknowns_zeroes_and_official_fields():
    data = snapshot()
    data['form_statuses'] = {
        'proposal': {'status': 'required', 'reason': 'Campus project',
                     'document': {'name': 'Proposal.pdf', 'path': 'should-never-appear'}},
        'impact_analysis': {'status': 'required', 'reason': 'should-never-appear'},
    }
    before = deepcopy(data)
    pdf = PdfReader(reports.export_pdf(data))
    text = ' '.join(page.extract_text() for page in pdf.pages)
    for value in ('Reading <A> & B', 'Reading practice', 'Not recorded', 'A-1',
                  'Proposal.pdf', 'Campus project', 'Report.pdf', 'Terminal report', 'Recommendations', 'Page 1'):
        assert value in text
    assert 'should-never-appear' not in text
    assert '\nNo\n' not in text
    book = load_workbook(reports.export_xlsx(data))
    assert list(book['Form decisions'].values)[1][1:] == ('Required', 'Campus project', 'Proposal.pdf')
    sheet = book['Activities']
    assert sheet['A2'].data_type == 's' and sheet['A2'].value == '=1+2'
    assert sheet['C2'].value == datetime(2026, 11, 4, 9, 30)
    assert sheet['F2'].value is None and sheet['K2'].value == 0
    assert sheet.auto_filter.ref == 'A1:K2' and sheet.freeze_panes == 'B2'
    assert sheet.print_title_rows and sheet.page_setup.fitToHeight == 0
    assert sheet['A1'].alignment.wrap_text and sheet['A1'].font.bold
    assert ('Volunteers', '15', '0') in list(book['Reported results'].values)
    for tab in book:
        for row in tab.rows:
            for cell in row:
                assert cell.data_type != 'f'
                assert 'should-never-appear' not in str(cell.value)
    assert data == before


def test_large_report_has_page_numbers_and_no_lost_narrative():
    data = snapshot()
    narrative = ('Reading and writing.\n' * 88) + 'Final observation'
    data['actual']['outcomes'] = narrative
    data['activities'] = [dict(data['activities'][0], title='Children and families ' * 9,
                               reference=f'ACT-{n:03}') for n in range(35)]
    data['overall_count'] = 35
    pages = PdfReader(reports.export_pdf(data)).pages
    assert len(pages) > 2
    for n, page in enumerate(pages, 1):
        assert f'Page {n}' in page.extract_text()
    text = '\n'.join(page.extract_text() for page in pages)
    assert 'Final observation' in text and text.count('ACT-') == 35
    sheet = load_workbook(reports.export_xlsx(data))['Reported results']
    assert ''.join(row[2] for row in sheet.values if row[0].startswith('Outcomes')) == narrative


def test_package_identifies_sources_without_summing_overlapping_counts():
    data = snapshot()
    data.update(scope='consolidated', saved_on='2026-11-12T08:00:00',
                sources=[dict(reference=ref, campus='Lingayen', period='2026',
                              title='Saved report', version=2, activity_count=1)
                         for ref in ('Q4-001', 'AR-001')])
    with ZipFile(reports.export_package(data)) as package:
        assert set(package.namelist()) == {'summary.pdf', 'report.xlsx', 'activities.csv'}
        book = load_workbook(BytesIO(package.read('report.xlsx')))
        assert book['Activities'].max_row == 2
        assert [row[2] for row in list(book['Source reports'].values)[1:]] == ['Q4-001', 'AR-001']
        csv_data = package.read('activities.csv')
        assert csv_data.startswith(b'\xef\xbb\xbf')
        row, = csv.DictReader(StringIO(csv_data.decode('utf-8-sig')))
        assert row['activity_title'] == "'=1+2"
        assert row['recorded_present'] == '0' and row['participated'] == ''
        assert row['evidence_forms'] == 'Terminal report'
        assert row['package_status'] == 'endorsed'
        assert 'should-never-appear' not in str(row)
        text = ''.join(p.extract_text() for p in PdfReader(BytesIO(package.read('summary.pdf'))).pages)
        assert 'Q4-001' in text and 'AR-001' in text
