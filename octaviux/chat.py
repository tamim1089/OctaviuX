"""The chat page: type to him in place of talking. It is served to this computer only."""
import http.server
import json
import threading
from pathlib import Path

PAGE = Path(__file__).with_name("chat.html")


def serve(voice, port):
    here = {f"127.0.0.1:{port}", f"localhost:{port}"}
    turn = threading.Lock()

    class Chat(http.server.BaseHTTPRequestHandler):
        def send(self, code, kind="text/plain", data=b""):
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.headers.get("Host") not in here or self.path != "/":
                return self.send(404)
            voice.brain.warm()                               # loading takes about 15 s, so it starts before you have typed
            self.send(200, "text/html; charset=utf-8", PAGE.read_bytes())

        def do_POST(self):
            """Another website open in the browser must not be able to give orders, so the address, the origin and the type all have to fit."""
            size = self.headers.get("Content-Length", "")
            if (self.headers.get("Host") not in here or self.headers.get("Origin", "").removeprefix("http://") not in here
                    or self.headers.get("Content-Type") != "application/json" or self.path != "/say" or not size.isdigit() or not 0 < int(size) < 10_000):
                return self.send(403)
            try:
                text = json.loads(self.rfile.read(int(size)))["text"].strip()
            except (ValueError, KeyError, TypeError, AttributeError):
                return self.send(400)
            if not text:
                return self.send(400)
            with turn:
                answer, asks = voice.typed(text)
            self.send(200, "application/json", json.dumps({"answer": answer, "asks": asks}).encode())

        def log_message(self, *_):
            pass

    try:
        s = http.server.ThreadingHTTPServer(("127.0.0.1", port), Chat)
    except OSError as x:
        return print(f"The chat page is off: {x}", flush=True)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    print(f"Chat page: http://127.0.0.1:{port}", flush=True)
