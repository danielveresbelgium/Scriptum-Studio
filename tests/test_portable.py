import io, json, os, time, threading, unittest, uuid, subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import Mock
from scriptum_studio import ai_credentials as vault
from scriptum_studio.ai_ocr import Response, output, CHURRO, PROMPTS
from scriptum_studio.ai_provider import PROVIDERS

SAMPLE = Path(__file__).resolve().parents[1] / "examples/inventory.png"


class Stream(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        self.server.body = json.loads(
            self.rfile.read(int(self.headers["Content-Length"]))
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def send(**event):
            self.wfile.write(b"data: " + json.dumps(event).encode() + b"\n\n")
            self.wfile.flush()

        send(choices=[dict(delta=dict(reasoning_content="private"))])
        send(choices=[dict(delta=dict(content="<thi"))])
        send(choices=[dict(delta=dict(content="nk>private</think>Jan"))])
        if self.server.mode == "drop":
            return
        if self.server.mode == "slow":
            time.sleep(2)
            return
        send(
            choices=[
                dict(delta=dict(content=" de Boer"), finish_reason=self.server.mode)
            ]
        )
        send(choices=[], usage={"completion_tokens": 9})
        self.wfile.write(b"data: [DONE]\n\n")


class Portable(unittest.TestCase):
    def test_credentials(self):
        name = "synthetic-" + uuid.uuid4().hex
        self.assertIsNone(vault.read(name))
        try:
            vault.write(name, "dummy")
            self.assertEqual(vault.read(name), "dummy")
        finally:
            vault.remove(name)
        self.assertIsNone(vault.read(name))

    def test_xml(self):
        xml = (
            "<HistoricalDocument><Page>"
            + SAMPLE.with_suffix(".xml").read_text(encoding="utf8")
            + "</Page></HistoricalDocument>"
        )
        self.assertEqual(output(xml.strip(), True), xml.strip())
        self.assertEqual(list(PROMPTS.values()).count(CHURRO), 2)
        for text in ["<x/>", "<HistoricalDocument>", "<!DOCTYPE x><x/>", "plain"]:
            with self.assertRaises(Exception):
                output(text, True)

    def test_loop(self):
        with self.assertRaises(RuntimeError):
            Response(None, lambda **e: None).add(
                {"choices": [{"delta": {"content": "abcdefgh" * 100}}]}
            )

    def test_stream(self):
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QSettings
        from scriptum_studio.studio import Studio
        import tempfile

        app = QApplication.instance() or QApplication(
            ["studio", "-platform", "offscreen"]
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), Stream) as server,
        ):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            if helper_path := os.getenv("TEST_HELPER"):
                from unittest.mock import patch
                from scriptum_studio import engine_picker
                self.enterContext(patch.object(engine_picker,"FROZEN",True))
                self.enterContext(patch.object(engine_picker,"sys",Mock(executable=helper_path)))
            w = Studio()
            w.warn = Mock()
            w.backup = Mock()
            w.open_path(str(SAMPLE))
            b = w.batch
            b.picker.settings = QSettings(tmp + "/test.ini", QSettings.IniFormat)
            base = f"http://127.0.0.1:{server.server_port}/v1"

            def wait(pred):
                end = time.monotonic() + 10
                while not pred() and time.monotonic() < end:
                    app.processEvents()
                    time.sleep(0.01)
                self.assertTrue(pred())

            try:
                for code in PROVIDERS:
                    server.mode = "stop"
                    p = dict(
                        endpoint=base,
                        model="sample",
                        provider=code,
                        timeout=1,
                        reasoning="low",
                        usage=True,
                    )
                    b.picker.settings.setValue(code, json.dumps(p))
                    b.picker.combo.setCurrentIndex(b.picker.combo.findData(code))
                    w.start("page")
                    wait(lambda: not w.busy)
                    self.assertEqual(w.rec["ocr_provider"], code)
                    self.assertEqual(w.rec["text"], "Jan de Boer")
                    self.assertEqual(w.rec["completion_tokens"], 9)
                    self.assertLessEqual(w.rec["ttft"], w.rec["first_text"])
                    self.assertEqual(server.body["reasoning_effort"], "low")
                    self.assertTrue(server.body["stream"])
                n = len(w.project["records"])
                for mode in ["cancel", "slow", "drop", "length"]:
                    server.mode = "slow" if mode == "cancel" else mode
                    w.start("page")
                    if mode == "cancel":
                        wait(lambda: b.live.toPlainText() == "Jan")
                        self.assertTrue(w.busy)
                        b.cancel()
                    wait(lambda: not w.busy)
                    self.assertEqual(len(w.project["records"]), n)
                    self.assertEqual(w.rec["text"], "Jan de Boer")
                    self.assertNotIn("private", b.drafts.toPlainText())
                self.assertEqual(len(w.project["ocr_drafts"]), 4)
                server.mode = "stop"
                w.start("page")
                wait(lambda: not w.busy)
                self.assertEqual(len(w.project["records"]), n + 1)
                if helper := os.getenv("TEST_HELPER"):
                    job = dict(
                        profile=p,
                        path=str(SAMPLE),
                        prompt=CHURRO,
                        variant="Stanford Churro-3B",
                    )
                    r = subprocess.run(
                        [helper],
                        input=json.dumps(job).encode(),
                        capture_output=True,
                        timeout=12,
                        check=True,
                    )
                    self.assertEqual(
                        server.body["messages"][0], dict(role="system", content=CHURRO)
                    )
                    self.assertEqual(len(server.body["messages"][1]["content"]), 1)
                    self.assertIn("error", json.loads(r.stdout.splitlines()[-1]))
                    job.update(prompt="Read", variant="Generic Vision OCR")
                    r = subprocess.run(
                        [helper],
                        input=json.dumps(job).encode(),
                        capture_output=True,
                        timeout=12,
                        check=True,
                    )
                    self.assertIn(
                        "Jan de Boer", json.loads(r.stdout.splitlines()[-1])["raw"]
                    )
            finally:
                if w.busy:
                    b.cancel()
                w.dirty = False
                w.close()
                server.shutdown()

