from pathlib import Path
import json
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from PIL.ImageQt import ImageQt
import pypdfium2 as pdfium
from .publication import Options, FIELDS, MISSING, linked, recipe_for, prepare, encode
from .translations import tr2 as t, STATES
from .storage import PREF, protected
from .projects import PROJECTS
from .export import export
from .imaging import steps
from .records import parse, tables


def ordered(records):
    groups = {}
    for r in records:
        groups.setdefault(r.get("group"), len(groups))
    return sorted(
        records,
        key=lambda r: (
            r["page"],
            groups[r.get("group")],
            int(r.get("side", r.get("kind")) in ("right", "bottom")),
            r.get("segment", 0),
        ),
    )


def pair(records, active):
    for a, b in zip(records, records[1:]):
        if active is not a and active is not b:
            continue
        if not all(
            isinstance(z.get("box"), (list, tuple)) and len(z["box"]) == 4
            for z in (a, b)
        ):
            continue
        if any(
            a.get(k) != b.get(k)
            for k in (
                "source",
                "page",
                "restoration",
                "image_steps",
                "rotation",
                "contrast",
                "light",
                "pair_id",
            )
        ):
            continue
        x, y, u, v = a["box"]
        j, k, l, m = b["box"]
        if x or y:
            continue
        kinds = (a.get("kind"), b.get("kind"))
        if (kinds == ("left", "right") and j == u and k == 0 and v == m) or (
            kinds == ("top", "bottom") and k == v and j == 0 and u == l
        ):
            return [a, b]
    return []


def available(w, mode, r):
    p = w.project
    valid = [a for a in p["records"] if linked(p, a)]
    segments = [a for a in valid if a.get("segment")]
    choices = {}
    if mode == "segments":
        if segments:
            choices["Individual segments"] = ordered(segments)
        return choices
    if r and (linked(p, r) or mode == "text"):
        scope = (
            "Individual segments"
            if r.get("segment")
            else "Full page"
            if r.get("kind") == "page"
            else "Transcribed selection"
            if linked(p, r)
            else "Transcript"
        )
        choices[scope] = [r]
        both = pair(p["records"], r)
        if both and all(linked(p, a) for a in both):
            choices["Both parts"] = both
    if mode == "image":

        def page(n):
            return dict(
                page=n,
                source=p["source"],
                rotation=w.view.angle if n == w.page.value() else 0,
                image_steps=steps(p, n),
                restoration=w.active_recipe(n),
                box="full",
                _page_only=True,
                light=w.light,
                contrast=w.contrast,
            )

        choices.setdefault("Full page", [page(w.page.value())])
        if w.page.maximum() > 1:
            choices["All available pages"] = [
                page(n) for n in range(1, w.page.maximum() + 1)
            ]
    elif len({a["page"] for a in valid}) > 1:
        choices["All available pages"] = ordered(valid)
    return choices


LABELS = {
    "Transcript": "Transcriptie",
    "Full page": "Volledige pagina",
    "Transcribed selection": "Getranscribeerde selectie",
    "Individual segments": "Afzonderlijke segmenten",
    "Both parts": "Beide delen",
    "All available pages": "Alle beschikbare pagina’s",
}


def fill(c, rows, preferred=None):
    c.blockSignals(True)
    c.clear()
    for key, label in rows:
        c.addItem(t(label), key)
    c.setCurrentIndex(max(0, c.findData(preferred)))
    c.blockSignals(False)


def unique_write(path, data):
    if protected(path.resolve()):
        raise ValueError(t("Beschermde map|Protected folder"))
    for i in range(1, 100000):
        dest = path if i == 1 else path.with_name(path.stem + f"_{i}" + path.suffix)
        try:
            f = dest.open("xb")
        except FileExistsError:
            continue
        try:
            with f:
                f.write(data)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        return dest
    raise FileExistsError


class Preview(QDialog):
    def __init__(self, parent, data):
        super().__init__(parent)
        self.setWindowTitle(t("Afdrukvoorbeeld · PDF-indeling|Preview · PDF layout"))
        self.resize(1060, 760)
        self.doc = pdfium.PdfDocument(data)
        self.data = data
        layout = QVBoxLayout(self)
        self.view = QLabel()
        self.view.setAlignment(Qt.AlignCenter)
        scroll = QScrollArea()
        scroll.setAlignment(Qt.AlignCenter)
        scroll.setWidget(self.view)
        layout.addWidget(scroll)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.page = QSpinBox()
        self.page.setRange(1, len(self.doc))
        self.zoom = QSpinBox()
        self.zoom.setRange(25, 250)
        self.zoom.setValue(110)
        self.zoom.setSuffix(" %")
        for btn in (
            QLabel(t("Pagina|Page")),
            self.page,
            QLabel("/ " + str(len(self.doc))),
            QLabel("Zoom"),
            self.zoom,
        ):
            row.addWidget(btn)
        close = QPushButton(t("Sluiten|Close"))
        row.addStretch()
        row.addWidget(close)
        close.clicked.connect(self.accept)
        self.page.valueChanged.connect(self.draw)
        self.zoom.valueChanged.connect(self.draw)
        self.draw()

    def draw(self):
        page = self.doc[self.page.value() - 1]
        bitmap = page.render(scale=self.zoom.value() / 100)
        self.view.setPixmap(QPixmap.fromImage(ImageQt(bitmap.to_pil().convert("RGB"))))
        self.view.adjustSize()
        bitmap.close()
        page.close()


class Publish(QDialog):
    def __init__(self, w):
        super().__init__(w)
        self.w = w
        self.setWindowTitle(t("Exporteren|Export"))
        self.resize(640, 570)
        try:
            self.pref = json.loads(PREF.value("publish/options", "{}"))
        except ValueError:
            self.pref = {}
        p = w.project
        self.records = p["records"] + p.get("ocr_drafts", [])
        outer = QVBoxLayout(self)
        form = QFormLayout()
        outer.addLayout(form)
        self.record = QComboBox()
        self.record.setMinimumContentsLength(18)
        self.record.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for i, r in enumerate(self.records):
            label = (
                w.record_label(i, r)
                if i < len(p["records"])
                else f"{i + 1} · p.{r['page']} · " + t("Onvolledig|Incomplete")
            )
            self.record.addItem(label)
        if w.pick.currentIndex() < 0 and self.records and p["source"]:
            self.record.addItem(
                t("Huidige pagina zonder transcriptie|Current page without transcript")
            )
            self.records.append(None)
            self.record.setCurrentIndex(len(self.records) - 1)
        else:
            self.record.setCurrentIndex(max(w.pick.currentIndex(), 0))
        self.mode, self.scope, self.fmt = QComboBox(), QComboBox(), QComboBox()
        for label, c in [
            ("Transcriptie|Transcript", self.record),
            ("Inhoud|Content", self.mode),
            ("Bereik|Scope", self.scope),
            ("Formaat|Format", self.fmt),
        ]:
            form.addRow(t(label), c)
        form.setRowVisible(self.record, bool(self.records))
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        outer.addWidget(self.notice)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs)
        self.options = QFormLayout()
        tab = QWidget()
        tab.setLayout(self.options)
        self.tabs.addTab(tab, t("Uitvoer|Output"))
        self.image = QComboBox()
        self.text = QComboBox()
        self.multiple = QComboBox()
        self.keep = QCheckBox(
            t("Oorspronkelijke regeleinden behouden|Preserve original line breaks")
        )
        self.keep.setChecked(self.pref.get("breaks", True))
        fill(
            self.text,
            [
                ("corrected", "Gecorrigeerd|Corrected"),
                ("original", "Origineel|Original"),
            ],
        )
        fill(
            self.multiple,
            [
                ("one", "Eén document|One document"),
                ("each", "Apart bestand per onderdeel|One file per item"),
            ],
            self.pref.get("multiple"),
        )
        for label, c in [
            ("Afbeelding|Image", self.image),
            ("Transcriptie|Transcript", self.text),
            ("Bestanden|Files", self.multiple),
            ("", self.keep),
        ]:
            self.options.addRow(t(label), c)
        tab = QWidget()
        f = QFormLayout(tab)
        self.tabs.addTab(tab, t("Indeling|Layout"))
        self.layout_mode, self.paper, self.orientation = (
            QComboBox(),
            QComboBox(),
            QComboBox(),
        )
        fill(
            self.layout_mode,
            [
                ("side", "Naast elkaar|Side by side"),
                ("above", "Beeld boven tekst|Image above transcript"),
                ("separate", "Afzonderlijke pagina’s|Separate pages"),
            ],
            self.pref.get("layout"),
        )
        fill(
            self.paper, [("A4", "A4"), ("Letter", "US Letter")], self.pref.get("paper")
        )
        fill(
            self.orientation,
            [(1, "Liggend|Landscape"), (0, "Staand|Portrait")],
            self.pref.get("landscape", 1),
        )
        self.margin, self.fontsize, self.ratio = QSpinBox(), QSpinBox(), QSpinBox()
        for c, key, lo, hi, val, suffix in [
            (self.margin, "margin", 5, 35, 14, " mm"),
            (self.fontsize, "font", 9, 20, 11, " pt"),
            (self.ratio, "ratio", 19, 75, 19, " %"),
        ]:
            c.setRange(lo, hi)
            c.setSuffix(suffix)
            c.setValue(self.pref.get(key, val))
        self.ratio.setSpecialValueText(t("Automatisch|Automatic"))
        for label, c in [
            ("Indeling|Layout", self.layout_mode),
            ("Papier|Paper", self.paper),
            ("Afdrukstand|Orientation", self.orientation),
            ("Marges|Margins", self.margin),
            ("Lettergrootte|Font size", self.fontsize),
            ("Beeldkolom|Image column", self.ratio),
        ]:
            f.addRow(t(label), c)
        self.layout_form = f
        tab = QWidget()
        grid = QGridLayout(tab)
        self.tabs.addTab(tab, t("Gegevens|Metadata"))
        self.fields = {}
        for i, (k, label) in enumerate(FIELDS.items()):
            c = self.fields[k] = QCheckBox(t(label))
            c.setChecked(k in self.pref.get("fields", ["page", "segment"]))
            grid.addWidget(c, i // 2, i % 2)
        self.title = QLineEdit(Path(p["source"]).stem)
        grid.addWidget(self.title, 6, 0, 1, 2)
        self.fields["title"].toggled.connect(self.title.setEnabled)
        self.title.setEnabled(self.fields["title"].isChecked())
        row = QHBoxLayout()
        outer.addLayout(row)
        self.preview = QPushButton(t("Voorbeeld|Preview"))
        self.save = QPushButton(t("Exporteren|Export"))
        back = QPushButton(t("Annuleren|Cancel"))
        row.addWidget(self.preview)
        row.addStretch()
        row.addWidget(back)
        row.addWidget(self.save)
        back.clicked.connect(self.reject)
        self.preview.clicked.connect(lambda: self.run(True))
        self.save.clicked.connect(lambda: self.run(False))
        self.record.currentIndexChanged.connect(self.refresh)
        self.mode.currentIndexChanged.connect(self.ranges)
        self.scope.currentIndexChanged.connect(self.formats)
        self.fmt.currentIndexChanged.connect(self.update_controls)
        self.layout_mode.currentIndexChanged.connect(self.update_controls)
        self.refresh()

    def refresh(self):
        p = self.w.project
        self.r = self.records[self.record.currentIndex()] if self.records else None
        rows = []
        ok = self.r and linked(p, self.r)
        if ok:
            rows.append(("both", "Afbeelding en transcriptie|Image and transcript"))
        if self.r:
            rows.append(("text", "Alleen transcriptie|Transcript only"))
        if p["source"]:
            rows.append(("image", "Alleen afbeelding|Image only"))
        if any(a.get("segment") and linked(p, a) for a in p["records"]):
            rows.append(
                (
                    "segments",
                    "Alle gekoppelde segmenten en transcripties|All linked segments and transcripts",
                )
            )
        fill(self.mode, rows, self.mode.currentData() or self.pref.get("mode"))
        self.ranges()

    def ranges(self):
        self.choices = available(self.w, self.mode.currentData(), self.r)
        fill(self.scope, [(k, LABELS[k] + "|" + k) for k in self.choices])
        self.formats()

    def formats(self):
        self.items = self.choices.get(self.scope.currentData(), [])
        self.text.setCurrentIndex(0)
        mode = self.mode.currentData()
        many = len(self.items) > 1
        self.notice.setText(
            t(MISSING)
            if self.r and not linked(self.w.project, self.r) and mode != "segments"
            else (
                str(len(self.items))
                + t(" onderdelen · opgeslagen koppelingen| items · saved links")
                if many
                else ""
            )
        )
        names = ["PDF", "DOCX", "HTML", "ZIP"]
        if mode == "image" and not many:
            names.insert(0, "PNG")
        if mode == "text" and not many:
            names += ["TXT"]
            if self.r is self.w.rec and "raw" in self.r:
                names += ["XML", "JSON"]
                if getattr(self.w, "t", -1) >= 0 and tables(parse(self.r["xml"])):
                    names += ["CSV", "Excel"]
        fill(
            self.fmt,
            [(n, n) for n in names],
            self.fmt.currentData() or self.pref.get("fmt"),
        )
        versions = [("linked", "Gekoppelde versie|Linked version")]
        if all(recipe_for(self.w.project, r) for r in self.items):
            versions.extend(
                [
                    ("original", "Origineel|Original"),
                    ("restored", "Gerestaureerd|Restored"),
                ]
            )
        elif any(r.get("restoration") for r in self.items):
            versions.append(("original", "Origineel|Original"))
        fill(self.image, versions)
        self.options.setRowVisible(self.image, mode != "text" and len(versions) > 1)
        self.options.setRowVisible(
            self.text, mode != "image" and all("raw" in a for a in self.items)
        )
        self.options.setRowVisible(self.multiple, many)
        self.update_controls()

    def update_controls(self):
        fmt = self.fmt.currentData()
        doc = fmt in ("PDF", "DOCX", "HTML")
        combo = self.mode.currentData() in ("both", "segments")
        self.tabs.setTabEnabled(1, doc)
        self.tabs.setTabEnabled(2, doc or fmt == "ZIP")
        self.layout_form.setRowVisible(self.layout_mode, combo)
        self.layout_form.setRowVisible(
            self.ratio, combo and self.layout_mode.currentData() == "side"
        )
        self.options.setRowVisible(
            self.keep, doc and self.mode.currentData() != "image"
        )
        self.preview.setVisible(doc or fmt in ("PNG", "ZIP"))
        self.tabs.setTabVisible(1, doc)
        self.tabs.setTabVisible(2, doc or fmt == "ZIP")
        self.save.setDefault(True)
        self.preview.setToolTip(
            t(
                "PDF-indeling. Andere programma’s kunnen tekst anders verdelen.|PDF layout. Other viewers may paginate differently."
            )
        )
        self.save.setEnabled(bool(self.items))
        self.preview.setEnabled(bool(self.items))
        self.fields["file"].setVisible(any(r.get("source") for r in self.items))
        self.fields["segment"].setVisible(any(r.get("segment") for r in self.items))
        self.fields["image"].setVisible(self.mode.currentData() != "text")
        self.fields["text"].setVisible(self.mode.currentData() != "image")
        for k, keys in dict(
            provider=("ocr_provider", "model"),
            model=("ocr_model", "model"),
            date=("date", "imported"),
            seconds=("seconds",),
        ).items():
            self.fields[k].setVisible(
                any(
                    any(r.get(n) not in (None, "import") for n in keys)
                    for r in self.items
                )
            )

    def config(self):
        return Options(
            self.layout_mode.currentData(),
            self.paper.currentData(),
            bool(self.orientation.currentData()),
            self.margin.value(),
            self.fontsize.value(),
            self.ratio.value() if self.ratio.value() > 19 else 0,
            self.keep.isChecked(),
            self.image.currentData(),
            self.text.currentIndex() == 1,
            tuple(k for k, c in self.fields.items() if c.isChecked()),
            self.title.text(),
        )

    def run(self, preview):
        try:
            w = self.w
            o = self.config()
            fmt = self.fmt.currentData()
            mode = self.mode.currentData()
            if fmt in ("PNG", "ZIP") and preview:
                o.layout = "side"
                o.breaks = True
                if fmt == "PNG":
                    o.fields = ()
            if preview:
                items = prepare(w.project, self.items, mode, o)
                dlg = Preview(self, encode(items, o, "PDF"))
                dlg.exec()
                dlg.doc.close()
                dlg.deleteLater()
                return
            ext = "csv" if fmt == "Excel" else fmt.lower()
            each = len(self.items) > 1 and self.multiple.currentData() == "each"
            stem = Path(w.project["source"]).stem or "Studio"
            if each:
                path = QFileDialog.getExistingDirectory(
                    self, t("Doelmap|Output folder"), str(PROJECTS)
                )
            else:
                path = QFileDialog.getSaveFileName(
                    self,
                    t("Exporteren|Export"),
                    str(PROJECTS / (stem + "_export." + ext)),
                    f"{fmt} (*.{ext})",
                )[0]
            if not path:
                return
            if each:
                for a in prepare(w.project, self.items, mode, o):
                    unique_write(
                        Path(path) / (stem + "_" + a.name + "." + ext),
                        encode([a], o, fmt),
                    )
                dest = Path(path)
            else:
                if not path.lower().endswith("." + ext):
                    path += "." + ext
                if (
                    fmt in ("TXT", "XML", "JSON", "CSV", "Excel")
                    and "raw" in self.r
                    and not (fmt == "TXT" and self.r.get("verification") == 1)
                ):
                    if not o.original and self.r.get("pending") and fmt != "XML":
                        raise ValueError(t("Pas eerst de XML toe.|Apply XML first."))
                    data = export(
                        self.r,
                        fmt,
                        o.original,
                        getattr(w, "t", -1),
                        STATES[w.project["status"]],
                    ).encode()
                else:
                    items = prepare(w.project, self.items, mode, o)
                    data = (
                        items[0].text.encode()
                        if fmt == "TXT"
                        else encode(items, o, fmt)
                    )
                dest = unique_write(Path(path), data)
            saved = vars(o).copy()
            for k in ("title", "original", "variant"):
                saved.pop(k, None)
            PREF.setValue(
                "publish/options",
                json.dumps(
                    dict(
                        saved, mode=mode, fmt=fmt, multiple=self.multiple.currentData()
                    )
                ),
            )
            PREF.sync()
            w.progress.setText(str(dest))
            self.accept()
        except Exception as exc:
            QMessageBox.warning(self, t("Export mislukt|Export failed"), str(exc))
