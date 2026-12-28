"""Runs on the rented machine, in front of ollama. It answers only with the right key, only for chat, and only with
one model. The tunnel makes this port public, so everything else stays on 127.0.0.1.
python gate.py MODEL   (the key comes from the file `key` next to it)"""
import hmac
import http.server
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

MODEL, KEY = sys.argv[1], (Path(__file__).parent / "key").read_text().strip()
OLLAMA = "http://127.0.0.1:11577"


class Gate(http.server.BaseHTTPRequestHandler):
    def reply(self, code, data=b""):
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return hmac.compare_digest(self.headers.get("Authorization", "").encode("latin-1", "replace"), f"Bearer {KEY}".encode())

    def do_GET(self):
        self.reply(200 if self.allowed() and self.path == "/up" else 404)

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0) if (self.headers.get("Content-Length") or "0").isdigit() else 0
        if not self.allowed() or self.path != "/api/chat" or not 0 < size < 200_000:
            return self.reply(404)
        try:
            d = json.loads(self.rfile.read(size))
            o = d.get("options") or {}
            body = {"model": MODEL, "messages": d["messages"], "stream": bool(d.get("stream")), "think": False, "keep_alive": -1,
                    "options": {"temperature": o.get("temperature", 0), "num_predict": min(int(o.get("num_predict", 200)), 1200), "num_ctx": 4096}}
            if d.get("format"):
                body["format"] = d["format"]
            r = urllib.request.urlopen(urllib.request.Request(OLLAMA + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=120)
        except (ValueError, KeyError, TypeError, AttributeError):
            return self.reply(400)
        except (urllib.error.URLError, OSError):
            return self.reply(502)
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Connection", "close")
        self.end_headers()
        for line in r:                                       # one line per piece of the answer, passed on at once
            self.wfile.write(line)
            self.wfile.flush()

    def log_message(self, *_):
        pass                                                 # orders are never written down


http.server.ThreadingHTTPServer(("127.0.0.1", 8091), Gate).serve_forever()
