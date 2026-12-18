from test_publication import (
    APP,
    record,
    prepare,
    Options,
    Studio,
    Publish,
    PREF,
    Path,
    QFileDialog,
    patch,
    Image,
    unittest,
    tempfile,
    encode,
    extract,
)
import io, zipfile
from scriptum_studio.export import export


class BatchExport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)
        self.file = self.dest / "pages.tif"
        Image.new("RGB", (300, 400), "red").save(
            self.file,
            save_all=True,
            append_images=[Image.new("RGB", (300, 400), "blue")],
        )
        self.w = Studio()
        self.w.open_path(str(self.file))
        self.rows = [
            record(
                self.file,
                page=p,
                segment=n,
                kind="page · " + str(n),
                side="page",
                group=str(p),
                box=[0, 200 * (n - 1), 300, 200 * n],
                text=f"Pagina {p} Deel {n}",
            )
            for p in (2, 1)
            for n in (2, 1)
        ]
        self.w.project["records"] = self.rows
        self.w.refresh()

    def tearDown(self):
        self.w.dirty = False
        self.w.close()
        PREF.remove("publish/options")

    def test_files(self):
        for fmt in ("HTML", "DOCX", "PDF", "ZIP"):
            dlg = Publish(self.w)
            dlg.mode.setCurrentIndex(dlg.mode.findData("segments"))
            dlg.multiple.setCurrentIndex(1)
            dlg.fmt.setCurrentIndex(dlg.fmt.findData(fmt))
            self.assertEqual(
                [(a["page"], a["segment"]) for a in dlg.items],
                [(1, 1), (1, 2), (2, 1), (2, 2)],
            )
            with patch.object(
                QFileDialog, "getExistingDirectory", return_value=str(self.dest)
            ):
                dlg.run(False)
            files = sorted(self.dest.glob("*." + fmt.lower()))
            self.assertEqual(len(files), 4)
            if fmt == "PDF":
                self.assertIn("Pagina 2 Deel 1", extract(files[2].read_bytes())[0])
            if fmt == "ZIP":
                with zipfile.ZipFile(files[2]) as z:
                    pic = Image.open(
                        io.BytesIO(
                            z.read(next(n for n in z.namelist() if n.endswith(".png")))
                        )
                    )
                    self.assertEqual(pic.size, (300, 200))
                    self.assertEqual(pic.getpixel((1, 1)), (0, 0, 255))
        self.assertNotIn(str(self.dest), export(self.rows[0], "JSON", False, 0, ""))

    def test_pages(self):
        dialog = Publish(self.w)
        dialog.mode.setCurrentIndex(dialog.mode.findData("image"))
        dialog.scope.setCurrentIndex(dialog.scope.findData("All available pages"))
        pages = prepare(self.w.project, dialog.items, "image", Options())
        self.assertEqual([a.image.size for a in pages], [(300, 400)] * 2)
        self.assertIsNone(pages[0].text)
        dialog.mode.setCurrentIndex(dialog.mode.findData("both"))
        dialog.scope.setCurrentIndex(dialog.scope.findData("All available pages"))
        self.assertEqual(len(dialog.items), 4)
        o = Options(layout="separate", fields=())
        items = prepare(self.w.project, dialog.items, "both", o)
        self.assertEqual(len(extract(encode(items, o, "PDF"))), 8)
        self.w.project["ocr_drafts"] = [
            dict(page=1, box=[2, 2, 32, 55], text="DRAFT", status="incomplete")
        ]
        d = Publish(self.w)
        d.record.setCurrentIndex(4)
        self.assertEqual(d.mode.findData("both"), -1)
        self.assertTrue(d.notice.text())
        d.mode.setCurrentIndex(d.mode.findData("text"))
        d.fmt.setCurrentIndex(d.fmt.findData("TXT"))
        path = self.dest / "partial.txt"
        with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
            d.run(False)
        self.assertIn("DRAFT", path.read_text())
        self.assertNotEqual(path.read_text(), "DRAFT")
