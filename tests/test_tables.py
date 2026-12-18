"""Synthetic fixtures only. No inference service is contacted."""
import csv
import io
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

from PySide6.QtWidgets import QApplication
from scriptum_studio.ai_ocr import document, output, PROMPTS
from scriptum_studio.export import export
from scriptum_studio.publication import Options, prepare, encode
from scriptum_studio.records import parse, grid, tables, readable
from scriptum_studio.studio import Studio
from scriptum_studio.table_import import corrected, convert

SAMPLE = Path(__file__).resolve().parents[1] / "examples/inventory.png"
TSV = "Surname\tName\tYear\nBrown\tAnna\t1887\n\tJan\t\nField\t\t1888"
EXPECTED = [line.split("\t") for line in TSV.splitlines()]
HTML = """<table><thead><tr><th>Surname</th><th>Name</th><th>Year</th></tr></thead>
<tbody><tr><td>Brown</td><td>Anna</td><td>1887</td></tr>
<tr><td></td><td>Jan</td><td></td></tr>
<tr><td>Field</td><td></td><td>1888</td></tr></tbody></table>"""
MD = """| Surname | Name | Year |
|:---|---|---:|
|Brown|Anna|1887|
||Jan||
|Field||1888|"""


def rows(xml):
    return grid(tables(parse(xml))[0])


class Tables(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.w = w = Studio()
        w.warn = Mock()
        w.ask = Mock(return_value=True)
        w.open_path(str(SAMPLE))
        w.tabs.setCurrentIndex(1)

    def tearDown(self):
        self.w.dirty = False
        self.w.close()

    def add(self, raw):
        self.w.append(dict(raw=raw, source=str(SAMPLE), page=1, box=[0,0,40,40],
                           kind="crop", rotation=0, light=100, contrast=100,
                           image_steps=[], restoration=None))
        return self.w.rec

    def test_native_and_churro_xml(self):
        native = SAMPLE.with_suffix(".xml").read_text(encoding="utf8")
        xml = '<HistoricalDocument xmlns="urn:demo"><Page>'+native+'</Page></HistoricalDocument>'
        for raw in [native, output(xml, True)]:
            r = self.add(raw)
            self.assertEqual(raw, r["xml"])
            self.assertEqual(rows(raw)[0], ["Lot", "Material", "Colour", "Units"])
            self.assertEqual(self.w.grid.columnCount(), 4)

    def test_external_formats(self):
        self.assertIn("Historical Table OCR", PROMPTS)
        for text in (HTML, TSV, MD, "\x60\x60\x60html\n"+HTML+"\n\x60\x60\x60"):
            for raw in (output(text, False), text):
                r = self.add(raw)
                self.assertEqual(rows(r["xml"]), EXPECTED)
                self.assertEqual(self.w.raw.toPlainText(), raw)
                self.assertEqual(self.w.grid.item(2, 2).text(), "")
                self.assertEqual(r["text"], TSV)

    def test_legacy_recovery_and_undo(self):
        raw = document(TSV)
        r = self.add(raw)
        r.update(xml=raw, text=TSV.replace("\tJan\t","Jan"))
        self.w.load_record()
        self.assertFalse(self.w.table_actions.isHidden())
        self.w.start = Mock()
        self.w.detect_table()
        self.assertEqual(rows(r["xml"]), EXPECTED)
        self.w.history(False)
        self.assertEqual(r["xml"], raw)
        self.w.history(True)
        self.assertEqual(rows(r["xml"]), EXPECTED)
        self.w.start.assert_not_called()

    def test_refuse_ambiguous(self):
        for text in ["A report\nA second line", "A\tB\nC\tD\tE", "A | B\n---|---\n1|2|3",
                     "<table><tr><td rowspan='2'>A</td><td>B</td></tr></table>",
                     "<table><tr><td>A</td>", "A  B\nC  D", "name\n1887"]:
            raw = document(text)
            self.assertEqual(corrected(raw), raw)
            self.add(raw)
            self.assertEqual(self.w.grid.rowCount(),0)
            self.assertTrue(self.w.table_hint.text())
            self.w.detect_table()
            self.assertEqual(self.w.rec["xml"], raw)

    def test_manual(self):
        raw = document("Anna  1887\nJan  1889")
        r = self.add(raw)
        with patch("scriptum_studio.editor.QInputDialog.getItem",
                   side_effect=lambda *a: (a[3][0],True)):
            self.w.detect_table(True)
        self.assertEqual(rows(r["xml"]), [["Anna","1887"],["Jan","1889"]])
        self.assertIn('review="required"',r["xml"])
        self.assertEqual(r["raw"],raw)
        self.assertIsNone(convert("a  b\nc  d  e","spaces"))

    def test_profile_requires_consent(self):
        w = self.w
        self.add(document("No table"))
        w.start = Mock()
        w.batch.picker.combo.setCurrentIndex(1)
        w.ask.return_value = False
        w.transcribe_table()
        w.start.assert_not_called()
        w.ask.return_value = True
        w.transcribe_table()
        w.start.assert_called_once_with("crop")
        self.assertEqual(w.batch.picker.variant.currentText(),"Historical Table OCR")

    def test_row_tools(self):
        r = self.add(document(TSV))
        w = self.w
        w.grid.setCurrentCell(1,1)
        w.verify_row(2)
        self.assertEqual(r["rows"]["0:1"],"verified")
        w.grid.setCurrentCell(1,1)
        w.structure("down")
        self.assertEqual(rows(r["xml"])[2],EXPECTED[1])
        w.grid.setCurrentCell(2,1)
        w.structure("r+")
        self.assertEqual(rows(r["xml"])[3],["","",""])
        self.assertEqual(r["raw"],document(TSV))

    def test_corrected_exports(self):
        r = self.add(document(HTML))
        self.w.grid.item(1,1).setText("Anne")
        self.assertEqual(rows(r["xml"])[1][1],"Anne")
        for fmt, delim in (("CSV",","),("Excel",";")):
            for orig, name in [(True, "Anna"),(False,"Anne")]:
                data = export(r,fmt,orig,0,"unchecked").lstrip("\ufeff")
                cells = list(csv.reader(io.StringIO(data),delimiter=delim))
                self.assertEqual(cells[1][1],name)
                self.assertEqual(cells[2][:3],["","Jan",""])
        self.assertEqual(rows(export(r,"XML",False,0,""))[3], EXPECTED[3])
        self.assertIn("\tJan\t\n",export(r,"TXT",False,0,""))
        opt = Options()
        items = prepare(self.w.project,[r],"both",opt)
        self.assertIn(b"<td></td><td>Jan</td><td></td>",encode(items,opt,"HTML"))
        self.assertIn(b"<th>Surname</th>",encode(items,opt,"HTML"))
        with zipfile.ZipFile(io.BytesIO(encode(items,opt,"DOCX"))) as doc:
            tree = parse(doc.read("word/document.xml"))
            trs = tree.findall(".//{*}tbl/{*}tr")
            self.assertTrue(any(len(tr.findall("{*}tc")) == 3 for tr in trs))
            self.assertIn("Anne","".join(tree.itertext()))
        with zipfile.ZipFile(io.BytesIO(encode(items,opt,"ZIP"))) as doc:
            text = doc.read(next(p for p in doc.namelist() if p.endswith(".txt")))
            self.assertIn(b"\tJan\t\n",text)
        import pypdfium2 as pdf
        with pdf.PdfDocument(encode(items,opt,"PDF")) as doc:
            self.assertTrue(doc[0].get_textpage().search("Anne").get_next())
        self.assertEqual(r["raw"],document(HTML))


    def test_simulated_provider_responses(self):
        from scriptum_studio.ai_ocr import transcribe
        from scriptum_studio.ai_provider import Profile
        xml = '<HistoricalDocument><Page>'+SAMPLE.with_suffix(".xml").read_text(encoding="utf8")+'</Page></HistoricalDocument>'
        for provider, model, variant, response in [
            ("unsloth", "stanford-oval/churro-3B", "Stanford Churro-3B", xml),
            ("unsloth", "Gemma 4", "Generic Vision OCR", MD),
            ("unsloth", "Gemma 4", "Historical Table OCR", HTML),
            ("strata", "qwen4-35b-a3b-ud-iq4_xs", "Generic Vision OCR", TSV),
        ]:
            with self.subTest(model=model, variant=variant):
                profile = Profile(provider, "http://127.0.0.1:1234/v1", model)
                data = {"choices":[{"message":{"content":response}, "finish_reason":"stop"}],
                        "usage":{"completion_tokens":2028}}
                with patch("scriptum_studio.ai_ocr.ai_credentials.read",return_value=None),                      patch("scriptum_studio.ai_ocr.OpenAIProvider.complete",return_value=(200,data)):
                    result = transcribe(profile, PROMPTS[variant], SAMPLE, variant, lambda **e: None)
                self.assertEqual(result["finish_reason"], "stop")
                self.assertEqual(result["completion_tokens"], 2028)
                r = self.add(result["raw"])
                self.assertEqual(rows(r["xml"]),rows(xml) if response==xml else EXPECTED)
