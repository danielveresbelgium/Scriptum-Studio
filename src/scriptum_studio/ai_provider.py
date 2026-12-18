"""Local OpenAI chat adapter. No model lifecycle calls or document access."""

import base64
import http.client
import io
import json
import secrets
from dataclasses import dataclass
from urllib.parse import urlsplit

from PIL import Image, ImageDraw

PROVIDERS = {
    "strata": "Strata Desktop",
    "unsloth": "Unsloth Desktop",
    "lmstudio": "LM Studio",
    "ollama": "Ollama",
    "llamacpp": "llama.cpp server",
    "custom": "Custom OpenAI-compatible",
}


@dataclass(frozen=True)
class Profile:
    provider: str
    endpoint: str = ""
    model: str = ""
    temperature: float = 0.1
    tokens: int = 4096
    timeout: int = 60
    reasoning: str = ""
    streaming: bool = True
    usage: bool = False

    @property
    def destination(self):
        return self.provider + "/" + normalize(self.endpoint)


def normalize(url):
    import re

    url = url.strip().rstrip("/")
    if not re.fullmatch(
        r"https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]+)?(?:/[a-zA-Z0-9._~-]+)*",
        url,
    ):
        raise ValueError
    parts = urlsplit(url)
    if (
        parts.port == 0
        or set(parts.path.split("/")) & {".", ".."}
        or url.endswith(("/models", "/chat/completions"))
    ):
        raise ValueError
    return url


def vision_hint(row):
    caps = row.get("capabilities")
    for obj in [row, caps, row.get("architecture")]:
        if isinstance(obj, dict):
            for name in ("vision", "is_vision", "supports_vision"):
                if isinstance(obj.get(name), bool):
                    return obj[name]
            modes = obj.get("input_modalities")
            if isinstance(modes, list) and modes:
                return "image" in modes
    if isinstance(caps, list) and "vision" in caps:
        return True
    return None


def challenge(kind):
    if kind == "text":
        code = str(100000 + secrets.randbelow(900000))
        return "Reply with only these digits: " + code, code
    colors = ["red", "blue", "green", "yellow", "black", "white"]
    secrets.SystemRandom().shuffle(colors)
    im = Image.new("RGB", (576, 192))
    draw = ImageDraw.Draw(im)
    for i, c in enumerate(colors[:3]):
        draw.rectangle((192 * i, 0, 192 * i + 191, 191), fill=c)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return [
        {
            "type": "text",
            "text": "Name the three panels from left to right. Reply with only three English color words separated by spaces. Choose from red blue green black white yellow.",
        },
        {"type": "image_url", "image_url": {"url": url}},
    ], " ".join(colors[:3])


class OpenAIProvider:
    def __init__(self, profile, key=None):
        self.profile = profile
        self.url = urlsplit(normalize(profile.endpoint))
        self.key = key

    def request(self, route, body=None, consume=None):
        cls = (
            http.client.HTTPSConnection
            if self.url.scheme == "https"
            else http.client.HTTPConnection
        )
        conn = cls(self.url.hostname, self.url.port, timeout=self.profile.timeout)
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if body and self.profile.reasoning:
            body["reasoning_effort"] = self.profile.reasoning
        if consume and body["stream"]:
            headers["Accept"] = "text/event-stream, application/json"
            if self.profile.usage:
                body["stream_options"] = {"include_usage": True}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        try:
            conn.request(
                "GET" if body is None else "POST",
                self.url.path + route,
                None if body is None else json.dumps(body).encode(),
                headers,
            )
            res = conn.getresponse()
            if not 200 <= res.status < 300:
                return res.status, None
            if consume and "text/event-stream" in res.getheader("Content-Type", ""):
                return res.status, consume(res)
            try:
                raw = res.read(4194305)
                return res.status, json.loads(raw) if len(raw) <= 4194304 else None
            except (ValueError, RecursionError):
                return res.status, None
        finally:
            conn.close()

    def models(self):
        return self.request("/models")

    def complete(self, messages, consume=None):
        p = self.profile
        return self.request(
            "/chat/completions",
            dict(
                model=p.model,
                messages=messages,
                temperature=p.temperature,
                max_tokens=p.tokens,
                stream=bool(consume and p.streaming),
            ),
            consume,
        )

    def probe(self, kind):
        import re

        result = {"server": "unreachable", "auth": "unknown", kind: "failed"}
        try:
            if kind == "models":
                status, data = self.models()
            else:
                content, expected = challenge(kind)
                status, data = self.complete([{"role": "user", "content": content}])
            result["server"] = "HTTP " + str(status)
            if status in (401, 403):
                result["auth"] = "denied" if status == 403 else "unauthorized"
            if not 200 <= status < 300:
                return result
            result[kind] = "invalid"
            if kind == "models":
                rows = data["data"]
                if not isinstance(rows, list):
                    return result
                catalog = {
                    r["id"]: vision_hint(r)
                    for r in rows
                    if isinstance(r, dict)
                    and isinstance(r.get("id"), str)
                    and r["id"].strip()
                    and len(r["id"]) <= 512
                    and r["id"].isprintable()
                    and (not self.key or self.key not in r["id"])
                }
                if rows and not catalog:
                    return result
                result["catalog"] = catalog
                result[kind] = "ok" if catalog else "empty"
            else:
                reply = data["choices"][0]["message"]["content"]
                if not isinstance(reply, str) or not reply.strip():
                    return result
                answer = " ".join(re.findall("[a-z0-9]+", reply.lower()))
                result[kind] = "ok" if answer == expected else "mismatch"
            result["auth"] = "with_key" if self.key else "anonymous"
        except TimeoutError:
            result[kind] = "timeout"
            result["server"] = "unknown"
        except (
            OSError,
            http.client.HTTPException,
            ValueError,
            TypeError,
            IndexError,
            KeyError,
        ):
            pass
        return result
