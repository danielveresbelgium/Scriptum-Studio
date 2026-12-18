import io, os, zipfile, tempfile, json, unittest, hashlib
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pypdfium2 as pdfium
from PySide6.QtWidgets import QApplication, QFileDialog
from scriptum_studio.publication import (
    Options,
    Item,
    prepare,
    encode,
    raster,
    blocks,
    engine,
    fingerprint,
)
from scriptum_studio.publish_dialog import (
    Publish,
    Preview,
    ordered,
    pair,
    unique_write,
)
from scriptum_studio.projects import digest, enhance
from scriptum_studio.imaging import render
from scriptum_studio.studio import Studio
from scriptum_studio.storage import PREF

APP = QApplication.instance() or QApplication(["test", "-platform", "offscreen"])
SAMPLE = Path(__file__).resolve().parents[1] / "examples/inventory.png"
TEXT = "Den 17en Maert 1684\nOntfangen van Joſeph de Wit te Luyck,\nvoor rekeninghe van Marië & Zoon.\n\n| Waere | Aental | Stuivers |\n| --- | --- | --- |\n| Lijnwaet | 4 | 36 |\n| Inckt | 2 | 12 |\n| Papier | 8 | 24 |\n\nSomma 72 stuivers.\nGeteyckent, André van der Meer"


def record(path, **values):
    r = dict(
        page=1,
        kind="page",
        source=str(path),
        image_steps=[],
        restoration=None,
        box=[0, 0, 900, 1080],
        rotation=0,
        light=100,
        contrast=100,
        text=TEXT,
        raw="Origineel",
        xml="<r/>",
        rows={},
        links=[],
        independent=True,
    )
    r.update(values)
    return r


def project(path, *records):
    return dict(source=str(path), hash=digest(path), records=list(records))


def extract(data):
    doc = pdfium.PdfDocument(data)
    texts = []
    for i in range(len(doc)):
        page = doc[i]
        tp = page.get_textpage()
        texts.append(tp.get_text_bounded())
        tp.close()
        page.close()
    doc.close()
    return texts


class Publication(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.root = Path(self.home.name)
        self.file = self.root / "historisch.png"
        self.im = Image.new("RGB", (900, 1080), "#f3ead4")
        d = ImageDraw.Draw(self.im)
        for i, s in enumerate(
            [
                "Den 17en Maert 1684",
                "Ontfangen van Joſeph de Wit te Luyck,",
                "voor rekeninghe van Marië & Zoon.",
                "",
                "Waere                 Aental       Stuivers",
                "Lijnwaet                   4               36",
                "Inckt                         2               12",
                "Papier                      8               24",
                "",
                "Somma 72 stuivers.",
                "Geteyckent, André van der Meer",
            ]
        ):
            d.text(
                (70, 74 + i * 82),
                s,
                font=ImageFont.truetype("timesi.ttf", 42),
                fill="#423524",
            )
        self.im.save(self.file)
        self.r = record(self.file)
        self.p = project(self.file, self.r)

    def verify(self, items, o, needle, save=None):
        for fmt in ("PDF", "DOCX", "HTML", "ZIP"):
            with self.subTest(format=fmt):
                data = encode(items, o, fmt)
                self.assertNotIn(str(self.root).encode(), data)
                if save:
                    (save / (save.stem + "." + fmt.lower())).write_bytes(data)
                if fmt == "PDF":
                    text = "\n".join(extract(data))
                    self.assertIn(needle, text)
                if fmt == "HTML":
                    self.assertIn(needle, data.decode())
                    self.assertEqual(data.count(b"data:image/png;base64,"), len(items))
                if fmt in ("DOCX", "ZIP"):
                    with zipfile.ZipFile(io.BytesIO(data)) as z:
                        self.assertIsNone(z.testzip())
                        images = [x for x in z.namelist() if x.endswith(".png")]
                        self.assertEqual(len(images), len(items))
                        for a, path in zip(items, images):
                            im = Image.open(io.BytesIO(z.read(path)))
                            self.assertEqual(fingerprint(im), fingerprint(a.image))
                        if fmt == "DOCX":
                            for n in z.namelist():
                                if n.endswith((".xml", ".rels")):
                                    ET.fromstring(z.read(n))
                            doc = ET.fromstring(z.read("word/document.xml"))
                            self.assertIn(needle, "".join(doc.itertext()))
                        else:
                            text = "".join(
                                z.read(n).decode()
                                for n in z.namelist()
                                if n.endswith(".txt")
                            )
                            self.assertIn(needle, text)

    def test_examples(self):
        o = Options(fields=("title", "page"), title="Koopmansboek · 1684")
        items = prepare(self.p, [self.r], "both", o)
        self.verify(items, o, "Marië")
        for layout in ("side", "above", "separate"):
            o.layout = layout
            o.landscape = layout != "above"
            if target := os.getenv("MAKE_EXAMPLES"):
                folder = Path(target) / layout
                folder.mkdir(parents=True, exist_ok=True)
                self.verify(items, o, "Marië", folder)
            self.assertEqual(
                len(extract(encode(items, o, "PDF"))), 2 if layout == "separate" else 1
            )
            doc = zipfile.ZipFile(io.BytesIO(encode(items, o, "DOCX"))).read(
                "word/document.xml"
            )
            self.assertIn(b"<w:tblHeader", doc)
            self.assertIn(b"<table>", encode(items, o, "HTML"))
        self.assertIn(
            "Origineel",
            prepare(self.p, [self.r], "text", Options(original=True))[0].text,
        )

    def test_project_and_selection(self):
        w = Studio()
        try:
            w.open_path(str(self.file))
            ops = [
                {"crop": [12, 30, 890, 985]},
                {"angle": 2.4},
                {"adjust": [-5, 10, 20]},
            ]
            box = [20, 40, 661, 410]
            self.r.update(
                kind="crop",
                box=box,
                rotation=90,
                image_steps=ops,
                light=98,
                contrast=112,
            )
            expected = enhance(render(self.im, ops).crop(box), 98, 112).rotate(
                -90, expand=True
            )
            self.r["input_hash"] = fingerprint(expected)
            w.project["records"].append(self.r)
            w.refresh()
            w.view.box = [7, 3, 111, 200]
            w.view.scale(4, 4)
            w.path = str(self.root / "saved.json")
            w.save_project()
            w.open_path(w.path)
            self.assertEqual(
                fingerprint(raster(w.project, w.rec)), fingerprint(expected)
            )
            self.verify(
                prepare(w.project, [w.rec], "both", Options()), Options(), "Marië"
            )
            w.rec["box"] = [0, 5, 111, 166]
            with self.assertRaises(ValueError):
                raster(w.project, w.rec)
            w.rec["box"] = None
            with self.assertRaises(ValueError):
                raster(w.project, w.rec)
        finally:
            w.dirty = False
            w.close()

    def test_restored(self):
        state = [engine.PROFILES[0], None, []]
        arr, _ = engine.restore(np.asarray(self.im).copy(), state)
        self.r["restoration"] = dict(
            profile=0, state=state, pixels=hashlib.sha256(arr).hexdigest()
        )
        rec = json.loads(json.dumps(self.r))
        self.assertEqual(raster(self.p, rec).tobytes(), arr.tobytes())
        self.assertEqual(raster(self.p, rec, "original").tobytes(), self.im.tobytes())
        self.verify(prepare(self.p, [rec], "both", Options()), Options(), "Marië")
        rec["restoration"]["pixels"] = "bad"
        with self.assertRaises(ValueError):
            raster(self.p, rec)

    def test_long_incomplete(self):
        r = dict(
            self.r,
            status="incomplete",
            text=TEXT + "\n" + "Regel ſ æ ç & < > ß ĳ 1812\n" * 160 + "FINIS",
        )
        o = Options(paper="Letter", landscape=False, font=13, margin=18, ratio=43)
        items = prepare(self.p, [r], "both", o)
        self.verify(items, o, "FINIS")
        pages = extract(encode(items, o, "PDF"))
        self.assertGreater(len(pages), 3)
        self.assertEqual("".join(pages).count("Regel"), 160)
        self.assertTrue(items[0].incomplete)
        self.assertIn("FINIS", pages[-1])

    def test_segments(self):
        rows = [
            dict(
                self.r,
                segment=i + 1,
                side="page",
                group="a",
                box=[0, i * 360, 900, (i + 1) * 360],
                text="Deel " + str(i + 1),
            )
            for i in range(3)
        ]
        rows = ordered(rows[::-1])
        self.assertEqual([a["segment"] for a in rows], [1, 2, 3])
        self.verify(prepare(self.p, rows, "segments", Options()), Options(), "Deel 3")
        a = dict(self.r, kind="left", box=[0, 0, 350, 1080], pair_id="a")
        b = dict(self.r, kind="right", box=[350, 0, 900, 1080], pair_id="a")
        self.assertEqual(pair([a, b], b), [a, b])
        self.verify(prepare(self.p, [a, b], "both", Options()), Options(), "Marië")
        b["pair_id"] = "b"
        self.assertFalse(pair([a, b], a))
        self.assertNotEqual(
            unique_write(self.root / "x.txt", b"a"),
            unique_write(self.root / "x.txt", b"b"),
        )
        self.assertEqual((self.root / "x.txt").read_bytes(), b"a")

    def test_dialog(self):
        w = Studio()
        try:
            w.open_path(str(self.file))
            dialog = Publish(w)
            self.assertEqual(dialog.mode.currentData(), "image")
            self.assertEqual(raster(w.project, dialog.items[0]).size, self.im.size)
            w.project["records"].append(self.r)
            w.refresh()
            dialog = Publish(w)
            dialog.mode.setCurrentIndex(dialog.mode.findData("both"))
            dialog.fmt.setCurrentIndex(dialog.fmt.findData("PDF"))
            dialog.margin.setValue(19)
            dialog.layout_mode.setCurrentIndex(2)
            result = prepare(w.project, dialog.items, "both", dialog.config())
            preview = Preview(dialog, encode(result, dialog.config(), "PDF"))
            self.assertEqual(len(preview.doc), 2)
            preview.page.setValue(2)
            preview.doc.close()
            target = self.root / "demo.pdf"
            with patch.object(
                QFileDialog, "getSaveFileName", return_value=(str(target), "")
            ):
                dialog.run(False)
            self.assertTrue(target.is_file())
            self.assertEqual(Publish(w).margin.value(), 19)
            PREF.remove("publish/options")
        finally:
            w.dirty = False
            w.close()

    def test_unsafe(self):
        self.r["ocr_model"] = r"C:\Users\private\model"
        self.r["ocr_provider"] = "sk-secret"
        o = Options(fields=("provider", "file", "model"))
        a = prepare(self.p, [self.r], "both", o)[0]
        self.assertNotIn("private", a.meta)
        self.assertNotIn("secret", a.meta)
        uncertain = "a | b\n---|---\n1|2|3"
        self.assertEqual(list(blocks(uncertain)), uncertain.splitlines())
        self.file.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            raster(self.p, self.r)
