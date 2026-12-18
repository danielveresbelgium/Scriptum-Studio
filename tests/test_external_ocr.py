import json
import os
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

TEXT = "Den 3en dagh & <Jan>\n\ngeſchreven."


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(body)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(
            json.dumps(
                {
                    "choices": [
                        {
                            "finish_reason": self.server.reason,
                            "message": {"content": TEXT},
                        }
                    ]
                }
            ).encode()
        )


class ExternalOCR(unittest.TestCase):
    def test_workflow(self):
        with (
            tempfile.TemporaryDirectory() as isolated,
            patch.dict(os.environ, SCRIPTUM_STUDIO_HOME=isolated),
        ):
            self.run_workflow()

    def run_workflow(self):
        from scriptum_studio.records import parse
        from scriptum_studio.studio import Studio
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication(
            ["studio", "-platform", "offscreen"]
        )
        with (
            tempfile.TemporaryDirectory() as home,
            ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
        ):
            server.requests = []
            server.reason = "stop"
            threading.Thread(target=server.serve_forever, daemon=True).start()
            w = Studio()
            b = w.batch
            w.warn = Mock()
            w.backup = Mock()

            def wait_for(predicate):
                end = time.monotonic() + 12
                while not predicate() and time.monotonic() < end:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertTrue(predicate())

            try:
                w.open_path(
                    str(Path(__file__).resolve().parents[1] / "examples/inventory.png")
                )
                self.assertEqual(b.picker.combo.currentIndex(), 0)
                b.picker.settings = QSettings(home + "/test.ini", QSettings.IniFormat)
                b.picker.settings.setValue("ocr/prompt", "Line by line")
                b.picker.limit.setValue(4096)
                with patch.object(b, "load", side_effect=AssertionError):
                    for i, op in enumerate(("page", "crop", "both"), 1):
                        provider = b.picker.combo.itemData(i)
                        b.picker.settings.setValue(
                            provider,
                            json.dumps(
                                dict(
                                    provider=provider,
                                    endpoint=f"http://127.0.0.1:{server.server_port}/v1",
                                    model="test",
                                )
                            ),
                        )
                        b.picker.combo.setCurrentIndex(i)
                        w.view.box = [1, 2, 30, 40]
                        w.start(op)
                        if op == "both":
                            b.toggle()
                            wait_for(lambda: len(b.times) == 1)
                            b.toggle()
                        wait_for(lambda: not w.busy)
                        w.warn.assert_not_called()
                        self.assertEqual(w.text.toPlainText(), TEXT)
                        self.assertEqual(w.rec["ocr_provider"], provider)
                        self.assertEqual(w.raw.toPlainText(), b.live.toPlainText())
                        self.assertEqual(
                            len(parse(w.rec["xml"]).findall(".//{*}Line")), 3
                        )
                        if op == "crop":
                            self.assertEqual(w.rec["box"], [1, 2, 30, 40])
                    self.assertEqual(len(server.requests), 4)
                    self.assertEqual(
                        server.requests[0]["messages"][0]["content"][0]["text"],
                        "Line by line",
                    )
                    self.assertEqual(server.requests[0]["max_tokens"], 4096)
                    before = len(w.project["records"])
                    server.reason = "length"
                    w.start("page")
                    wait_for(lambda: not w.busy)
                    w.warn.assert_called_once()
                    w.start("page")
                    b.cancel()
                    self.assertFalse(w.busy)
                    self.assertEqual(len(w.project["records"]), before)
            finally:
                if w.busy:
                    b.cancel()
                w.dirty = False
                w.close()
                server.shutdown()
