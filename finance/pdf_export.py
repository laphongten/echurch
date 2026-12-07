"""Bounded, text-only PDF rendering from an already authorized projection.

No HTML parser, remote resources, user-defined fonts or PDF input. The
Ubuntu development/runtime image must provide the fixed DejaVu Sans font.
"""
from io import BytesIO
from pathlib import Path
from threading import Lock
import unicodedata

from django.core.exceptions import ValidationError
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONT = "EchurchReport"
FONT_PATH = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
MAX_CHARS = 2_000_000
MAX_PAGES = 1500
_FONT_LOCK = Lock()


def _font():
    with _FONT_LOCK:
        if FONT not in pdfmetrics.getRegisteredFontNames():
            try:
                pdfmetrics.registerFont(TTFont(FONT, str(FONT_PATH)))
            except (OSError, ValueError) as exc:
                raise ValidationError("Máy chủ chưa có phông chữ PDF tiếng Việt.") from exc
        return pdfmetrics.getFont(FONT)


def _text(value):
    value = unicodedata.normalize("NFC", str(value))
    # Represent control characters explicitly, rather than deleting data.
    return "".join(c if c in ("\n", "\t") or not unicodedata.category(c).startswith("C")
                   else "\\u"+format(ord(c),"04x") for c in value).replace("\t","    ")


def _lines(text, width, font, size):
    """Wrap at glyph boundaries; even an unbroken long cell is preserved."""
    glyphs = font.face.charToGlyph
    widths = font.face.charWidths
    line, used = [], 0.0
    for char in text:
        if char == "\n":
            yield "".join(line)
            line, used = [], 0.0
            continue
        if ord(char) not in glyphs:
            raise ValidationError("Báo cáo có ký tự không được phông PDF hỗ trợ; dùng Excel hoặc bản in.")
        advance = widths.get(ord(char), font.face.defaultWidth) * size / 1000
        if line and used + advance > width:
            yield "".join(line)
            line, used = [], 0.0
        line.append(char)
        used += advance
    yield "".join(line)


def render_pdf(columns, rows, metadata):
    """Render metadata then numbered records, with page breaks and no truncation."""
    font = _font()
    out = BytesIO()
    doc = canvas.Canvas(out, pagesize=A4, pageCompression=1)
    doc.setTitle("Báo cáo tài chính — eChurch.space")
    doc.setAuthor("eChurch.space")
    width, height = A4
    margin, size, leading = 42, 10, 15
    page = 0
    y = 0
    chars = 0

    def next_page():
        nonlocal page, y
        if page:
            doc.showPage()
        page += 1
        if page > MAX_PAGES:
            raise ValidationError("PDF quá dài; hãy thu hẹp kỳ hoặc dùng Excel.")
        doc.setFillColorRGB(0.008,0.322,0.271)
        doc.setFont(FONT, 15)
        doc.drawString(margin, height-margin, "BÁO CÁO TÀI CHÍNH")
        doc.setFont(FONT, 9)
        doc.drawRightString(width-margin, 24, "Trang "+str(page))
        doc.setFillColorRGB(0.13,0.13,0.13)
        doc.setFont(FONT,size)
        y = height-margin-28

    def write(value):
        nonlocal y, chars
        text = _text(value)
        chars += len(text)
        if chars > MAX_CHARS:
            raise ValidationError("Nội dung PDF quá lớn; hãy thu hẹp kỳ hoặc dùng Excel.")
        for line in _lines(text,width-2*margin,font,size):
            if y < margin:
                next_page()
            doc.drawString(margin,y,line)
            y -= leading

    next_page()
    for key,value in metadata:
        write(str(key)+": "+str(value))
    y -= leading
    write("CHI TIẾT BÁO CÁO")
    if not rows:
        write("Không có dòng dữ liệu.")
    for index,row in enumerate(rows,1):
        if y < margin+leading*2:
            next_page()
        write("Dòng "+str(index))
        write("   |   ".join(str(label)+": "+str(row.get(key,"—")) for key,label in columns))
        y -= 5
    doc.save()
    return out.getvalue()
