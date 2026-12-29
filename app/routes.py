"""Endpointy REST API."""
import socket

from flask import Blueprint, current_app, jsonify, render_template, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, generate_latest

from .config import REQUIRED, SECRET_KEYS

bp = Blueprint("api", __name__)

REQUESTS = Counter("app_requests_total", "Liczba żądań HTTP", ["method", "path", "status"])
NOTIFICATIONS = Counter("app_notifications_total", "Powiadomienia według wyniku", ["result"])
APP_INFO = Gauge("app_info", "Wersja i środowisko aplikacji", ["version", "app_env"])


def db():
    return current_app.extensions["db"]


def info() -> dict:
    cfg = current_app.config
    return {"app_env": cfg["APP_ENV"], "version": cfg["APP_VERSION"], "commit": cfg["GIT_SHA"],
            "hostname": socket.gethostname()}


@bp.get("/")
def index():
    """Strona, na której od razu widać, w którym środowisku jesteśmy."""
    return render_template("index.html", info=info(), cfg=current_app.config, notes=db().list()[-8:],
                           count=db().count())


@bp.get("/version")
def version():
    return jsonify(info())


@bp.get("/config")
def show_config():
    """Konfiguracja wczytana ze środowiska. Haseł i kluczy nie pokazujemy."""
    cfg = current_app.config
    public = [k for k in REQUIRED if k not in SECRET_KEYS] + ["LOG_LEVEL", "ALLOW_DATA_RESET"]
    return jsonify({"configmap": {k: cfg[k] for k in public},
                    "secret": {k: "ustawione" if cfg.get(k) else "BRAK" for k in SECRET_KEYS}})


@bp.get("/live")
def live():
    """livenessProbe: czy proces odpowiada (bez sprawdzania bazy)."""
    return jsonify({"status": "alive"})


@bp.get("/health")
def health():
    """readinessProbe: bez bazy pod nie dostaje ruchu."""
    ok = db().is_connected()
    body = {"status": "ok" if ok else "degraded", "database": "connected" if ok else "disconnected", **info()}
    return jsonify(body), (200 if ok else 503)


@bp.get("/api/notes")
def get_notes():
    return jsonify(db().list())


@bp.post("/api/notes")
def create_note():
    data = request.get_json(silent=True)
    text = str(data.get("text", "")).strip() if isinstance(data, dict) else ""
    if not text or len(text) > 500:
        return jsonify({"error": "pole 'text' jest wymagane (maks. 500 znaków)"}), 400
    author = str(data.get("author") or "anonim").strip()[:50]
    note = db().add(text, author)
    result = current_app.extensions["notifier"].send(f"Nowa notatka #{note['id']}")
    NOTIFICATIONS.labels(result).inc()
    return jsonify({**note, "notification": result}), 201


@bp.delete("/api/notes/<int:note_id>")
def delete_note(note_id: int):
    return ("", 204) if db().delete(note_id) else (jsonify({"error": "nie ma takiej notatki"}), 404)


@bp.post("/api/test/reset")
def reset():
    """Czyszczenie danych przed testami. Na PROD endpoint zachowuje się, jakby nie istniał."""
    if not current_app.config["ALLOW_DATA_RESET"]:
        return jsonify({"error": "nie znaleziono"}), 404
    return jsonify({"deleted": db().reset()})


@bp.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}
