"""CSV, PDF and zip files of the reports in reports.py.

Only layout here: every figure comes from reports.py, so a file always
matches its page. PDFs are drawn with ReportLab, landscape US letter.
"""

import csv
import io
import zipfile
from datetime import datetime

from django.http import HttpResponse
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, Line, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from .reports import text

PAGE = landscape(letter)
STYLES = getSampleStyleSheet()
TITLE = ParagraphStyle('ReportTitle', parent=STYLES['Title'], alignment=0, fontSize=18, spaceAfter=6)
HEADING = ParagraphStyle('ReportHeading', parent=STYLES['Heading2'], fontSize=13, spaceBefore=10, spaceAfter=4)
CELL = ParagraphStyle('ReportCell', parent=STYLES['Normal'], fontSize=7, leading=8.5)
HEAD_CELL = ParagraphStyle('ReportHeadCell', parent=CELL, fontName='Helvetica-Bold')
NOTE = ParagraphStyle('ReportNote', parent=STYLES['Normal'], fontSize=9, textColor=colors.HexColor('#555555'))


def attachment(content, filename, content_type):
    response = HttpResponse(content, content_type=content_type)
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


# ------------------------------------------------------------------ CSV

def csv_text(header, columns, rows):
    """A CSV with '#' header lines, then a heading row and the rows. Each
    header line is a (label, value) pair, a bare string, or '' for a blank
    '#' line."""
    out = io.StringIO()
    for line in header:
        if isinstance(line, tuple):
            out.write(f'#{line[0]}: {line[1]}\n')
        else:
            out.write(f'#{line}\n')
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(columns)
    writer.writerows(rows)
    return out.getvalue()


def unols_csv_text(report):
    header = (['UNOLS TENSION MEMBER REPORT'] + report.header + ['', 'Casts per deployment:']
              + report.deployments + [''])
    return csv_text(header, report.columns, report.rows)


def unols_csv(report):
    return attachment(unols_csv_text(report), f'{report.filename}.csv', 'text/csv')


def cast_table_csv(columns, rows):
    return attachment(csv_text([], columns, rows), 'cast_table.csv', 'text/csv')


def cruise_csv_text(report):
    cruise = report.cruise
    header = [('Cruise', cruise.number), ('Start date', text(cruise.startdate)),
              ('End date', text(cruise.enddate)), ('Vessel', report.vessel),
              ('Institution', report.institution), '']
    for winch in report.winches:
        header += [('Winch', winch.name), ('  Cast count', winch.cast_count),
                   ('  Max tension (lbs)', text(winch.max_tension)),
                   ('  Max payout (m)', text(winch.max_payout)), '']
    return csv_text(header, report.columns, report.rows)


def cruise_csv(report):
    return attachment(cruise_csv_text(report), f'{report.filename}.csv', 'text/csv')


# ------------------------------------------------------------------ PDF

def footer(title):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(colors.HexColor('#555555'))
        canvas.drawString(0.5 * inch, 0.35 * inch, f'{title} · made by WireLog {datetime.now():%Y-%m-%d %H:%M}')
        canvas.drawRightString(PAGE[0] - 0.5 * inch, 0.35 * inch, f'Page {doc.page}')
        canvas.restoreState()
    return draw


def pdf_bytes(title, story):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=PAGE, title=title, author='WireLog',
                            leftMargin=0.5 * inch, rightMargin=0.5 * inch,
                            topMargin=0.5 * inch, bottomMargin=0.6 * inch)
    doc.build(story, onFirstPage=footer(title), onLaterPages=footer(title))
    return buffer.getvalue()


def data_table(columns, rows, widths=None, highlight=None):
    """A table that repeats its heading row on each page. `highlight` maps
    a row index to a background colour."""
    data = [[Paragraph(str(c), HEAD_CELL) for c in columns]]
    data += [[Paragraph(str(v).replace('&', '&amp;').replace('<', '&lt;'), CELL) for v in row] for row in rows]
    table = Table(data, colWidths=widths, repeatRows=1)
    style = [
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e9ecef')),
        ('GRID', (0, 0), (-1, -1), 0.25, colors.HexColor('#adb5bd')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 2), ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
    ]
    for index, colour in (highlight or {}).items():
        style.append(('BACKGROUND', (0, index + 1), (-1, index + 1), colour))
    table.setStyle(TableStyle(style))
    return table


OVER_SWT = colors.HexColor('#f8d7da')


def over_swt(casts):
    """Rows to shade: casts whose max tension went past their safe
    working tension."""
    return {i: OVER_SWT for i, c in enumerate(casts)
            if c.maxtension is not None and c.safeworkingtension and c.maxtension > c.safeworkingtension}


def key_values(pairs, cols=2):
    """Label/value pairs laid out in `cols` pairs per line."""
    cells = []
    for label, value in pairs:
        cells += [Paragraph(f'<b>{label}</b>', NOTE), Paragraph(str(value).replace('&', '&amp;'), STYLES['Normal'])]
    width = 2 * cols
    data = [cells[i:i + width] + [''] * (width - len(cells[i:i + width])) for i in range(0, len(cells), width)]
    table = Table(data, hAlign='LEFT', colWidths=[1.4 * inch, 3.4 * inch] * cols)
    table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'),
                               ('TOPPADDING', (0, 0), (-1, -1), 1), ('BOTTOMPADDING', (0, 0), (-1, -1), 1)]))
    return table


def unols_story(report):
    deployments = ', '.join(f'{name}: {count}' for name, count in report.deployments)
    return [
        Paragraph('UNOLS tension member report', TITLE),
        key_values(report.header + [('Casts per deployment', deployments)]),
        Spacer(1, 4),
        Paragraph('Shaded casts went past their safe working tension.', NOTE),
        Spacer(1, 4),
        data_table(report.columns, report.rows, highlight=over_swt(report.casts)),
    ]


def unols_pdf(report):
    return attachment(pdf_bytes('UNOLS tension member report', unols_story(report)),
                      f'{report.filename}.pdf', 'application/pdf')


def tension_figure(winch, width=10 * inch, height=2.6 * inch):
    """Each cast's max tension through the cruise, with the safe working
    tension: a ReportLab drawing for the cruise PDF."""
    points = [(c.startdate.timestamp(), c.maxtension) for c in winch.casts
              if c.startdate and c.maxtension is not None]
    drawing = Drawing(width, height)
    drawing.add(String(0, height - 12, f'{winch.name}: max tension of each cast (lbs)',
                       fontName='Helvetica-Bold', fontSize=9))
    if not points:
        drawing.add(String(60, height / 2, 'No max tensions recorded.', fontName='Helvetica', fontSize=9, fillColor=colors.grey))
        return drawing
    plot = LinePlot()
    plot.x, plot.y = 50, 30
    plot.width, plot.height = width - 70, height - 55
    plot.data = [points]
    plot.lines[0].strokeColor = colors.HexColor('#007bff')
    plot.lines[0].strokeWidth = 0.75
    plot.lines[0].symbol = makeMarker('FilledCircle', size=3)
    xs = [x for x, _ in points]
    lo, hi = min(xs), max(xs)
    if hi == lo:
        lo, hi = lo - 3600, hi + 3600
    plot.xValueAxis.valueMin, plot.xValueAxis.valueMax = lo, hi
    plot.xValueAxis.valueSteps = [lo + (hi - lo) * i / 6 for i in range(7)]
    plot.xValueAxis.labelTextFormat = lambda v: datetime.fromtimestamp(v).strftime('%m-%d %H:%M')
    for axis in (plot.xValueAxis, plot.yValueAxis):
        axis.labels.fontName = 'Helvetica'
        axis.labels.fontSize = 7
    top = max([y for _, y in points] + [winch.swt or 0])
    plot.yValueAxis.valueMin = 0
    plot.yValueAxis.valueMax = top * 1.1 or 1
    drawing.add(plot)
    if winch.swt:
        y = plot.y + plot.height * winch.swt / plot.yValueAxis.valueMax
        drawing.add(Line(plot.x, y, plot.x + plot.width, y, strokeColor=colors.HexColor('#dc3545'),
                         strokeDashArray=[4, 3], strokeWidth=0.75))
        drawing.add(String(plot.x + plot.width - 2, y + 3, f'SWT {winch.swt:,.0f}', fontSize=7,
                           fontName='Helvetica', fillColor=colors.HexColor('#dc3545'), textAnchor='end'))
    return drawing


def cruise_story(report):
    cruise = report.cruise
    story = [
        Paragraph(f'Cruise report: {cruise.number}', TITLE),
        key_values([('Start date', text(cruise.startdate)), ('End date', text(cruise.enddate)),
                    ('Vessel', report.vessel), ('Institution', report.institution),
                    ('Casts', len(report.casts))]),
        Paragraph('Winches', HEADING),
        data_table(['Winch', 'Casts', 'Max tension (lbs)', 'Max payout (m)', 'Safe working tension (lbs)'],
                   [[w.name, w.cast_count, text(w.max_tension), text(w.max_payout), text(w.swt)]
                    for w in report.winches],
                   widths=[2.5 * inch, 1 * inch, 1.6 * inch, 1.6 * inch, 2 * inch]),
    ]
    if report.winches:
        story.append(Paragraph('Figures', HEADING))
        story += [KeepTogether([tension_figure(w), Spacer(1, 6)]) for w in report.winches]
    story += [Paragraph('Casts', HEADING),
              Paragraph('Shaded casts went past their safe working tension.', NOTE), Spacer(1, 4),
              data_table(report.columns, report.rows, highlight=over_swt(report.casts))]
    return story


def cruise_pdf_bytes(report):
    return pdf_bytes(f'Cruise report {report.cruise.number}', cruise_story(report))


def cruise_pdf(report):
    return attachment(cruise_pdf_bytes(report), f'{report.filename}.pdf', 'application/pdf')


def cruise_zip(report):
    """The cruise's PDF and CSV, and a UNOLS report (CSV and PDF) for each
    tension member used during it."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(f'{report.filename}.pdf', cruise_pdf_bytes(report))
        archive.writestr(f'{report.filename}.csv', cruise_csv_text(report))
        for unols in report.unols_reports:
            archive.writestr(f'UNOLS/{unols.filename}.csv', unols_csv_text(unols))
            archive.writestr(f'UNOLS/{unols.filename}.pdf',
                             pdf_bytes('UNOLS tension member report', unols_story(unols)))
    return attachment(buffer.getvalue(), f'{report.filename}.zip', 'application/zip')


SINCE_BREAK_TEST_COLUMNS = ['Tension member', 'Winch', 'Last break test', 'Breaking load (lbs)', 'Casts',
                            'Hours', 'Deepest payout (m)', 'Highest tension (lbs)',
                            'Lowest factor of safety', 'Factor of safety']


def since_break_test_rows(summaries):
    return [[str(s.wire), text(s.winch), text(s.since) or 'None on record', text(s.breaking_load),
             s.cast_count, text(s.hours), text(s.deepest_payout), text(s.highest_tension),
             text(s.lowest_factor_of_safety), text(s.factor_of_safety)] for s in summaries]


def since_break_test_pdf(summaries):
    story = [
        Paragraph('Since last break test', TITLE),
        Paragraph('Each active tension member\'s casts since its latest break test. The lowest factor of '
                  'safety is the breaking load over the highest tension; shaded rows went below the '
                  'tension member\'s factor of safety.', NOTE),
        Spacer(1, 8),
        data_table(SINCE_BREAK_TEST_COLUMNS, since_break_test_rows(summaries),
                   highlight={i: colors.HexColor('#f8d7da') for i, s in enumerate(summaries)
                              if s.below_factor_of_safety}),
    ]
    return attachment(pdf_bytes('Since last break test', story),
                      f'since_last_break_test_{datetime.now():%Y%m%d}.pdf', 'application/pdf')


def safe_working_tensions_pdf(postings):
    """The posting for the winch room: large type, one line per winch."""
    big = ParagraphStyle('PostingCell', parent=STYLES['Normal'], fontSize=14, leading=18)
    big_head = ParagraphStyle('PostingHead', parent=big, fontName='Helvetica-Bold', fontSize=15)
    data = [[Paragraph(h, big_head) for h in
             ('Winch', 'Tension member ID', 'Length (m)', 'Factor of safety', 'Safe working tension (lbs)')]]
    for p in postings:
        data.append([Paragraph(str(v), big) for v in (
            p.winch, p.wire, f'{p.length:.0f}' if p.length is not None else '',
            text(p.factor_of_safety), f'{p.swt:,.0f}' if p.swt is not None else '')])
    table = Table(data, colWidths=[2.2 * inch, 2.4 * inch, 1.3 * inch, 1.7 * inch, 2.4 * inch],
                  rowHeights=[44] * len(data))
    table.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LINEABOVE', (0, 1), (-1, -1), 0.75, colors.grey),
        ('BACKGROUND', (0, 0), (-1, 0), colors.whitesmoke),
    ]))
    now = datetime.now()
    story = [
        Paragraph('Safe working tensions', ParagraphStyle('PostingTitle', parent=TITLE, fontSize=32, leading=38)),
        Spacer(1, 18), table, Spacer(1, 24),
        Paragraph(f'Date posted: {now:%m/%d/%Y}', STYLES['Normal']),
    ]
    return attachment(pdf_bytes('Safe working tensions', story),
                      f'safe_working_tensions_{now:%Y%m%d}.pdf', 'application/pdf')
