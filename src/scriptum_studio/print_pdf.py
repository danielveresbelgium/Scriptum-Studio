"""Selectable text runs with embedded font subsets. Dimensions are points."""

from functools import lru_cache
import os, io, unicodedata
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from .publication import split
from .translations import tr2 as t


@lru_cache(None)
def face(name):
    file = Path(os.environ["SystemRoot"]) / "Fonts" / name
    if not file.is_file():
        return None
    try:
        f = TTFont(name, str(file))
        pdfmetrics.registerFont(f)
        return f
    except Exception:
        return None


@lru_cache(12000)
def glyph(ch, bold):
    for n in (("segoeuib.ttf",) if bold else ()) + (
        "segoeui.ttf",
        "arial.ttf",
        "times.ttf",
        "seguisym.ttf",
        "cambria.ttc",
        "msgothic.ttc",
        "malgun.ttf",
        "simsun.ttc",
        "mingliu.ttc",
    ):
        f = face(n)
        if f and ord(ch) in f.face.charToGlyph:
            return n
    raise ValueError(t("Geen lettertype voor|Missing font for") + " U+%04X" % ord(ch))


def wrap(text, width, size, bold=False):
    row = []
    length = 0
    cut = 0
    for ch in text.expandtabs(4):
        name = glyph(ch, bold)
        advance = pdfmetrics.stringWidth(ch, name, size)
        if row and length + advance > width and not unicodedata.combining(ch):
            yield row[: cut or len(row)]
            row = row[cut:] if cut else []
            cut = 0
            length = sum(v[2] for v in row)
        row.append((ch, name, advance))
        length += advance
        if ch.isspace():
            cut = len(row)
    yield row


def pdf(items, o):
    buf = io.BytesIO()
    scale = 72 / 25.4
    pw, ph = (s * scale for s in o.size)
    m = o.margin * scale
    w = pw - 2 * m
    bottom = ph - m
    gap = 6 * scale
    c = Canvas(buf, pagesize=(pw, ph), pageCompression=1)
    c.setAuthor("")
    c.setTitle("")
    from .brand import APP, VERSION
    c.setCreator(f"{APP} {VERSION}")

    def line(chars, x, y, size, color="#192e32"):
        from itertools import groupby

        c.setFillColor(color)
        for font, seq in groupby(chars, key=lambda v: v[1]):
            s = "".join(v[0] for v in seq)
            c.setFont(font, size)
            c.drawString(x, ph - y - size * 1.07, s)
            x += pdfmetrics.stringWidth(s, font, size)

    def new():
        c.showPage()
        return m

    for index, a in enumerate(items):
        y = new() if index else m
        x, width = m, w
        if a.meta:
            for chars in wrap(a.meta, w, 9, True):
                line(chars, m, y, 9, "#a12c22" if a.incomplete else "#265b56")
                y += 13
            y += 4
            c.setStrokeColor("#56857c")
            c.setLineWidth(0.7)
            c.line(m, ph - y, m + w, ph - y)
            y += 9
        if a.image:
            iw, ih = w, bottom - y
            if a.text is not None:
                if o.layout == "side":
                    iw = (w - gap) * split(a, o)
                    x, width = m + iw + gap, w - iw - gap
                if o.layout == "above":
                    ih *= 0.45
            factor = min(iw / a.image.width, ih / a.image.height)
            dw, dh = a.image.width * factor, a.image.height * factor
            c.drawImage(
                ImageReader(a.image.convert("RGB")),
                m + (iw - dw) / 2,
                ph - y - dh,
                dw,
                dh,
            )
            if o.layout == "above":
                y += dh + gap
            if a.text is not None and o.layout == "separate":
                y = new()
        if a.text is None:
            continue
        step = o.font * 1.42
        for b in a.parts(o.breaks):
            if not isinstance(b, str) and width / len(b[0]) < o.font * 2.5:
                y = new()
                width, x = w, m
            if isinstance(b, str):
                for chars in wrap(b, width, o.font):
                    if y + step > bottom:
                        y = new()
                    line(chars, x, y, o.font)
                    y += step
                continue
            cw = width / len(b[0])
            pad = min(3, max(0, (cw - o.font * 1.3) / 2))
            for i, row in enumerate(b):
                heading = i == 0 and getattr(b, 'header', True)
                cols = [list(wrap(v, cw - 2 * pad, o.font, heading)) for v in row]
                count = max(1, max(map(len, cols)))
                if y + step * count + 6 > bottom and step * count + 6 < bottom - m:
                    y = new()
                off = 0
                while off < count:
                    if y + step + 6 > bottom:
                        y = new()
                    n = min(count - off, max(1, int((bottom - y - 6) / step)))
                    height = n * step + 6
                    for j, ls in enumerate(cols):
                        c.setFillColor("#dcece8")
                        c.setStrokeColor("#9ab6af")
                        c.setLineWidth(0.5)
                        c.rect(x + j * cw, ph - y - height, cw, height, fill=int(heading))
                        for k, chars in enumerate(ls[off : off + n]):
                            line(chars, x + j * cw + pad, y + 3 + k * step, o.font)
                    off += n
                    y += height
            y += 5
    c.save()
    return buf.getvalue()
