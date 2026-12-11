"""PDFs generated at test time with reportlab: no binary fixtures."""

from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen import canvas

W, H = A4


def _doc(draw_pages, encrypt=None) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, encrypt=encrypt)
    draw_pages(c)
    c.save()
    return buf.getvalue()


def ruled_table(c, x, y_top, rows, col_w=90, row_h=18):
    """A table drawn with ruling lines, as accounting software does."""
    cols = max(len(r) for r in rows)
    for i in range(len(rows) + 1):
        y = y_top - i * row_h
        c.line(x, y, x + cols * col_w, y)
    for j in range(cols + 1):
        c.line(x + j * col_w, y_top, x + j * col_w, y_top - len(rows) * row_h)
    c.setFont("Helvetica", 9)
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            c.drawString(x + j * col_w + 4, y_top - (i + 1) * row_h + 5, cell)
    return y_top - len(rows) * row_h


def table_pdf(rows) -> bytes:
    def draw(c):
        c.setFont("Helvetica-Bold", 12)
        c.drawString(60, H - 60, "Annual accounts 2025")
        ruled_table(c, 60, H - 100, rows)
        c.setFont("Helvetica", 9)
        c.drawString(60, 80, "Prepared by Example Accountants")
        c.showPage()
    return _doc(draw)


def beside_pdf() -> bytes:
    def draw(c):
        ruled_table(c, 60, H - 100, [["Item", "Amount"], ["Revenue", "100"]], col_w=80)
        c.setFont("Helvetica", 9)
        c.drawString(300, H - 120, "NOTE-BESIDE the table")
        c.showPage()
    return _doc(draw)


def side_by_side_pdf() -> bytes:
    def draw(c):
        ruled_table(c, 40, H - 100, [["A1", "A2"], ["a1", "a2"]], col_w=60)
        ruled_table(c, 300, H - 110, [["B1", "B2"], ["b1", "b2"]], col_w=60)
        c.showPage()
    return _doc(draw)


def table_at_top_pdf() -> bytes:
    """A table whose top rule is flush with the top of the page (a zero-height band above it)."""
    def draw(c):
        ruled_table(c, 60, H, [["Top", "Row"], ["x", "y"]])
        c.showPage()
    return _doc(draw)


def text_pages_pdf(pages) -> bytes:
    def draw(c):
        c.setFont("Helvetica", 10)
        for lines in pages:
            for i, line in enumerate(lines):
                c.drawString(60, H - 60 - i * 14, line)
            c.showPage()
    return _doc(draw)


def blank_page_pdf() -> bytes:
    return _doc(lambda c: c.showPage())


def encrypted_pdf(user_password="secret") -> bytes:
    def draw(c):
        c.drawString(60, H - 60, "hidden")
        c.showPage()
    return _doc(draw, encrypt=StandardEncryption(user_password, ownerPassword="owner"))


def many_rulings_pdf(count) -> bytes:
    def draw(c):
        c.drawString(60, H - 40, "busy page")
        for i in range(count):
            c.line(10, 100 + (i % 600), 500, 100 + (i % 600))
        c.showPage()
    return _doc(draw)


def straddle_pdf() -> bytes:
    """Text beside a table whose lines cross the table's top and bottom edges."""
    def draw(c):
        ruled_table(c, 60, H - 100, [["Item", "Amount"], ["Revenue", "100"]], col_w=80)
        c.setFont("Helvetica", 12)
        c.drawString(300, H - 104, "STRADDLE-TOP note")       # crosses the table's top edge
        c.drawString(300, H - 136, "STRADDLE-BOTTOM note")    # crosses its bottom edge (table ends at H-136)
        c.showPage()
    return _doc(draw)
