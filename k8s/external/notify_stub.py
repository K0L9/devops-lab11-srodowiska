"""
Atrapa zewnętrznej usługi powiadomień (np. bramki SMS lub e-mail).

Ten sam skrypt działa w dwóch wariantach, tak jak u prawdziwych dostawców:
  MODE=sandbox - przyjmuje wiadomości, ale niczego nie "wysyła",
  MODE=live    - "wysyła" wiadomości do klientów.
Każdy wariant zna tylko swój klucz API, więc klucz z TEST nie zadziała na live.
"""
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODE = os.environ["MODE"]
API_KEY = os.environ["API_KEY"]


class Handler(BaseHTTPRequestHandler):
    received = 0

    def reply(self, status: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(200, {"mode": MODE, "received": Handler.received})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if not hmac.compare_digest(self.headers.get("X-Api-Key", ""), API_KEY):
            print(f"[{MODE}] ODRZUCONO: nieprawidłowy klucz API", flush=True)
            return self.reply(401, {"error": "nieprawidłowy klucz API"})
        Handler.received += 1
        action = "WYSŁANO do klienta" if MODE == "live" else "zapisano, bez wysyłki"
        print(f"[{MODE}] {action}: {json.loads(raw)['message']}", flush=True)
        self.reply(200, {"mode": MODE})

    def log_message(self, *args):   # wyłącza domyślny log każdego żądania (sondy)
        pass


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()  # nosec B104
