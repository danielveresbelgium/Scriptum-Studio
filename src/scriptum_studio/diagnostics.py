"""Local smoke test, only synthetic fixtures in a temporary profile."""

from PySide6.QtWidgets import QApplication
import numpy as np
from PIL import Image
from .studio import Studio
from .storage import ROOT, PREF
from .projects import save, dump, load_image
from .restoration import engine
from .brand import NATIVE
from .ai_dialog import AISettings


def check():
    app = QApplication([])
    w = Studio()
    w.show()
    app.processEvents()
    assert not w.clock.isActive()
    assert not w.batch.picker.combo.currentData()
    assert not PREF.contains("backend/python")
    assert w.tabs.tabText(0) == "Text"
    assert not w.windowIcon().isNull()
    assert not w.batch.keep.isVisible() or NATIVE
    im = Image.new("RGB", (320, 200), "white")
    for suffix in ("pdf", "tiff", "jpg", "png"):
        path = str(ROOT / ("proef é." + suffix))
        im.save(path)
        assert load_image(path, 0)[1] == 1
    w.open_path(path)
    out, _ = engine.restore(np.asarray(im).copy(), (engine.PROFILES[0], None, []))
    assert out.shape == (200, 320, 3)
    target = ROOT / "project.json"
    save(target, dump(w.project))
    w.dirty = False
    w.open_path(str(target))
    assert w.project["source"] == path
    from .publish_dialog import Publish, Preview
    from .publication import prepare, encode
    from zipfile import ZipFile
    from io import BytesIO

    w.append(
        dict(
            page=1,
            kind="crop",
            box=[20, 10, 160, 100],
            rotation=90,
            light=100,
            contrast=100,
            source=path,
            restoration=None,
            image_steps=[],
            raw="Antwerpen 1684 · Marië\n| A | B |\n| --- | --- |\n| 1 | 2 |",
        )
    )
    dialog = Publish(w)
    assert dialog.mode.currentData() == "both"
    opt = dialog.config()
    items = prepare(w.project, dialog.items, "both", opt)
    assert items[0].image.size == (90, 140)
    preview = Preview(dialog, encode(items, opt, "PDF"))
    assert preview.doc[0].get_textpage().search("Antwerpen").get_next()
    preview.doc.close()
    assert b"data:image/png;base64" in encode(items, opt, "HTML")
    with ZipFile(BytesIO(encode(items, opt, "DOCX"))) as doc:
        assert b"<w:tblHeader" in doc.read("word/document.xml")
    with ZipFile(BytesIO(encode(items, opt, "ZIP"))) as doc:
        assert len(doc.namelist()) == 2 and doc.testzip() is None
    dialog.deleteLater()
    dialog = AISettings(w)
    assert dialog.provider.count() == 6
    dialog.url.setText("http://127.0.0.1:1234/v1")
    dialog.model.setEditText("demo")
    dialog.save()
    w.batch.picker.saved()
    assert w.batch.picker.config()["profile"]["model"] == "demo"
    PREF.setValue("language", "NL")
    PREF.sync()
    w.batch.picker.translate()
    assert w.batch.picker.configure.text() == "AI-instellingen"
    w.dirty = False
    from .ai_ocr import document
    assert w.batch.picker.variant.findText("Historical Table OCR") >= 0
    sample = document("Name\tYear\tTown\nAda\t\tMill\nBen\t1887\t")
    w.append(dict(raw=sample, source=path, page=1, box=[0,0,320,200], kind="crop"))
    assert w.rec["raw"] == sample and w.grid.columnCount() == 3
    assert w.grid.item(2, 2).text() == "" and w.grid.item(1, 2).text() == "Mill"
    w.grid.item(1,1).setText("1886")
    assert "1886" in w.rec["xml"] and w.rec["raw"] == sample
    w.append(dict(raw=document("Plain text"), source=path, page=1, box=None))
    assert w.table_hint.text() and not w.table_actions.isHidden()
    w.dirty = False
    w.close()
    app.processEvents()
