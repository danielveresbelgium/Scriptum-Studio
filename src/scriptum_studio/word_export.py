"""Small OPC package with native Word paragraphs, tables and inline PNGs."""

from io import BytesIO
from html import escape
from zipfile import ZipFile, ZIP_DEFLATED
from .publication import split, png


def word(items, o):
    root = "http://schemas.openxmlformats.org"
    rel = root + "/officeDocument/2006/relationships"
    package = root + "/package/2006/relationships"
    draw = root + "/drawingml/2006/"

    def tw(mm):
        return round(mm * 1440 / 25.4)

    def para(text="", bold=False, meta=False):
        color = "275B55" if meta else "172F33"
        run = (
            f'<w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/>'
            + ("<w:b/>" if bold else "")
            + f'<w:color w:val="{color}"/><w:sz w:val="{18 if meta else 2 * o.font}"/></w:rPr>'
        )
        text = escape(text).replace("\n", '</w:t><w:br/><w:t xml:space="preserve">').replace("\t", '</w:t><w:tab/><w:t xml:space="preserve">')
        return (
            '<w:p><w:pPr><w:widowControl w:val="0"/><w:spacing w:after="'
            + ("120" if meta else "0")
            + '"/></w:pPr><w:r>'
            + run
            + '<w:t xml:space="preserve">'
            + text
            + "</w:t></w:r></w:p>"
        )

    def table(rows, widths, framed, header=True):
        border = "".join(
            f'<w:{e} w:val="single" w:sz="5" w:color="9AB6AF"/>'
            for e in ("top", "bottom", "left", "right", "insideH", "insideV")
        )
        s = f'<w:tbl><w:tblPr><w:tblW w:w="{sum(widths)}" w:type="dxa"/>'
        if framed:
            s += "<w:tblBorders>" + border + "</w:tblBorders>"
        s += (
            '<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
            + "".join(f'<w:gridCol w:w="{v}"/>' for v in widths)
            + "</w:tblGrid>"
        )
        for i, row in enumerate(rows):
            s += "<w:tr>"
            if framed and header and not i:
                s += "<w:trPr><w:tblHeader/></w:trPr>"
            for v, cell in zip(widths, row):
                s += f'<w:tc><w:tcPr><w:tcW w:w="{v}" w:type="dxa"/>'
                if framed and header and not i:
                    s += '<w:shd w:fill="DCECE8"/>'
                s += (
                    "</w:tcPr>"
                    + cell
                    + ("<w:p/>" if cell.endswith("</w:tbl>") else "")
                    + "</w:tc>"
                )
            s += "</w:tr>"
        return s + "</w:tbl>"

    def body(a, width):
        bits = []
        for b in a.parts(o.breaks):
            if isinstance(b, str):
                bits.append(para(b))
            else:
                header = getattr(b, 'header', True)
                rows = [[para(c, header and i == 0) for c in r] for i, r in enumerate(b)]
                bits.append(table(rows, [int(width / len(b[0]))] * len(b[0]), True, header))
        return "".join(bits)

    buf = BytesIO()
    w, h = map(tw, o.area)
    m = tw(o.margin)
    page = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            f'<Types xmlns="{root}/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            f'<Relationships xmlns="{package}"><Relationship Id="doc" Type="{rel}/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        refs = f'<Relationships xmlns="{package}">'
        s = f'<w:document xmlns:w="{root}/wordprocessingml/2006/main" xmlns:r="{rel}" xmlns:a="{draw}main" xmlns:wp="{draw}wordprocessingDrawing" xmlns:pic="{draw}picture"><w:body>'
        for i, a in enumerate(items, 1):
            if i > 1:
                s += page
            if a.meta:
                s += para(a.meta, True, True)
            if not a.image:
                s += body(a, w)
                continue
            side = a.text is not None and o.layout == "side"
            left = int(w * split(a, o)) if side else w
            maxh = h * (0.41 if a.text is not None and o.layout == "above" else 0.80)
            factor = min((left - 260) / a.image.width, maxh / a.image.height) * 635
            x, y = int(a.image.width * factor), int(a.image.height * factor)
            z.writestr(f"word/media/image{i}.png", png(a.image))
            refs += f'<Relationship Id="i{i}" Type="{rel}/image" Target="media/image{i}.png"/>'
            image = f"""<w:p><w:pPr><w:spacing w:after="80"/><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline><wp:extent cx="{x}" cy="{y}"/><wp:docPr id="{i}" name="Image {i}"/><a:graphic><a:graphicData uri="{draw}picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="{i}" name="Image {i}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="i{i}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{x}" cy="{y}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>"""
            if side:
                s += table([[image, body(a, w - left - 240)]], [left, w - left], False)
            else:
                s += image
                if a.text is not None:
                    if o.layout == "separate":
                        s += page
                    s += body(a, w)
        pw, ph = map(tw, o.size)
        orientation = "landscape" if o.landscape else "portrait"
        s += f'<w:sectPr><w:pgSz w:w="{pw}" w:h="{ph}" w:orient="{orientation}"/><w:pgMar w:top="{m}" w:right="{m}" w:bottom="{m}" w:left="{m}" w:header="0" w:footer="0" w:gutter="0"/></w:sectPr></w:body></w:document>'
        z.writestr("word/document.xml", s)
        z.writestr("word/_rels/document.xml.rels", refs + "</Relationships>")
    return buf.getvalue()
