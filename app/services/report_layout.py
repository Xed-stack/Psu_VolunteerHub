"""Print and spreadsheet formatting for generated reports only."""
from textwrap import wrap
from xml.sax.saxutils import escape

BLUE = '00408B'
INK = '102A46'
PALE = 'EFF5FC'


def display(value):
    if value is None or value == '':
        return 'Not recorded'
    if isinstance(value, bool):
        return 'Yes' if value else 'No'
    return str(value)


def report_table(rows, widths):
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import LongTable, Paragraph

    header = ParagraphStyle('Column', fontName='Helvetica-Bold', fontSize=9,
                            leading=11, textColor='#FFFFFF')
    body = ParagraphStyle('Value', fontSize=9, leading=12, textColor='#' + INK)
    cells = [[Paragraph(escape(display(v)).replace('\n', '<br/>'), body if i else header)
              for v in row] for i, row in enumerate(rows)]
    return LongTable(cells, colWidths=widths, repeatRows=1, splitInRow=1, hAlign='LEFT',
                     style=[('BACKGROUND', (0, 0), (-1, 0), '#' + BLUE),
                            ('LINEBELOW', (0, 0), (-1, 0), 1.4, '#F6BF22'),
                            ('ROWBACKGROUNDS', (0, 1), (-1, -1), ['#FFFFFF', '#' + PALE]),
                            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                            ('TOPPADDING', (0, 0), (-1, -1), 4),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 4)])


def build_pdf(document, story):
    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFillColor('#' + BLUE)
        canvas.setFont('Helvetica-Bold', 9)
        canvas.drawString(doc.leftMargin, 26, 'Pangasinan State University   /   Volunteer Hub')
        canvas.drawRightString(doc.pagesize[0] - doc.rightMargin, 26, f'Page {doc.page}')
        canvas.restoreState()

    document.bottomMargin = max(42, document.bottomMargin)
    document.build(story, onFirstPage=footer, onLaterPages=footer)


def _format_chart(chart):
    from openpyxl.chart import LineChart
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.drawing.line import LineProperties

    horizontal = getattr(chart, 'type', None) == 'bar'
    chart.x_axis.axPos, chart.y_axis.axPos = ('l', 'b') if horizontal else ('b', 'l')
    for axis in (chart.x_axis, chart.y_axis):
        axis.delete = False
        axis.tickLblPos = 'nextTo'
    if chart.title:
        chart.title.overlay = False
    if chart.y_axis.majorGridlines:
        chart.y_axis.majorGridlines.spPr = GraphicalProperties(
            ln=LineProperties(solidFill='D3DFEB'))
    chart.varyColors = False
    if len(chart.series) == 1:
        chart.legend = None
    elif chart.legend:
        chart.legend.position = 'b'
        chart.legend.overlay = False
    if isinstance(chart, LineChart):
        chart.smooth = False
        chart.y_axis.scaling.min = 0
    for series, color in zip(chart.series, (BLUE, 'F6BF22')):
        if isinstance(chart, LineChart):
            series.smooth = False
        series.graphicalProperties.solidFill = color
        series.graphicalProperties.line.solidFill = color


def format_workbook(book, title, *, sections=None):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.page import PageMargins

    book.properties.title = title
    book.properties.creator = 'PSU Volunteer Hub'
    fonts = {heading: Font(name='Calibri', size=11, bold=heading, color='FFFFFF' if heading else INK)
             for heading in (True, False)}
    fills = {color: PatternFill('solid', fgColor=color) for color in (BLUE, PALE, 'FFFFFF')}
    alignments = {side: Alignment(horizontal=side, vertical='top', wrap_text=True)
                  for side in ('left', 'right')}
    for sheet in book:
        for chart in sheet._charts:
            _format_chart(chart)
        columns = sheet.max_column
        header_rows = (sections or {}).get(sheet.title, {1})
        table = sheet.title not in ('Summary', 'Scope')
        sheet.sheet_view.showGridLines = False
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.paperSize = sheet.PAPERSIZE_A4
        sheet.page_setup.orientation = 'landscape' if columns > 3 or sheet._charts else 'portrait'
        saved_activities = sheet.title == 'Activities' and columns == 11
        sheet.page_setup.fitToWidth = 1 if saved_activities else (columns + 9) // 10
        sheet.page_setup.fitToHeight = 0
        sheet.page_margins = PageMargins(left=.3, right=.3, top=.6, bottom=.6, header=.25, footer=.25)
        sheet.oddHeader.left.text = 'PSU Volunteer Hub'
        sheet.oddHeader.right.text = title.replace('&', '&&')[:90]
        sheet.oddFooter.left.text = '&A'
        sheet.oddFooter.right.text = 'Page &P of &N'
        if table:
            sheet.freeze_panes = sheet.freeze_panes or 'B2'
            sheet.print_title_rows = '1:1'
            if columns > 10:
                sheet.print_title_cols = 'A:A'
            if sheet.max_row > 1 and sheet.title not in ('Verified Attendance by Sex', 'Form decisions', 'Reported results'):
                sheet.auto_filter.ref = sheet.dimensions
        widths = []
        for index, column in enumerate(sheet.columns, 1):
            longest = max(len(str(cell.value or '')) for cell in column)
            width = min(42 if index == 1 or columns < 8 else 26, max(14, longest + 3))
            if saved_activities:
                width = min(width, 32 if index == 1 else 16)
            if sheet.title == 'Scope':
                width = 74 if index == 1 else 18
            if sheet.title == 'Summary':
                width = [32, 58, 16][index - 1]
            if sheet.title == 'Reported results':
                width = [25, 49, 49][index - 1]
                sheet.page_setup.orientation = 'landscape'
            if any(cell.is_date for cell in column):
                width = max(24, width)
            widths.append(width)
            sheet.column_dimensions[get_column_letter(index)].width = width
        for number, row in enumerate(sheet.rows, 1):
            heading = number in header_rows
            lines = 1
            for cell, width in zip(row, widths):
                if cell.data_type in ('f', 'e'):
                    cell.data_type = 's'
                if cell.is_date:
                    cell.number_format = 'yyyy-mm-dd hh:mm:ss'
                numeric = cell.data_type == 'n' and cell.value is not None
                cell.font = fonts[heading]
                cell.fill = fills[BLUE if heading else PALE if number % 2 == 0 else 'FFFFFF']
                cell.alignment = alignments['right' if numeric else 'left']
                if cell.value is not None:
                    lines = max(lines, sum(max(1, len(wrap(line, width=max(8, int(width * .8)))))
                                           for line in str(cell.value).split('\n')))
            sheet.row_dimensions[number].height = min(409, 16 * lines + 10)
