"""Reconstruct document pixels from the frozen OCR job, never the viewer."""

import io, re, hashlib, zipfile, base64, html
from pathlib import Path
from dataclasses import dataclass
from PIL import Image
from .brand import APP, VERSION
from .translations import tr2 as t
from .projects import digest, load_image, enhance
from .imaging import render
from .records import readable, parse, tag, grid, tables, children, content
from .restore_tools import inputs, settings, engine

FIELDS = dict(
    title="Documenttitel|Document title",
    file="Bestandsnaam|Original filename",
    page="Pagina|Page number",
    segment="Segment|Segment number",
    model="OCR-model|OCR model",
    provider="OCR-provider|OCR provider",
    date="Transcriptiedatum|Transcription date",
    seconds="Verwerkingstijd|Processing time",
    image="Beeldversie|Image version",
    text="Tekstversie|Transcript version",
    app="Toepassing|Application",
)
MISSING = "Geen verifieerbare beeldkoppeling. Exporteer alleen de tekst.|No verifiable image link. Export the transcript only."


@dataclass
class Options:
    layout: str = "side"
    paper: str = "A4"
    landscape: bool = True
    margin: int = 14
    font: int = 11
    ratio: int = 0
    breaks: bool = True
    variant: str = "linked"
    original: bool = False
    fields: tuple = ("page", "segment")
    title: str = ""

    @property
    def size(self):
        w, h = (210, 297) if self.paper == "A4" else (215.9, 279.4)
        return (h, w) if self.landscape else (w, h)

    @property
    def area(self):
        return tuple(x - 2 * self.margin for x in self.size)


@dataclass
class Item:
    image: object
    text: object
    meta: str
    name: str
    incomplete: bool = False
    structure: object = None

    def parts(self, keep):
        if self.structure is not None:
            return self.structure
        return blocks(self.text, keep)


class Rows(list):
    header = False


def structured(xml):
    # Keep real cell boundaries, including embedded newlines, tabs and pipes.
    root = parse(xml)
    if not tables(root):
        return None

    def visit(e):
        if tag(e) == "Metadata":
            return
        if tag(e) == "Table":
            rows = Rows(grid(e))
            if rows and any(rows):
                rows.header = any(c.get("role") == "header" for c in
                                  children(children(e, "TableRow")[0], "TableCell"))
                width = max(map(len, rows))
                for row in rows:
                    row.extend([""] * (width - len(row)))
                yield rows
            return
        if tag(e) == "Line" or not len(e):
            yield content(e)
        else:
            for child in e:
                yield from visit(child)
    return list(visit(root))


def linked(project, r):
    return bool(
        project.get("source")
        and project.get("hash")
        and r.get("source") == project["source"]
        and r.get("model") != "import"
        and (
            r.get("box") == "full"
            and r.get("_page_only")
            or isinstance(r.get("box"), (list, tuple))
            and len(r["box"]) == 4
        )
        and all(
            k in r
            for k in (
                "rotation",
                "light",
                "contrast",
                "image_steps",
                "restoration",
                "page",
            )
        )
        and r.get("source_hash", project["hash"]) == project["hash"]
    )


def snapshot(im, job):
    box = job["box"]
    x, y, a, b = box
    if not (
        0 <= x < a <= im.width
        and 0 <= y < b <= im.height
        and job["rotation"] in (0, 90, 180, 270)
    ):
        raise ValueError(t(MISSING))
    return enhance(im.crop(box), job["light"], job["contrast"]).rotate(
        -job["rotation"], expand=True
    )


def fingerprint(im):
    return hashlib.sha256(
        str(im.size).encode() + im.convert("RGB").tobytes()
    ).hexdigest()


def recipe_for(project, r):
    return r.get("restoration") or project.get("restorations", {}).get(
        str(r["page"]), {}
    ).get("recipe")


def raster(project, r, variant="linked", cache=None):
    if not linked(project, r):
        raise ValueError(t(MISSING))
    page = r["page"]
    recipe = (
        r["restoration"]
        if variant == "linked"
        else recipe_for(project, r)
        if variant == "restored"
        else None
    )
    if variant == "restored" and not recipe:
        raise ValueError(t(MISSING))
    source = project["source"]
    key = (source, project["hash"], page, recipe, r["image_steps"])
    if cache is None:
        cache = {}
    if cache.get("key") != key:
        if page < 1 or digest(source) != project["hash"]:
            raise ValueError(t(MISSING))
        frame, count = load_image(source, page - 1)
        if page > count:
            raise ValueError(t(MISSING))
        if recipe:
            pixels, _, _ = inputs(Path(source), page, frame, project["hash"])
            data, _ = engine.restore(pixels, settings(recipe)[0])
            if hashlib.sha256(data).hexdigest() != recipe["pixels"]:
                raise ValueError(t(MISSING))
            frame = Image.fromarray(data)
        cache.update(key=key, im=render(frame, r["image_steps"]))
    im = cache["im"]
    im = snapshot(im, dict(r, box=[0, 0, *im.size]) if r["box"] == "full" else r)
    if (
        (variant == "linked" or recipe == r["restoration"])
        and r.get("input_hash")
        and fingerprint(im) != r["input_hash"]
    ):
        raise ValueError(t(MISSING))
    im.info.clear()
    return im


def safe(value):
    s = str(value or "").strip()
    if re.search(
        r"(?i)(?:[a-z]:[\\/]|^[/\\]|\\|://|bearer\s|sk-|hf_|api[_ -]?key|token=|[\r\n])",
        s,
    ):
        return ""
    return s[:120]


def prepare(project, records, content, opt):
    out = []
    cache = {}
    for i, r in enumerate(records, 1):
        draft = (
            r.get("status") == "incomplete"
            or r.get("verification") == 1
            or r.get("incomplete")
            or r.get("finish_reason") in ("length", "max_tokens")
        )
        page = r["page"]
        im = None if content == "text" else raster(project, r, opt.variant, cache)
        txt = None
        if content != "image":
            if r.get("pending") and not opt.original:
                raise ValueError(t("Pas eerst de XML toe.|Apply XML first."))
            txt = readable(r["raw"]) if opt.original and "raw" in r else r["text"]
        name = Path(r.get("source", "")).name
        restored = (
            r.get("restoration")
            if opt.variant == "linked"
            else opt.variant == "restored"
        )
        values = dict(
            title=opt.title or Path(name).stem,
            file=name,
            page=page,
            segment=r.get("segment"),
            model=r.get("ocr_model") or r.get("model"),
            provider=r.get("ocr_provider")
            or ("Churro" if r.get("model") not in (None, "import") else ""),
            date=r.get("date") or r.get("imported"),
            seconds=str(r["seconds"]) + " s" if r.get("seconds") is not None else "",
            image=(t("Gerestaureerd|Restored") if restored else t("Origineel|Original"))
            if im
            else "",
            text=(
                t("Origineel|Original")
                if opt.original or draft
                else t("Gecorrigeerd|Corrected")
            )
            if txt is not None
            else "",
        )
        meta = "   ·   ".join(
            t(label) + " " + safe(values[k])
            for k, label in FIELDS.items()
            if k in opt.fields and safe(values[k])
        )
        if draft:
            meta = t("ONVOLLEDIG|INCOMPLETE") + "   " + meta
            if txt is not None:
                txt = t("[ONVOLLEDIG]|[INCOMPLETE]") + "\n" + txt
        out.append(
            Item(
                im,
                txt,
                meta,
                f"{i:04d}_p{page:04d}_s{r.get('segment') or 0:03d}",
                bool(draft),
                structured(r.get("raw" if opt.original else "xml", ""))
                if txt is not None and not draft and (opt.original or not r.get("independent"))
                else None,
            )
        )
    return out


def cells(line):
    if "|" not in line or "\\|" in line or chr(96) in line:
        return []
    return [
        v.strip() for v in line.strip().removeprefix("|").removesuffix("|").split("|")
    ]


def blocks(text, keep=True):
    """Parse only rectangular pipe tables with a complete delimiter row."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    i = 0
    while i < len(lines):
        a = cells(lines[i])
        b = cells(lines[i + 1]) if i + 1 < len(lines) else []
        if 2 <= len(a) == len(b) <= 12 and all(re.fullmatch(":?-{3,}:?", v) for v in b):
            j = i + 2
            while j < len(lines) and "|" in lines[j]:
                j += 1
            rows = [cells(s) for s in lines[i + 2 : j]]
            if rows and all(len(row) == len(a) for row in rows):
                yield [a] + rows
            else:
                yield from lines[i:j]
            i = j
        else:
            s = lines[i]
            i += 1
            if not keep and s and "|" not in s:
                while i < len(lines) and lines[i].strip() and "|" not in lines[i]:
                    s += " " + lines[i]
                    i += 1
            yield s


def split(item, o):
    if o.ratio:
        return o.ratio / 100
    w, h = o.area
    return (
        max(0.34, min(0.6, item.image.width / item.image.height * h / w))
        if item.image
        else 0.5
    )


def png(im):
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def zipped(items):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for a in items:
            if a.image:
                z.writestr(a.name + ".png", png(a.image))
            if a.text is not None:
                z.writestr(
                    a.name + ".txt", ((a.meta + "\n\n") if a.meta else "") + a.text
                )
            elif a.meta:
                z.writestr(a.name + ".txt", a.meta)
    return buf.getvalue()


def webpage(items, o):
    w, h = o.size
    esc = html.escape
    s = f"""<!doctype html><html><head><meta charset="utf-8"><title>{t("Documentexport|Document export")}</title>
    <style>@page{{size:{w}mm {h}mm;margin:{o.margin}mm}}*{{box-sizing:border-box}}
    body{{background:white;color:#192d30;margin:auto;font:{o.font}pt/1.35 'Segoe UI',sans-serif;overflow-wrap:anywhere}}
    section{{break-before:page;display:flow-root}}section:first-child{{break-before:auto}}
    header{{font-size:10pt;color:#285d57;padding-bottom:3mm;border-bottom:1px solid #679087;margin-bottom:4mm}}
    img{{object-fit:contain;display:block;max-width:100%;margin:auto}}
    article{{white-space:pre-wrap}}table{{width:100%;border-collapse:collapse;table-layout:fixed}}th,td{{border:1px solid #93ada9;padding:1mm;text-align:left}}th{{background:#e2eeeb}}tr{{break-inside:avoid}}
    @media screen{{body{{max-width:{w}mm;padding:{o.margin}mm}}section{{margin-bottom:10mm}}}}
    @media screen and (max-width:700px){{figure{{float:none!important;width:100%!important}}article{{margin:0!important}}}}
    </style></head><body>"""
    for a in items:
        s += "<section>"
        if a.meta:
            s += "<header>" + esc(a.meta) + "</header>"
        side = a.image and a.text is not None and o.layout == "side"
        ratio = split(a, o) * 100
        if a.image:
            height = o.area[1] * (
                0.45 if o.layout == "above" and a.text is not None else 0.84
            )
            style = f"float:left;width:{ratio - 1.5}%" if side else "width:100%"
            s += f'<figure style="margin:0 0 4mm;{style}"><img alt="" style="max-height:{height}mm" src="data:image/png;base64,{base64.b64encode(png(a.image)).decode()}"></figure>'
        if a.text is not None:
            style = (
                f"margin-left:{ratio + 1.5}%"
                if side
                else "break-before:page;clear:both"
                if a.image and o.layout == "separate"
                else ""
            )
            s += f'<article style="{style}">'
            for block in a.parts(o.breaks):
                if isinstance(block, str):
                    s += esc(block) + "\n"
                else:
                    s += "<table>"
                    for idx, row in enumerate(block):
                        tag = "th" if not idx and getattr(block, "header", True) else "td"
                        s += (
                            "<tr>"
                            + "".join(f"<{tag}>{esc(v)}</{tag}>" for v in row)
                            + "</tr>"
                        )
                    s += "</table>"
            s += "</article>"
        s += "</section>"
    return (s + "</body></html>").encode()


def encode(items, o, fmt):
    if fmt == "ZIP":
        return zipped(items)
    if fmt == "PNG":
        return png(items[0].image)
    if fmt == "HTML":
        return webpage(items, o)
    if fmt == "PDF":
        from .print_pdf import pdf

        return pdf(items, o)
    if fmt == "DOCX":
        from .word_export import word

        return word(items, o)
    raise ValueError(fmt)
