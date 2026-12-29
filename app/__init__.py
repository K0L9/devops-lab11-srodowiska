"""Aplikacja Flask (REST API z notatkami) działająca w dwóch środowiskach: TEST i PROD."""
import logging
import time

from flask import Flask, g, request

from .config import load_config
from .db import Database
from .notify import Notifier
from .routes import APP_INFO, REQUESTS, bp


def create_app(cfg: dict | None = None, database=None, notifier=None) -> Flask:
    """Testy jednostkowe podają własne `cfg`, `database` i `notifier`; normalnie wszystko jest ze zmiennych."""
    cfg = cfg or load_config()
    logging.basicConfig(level=getattr(logging, cfg["LOG_LEVEL"], logging.INFO), force=True,
                        format=f"%(asctime)s %(levelname)s [{cfg['APP_ENV']}] %(name)s: %(message)s")
    # biblioteki HTTP nie logują szczegółów połączeń nawet przy LOG_LEVEL=DEBUG
    logging.getLogger("urllib3").setLevel(logging.INFO)
    log = logging.getLogger("app")

    app = Flask(__name__)
    app.config.update(cfg)
    app.extensions["db"] = database or Database(cfg)
    app.extensions["notifier"] = notifier or Notifier(cfg)
    app.register_blueprint(bp)
    APP_INFO.labels(cfg["APP_VERSION"], cfg["APP_ENV"]).set(1)

    @app.before_request
    def start_timer():
        g.start = time.perf_counter()

    @app.after_request
    def finish(response):
        # nagłówki bezpieczeństwa, ich obecność sprawdza OWASP ZAP na TEST
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'")
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"

        # etykieta to szablon trasy, a nie surowy adres (inaczej każdy URL tworzyłby nową serię)
        route = request.url_rule.rule if request.url_rule else "other"
        REQUESTS.labels(request.method, route, response.status_code).inc()
        # sondy i Prometheus odpytują co kilka sekund, więc widać je tylko na poziomie DEBUG
        level = logging.DEBUG if route in ("/live", "/health", "/metrics") else logging.INFO
        ms = (time.perf_counter() - g.start) * 1000
        path = request.path.replace("\r", "").replace("\n", "")
        log.log(level, "%s %s -> %s (%.1f ms)", request.method, path, response.status_code, ms)
        return response

    if database is None:
        app.extensions["db"].init()
    log.info("Start: środowisko=%s wersja=%s baza=%s powiadomienia=%s reset_danych=%s", cfg["APP_ENV"],
             cfg["APP_VERSION"], cfg["DB_HOST"], cfg["NOTIFY_URL"], cfg["ALLOW_DATA_RESET"])
    return app
