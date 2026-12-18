import base64
import io
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scriptum_studio.ai_provider import OpenAIProvider, Profile, normalize
from PIL import Image


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Authorization") != "Bearer dummy":
            self.send_error(401)
            return
        if self.path == "/v1/models":
            data = {"data": [{"id": "test", "is_vision": True}]}
        elif self.path == "/v1/chat/completions":
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            msg = body["messages"][0]["content"]
            if isinstance(msg, str):
                reply = msg.split()[-1]
            else:
                raw = msg[1]["image_url"]["url"].split(",")[1]
                image = Image.open(io.BytesIO(base64.b64decode(raw)))
                names = ["red", "blue", "green", "yellow", "black", "white"]
                colors = {
                    Image.new("RGB", (1, 1), c).getpixel((0, 0)): c for c in names
                }
                reply = " ".join(
                    colors[image.getpixel((x, 90))] for x in (90, 280, 470)
                )
            if body["model"] != "test":
                reply = "wrong"
            data = {"choices": [{"message": {"content": reply}}]}
        elif self.path == "/redirect/models":
            self.send_response(302)
            self.send_header("Location", "/v1/models")
            self.end_headers()
            return
        else:
            data = {}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    do_POST = do_GET


class ProviderTests(unittest.TestCase):
    def test_local(self):
        for url in (
            "http://example.org",
            "http://localhost@evil",
            "http://localhost:65536",
            "http://localhost/v1?key=test",
            "http://localhost/v1/models",
        ):
            with self.assertRaises(ValueError):
                normalize(url)

    def test_requests(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.shutdown)
            base = f"http://127.0.0.1:{server.server_port}"

            def client(path="/v1", key="dummy", model="test"):
                return OpenAIProvider(Profile("custom", base + path, model), key)

            self.assertEqual(client(key=None).probe("models")["auth"], "unauthorized")
            self.assertEqual(client("/redirect").probe("models")["server"], "HTTP 302")
            self.assertEqual(client("/bad").probe("models")["models"], "invalid")
            self.assertEqual(client().probe("models")["catalog"], {"test": True})
            for k in ("text", "image"):
                self.assertEqual(client().probe(k)[k], "ok")
                self.assertEqual(client(model="bad").probe(k)[k], "mismatch")
            server.shutdown()
