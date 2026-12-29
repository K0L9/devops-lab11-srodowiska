"""Testy jednostkowe: baza i usługa zewnętrzna są podmienione na proste atrapy."""
import pytest

from app import create_app
from app.config import ConfigError, load_config
from app.db import Database, WrongEnvironmentError

BASE = {"APP_ENV": "test", "DB_HOST": "db", "POSTGRES_DB": "notes_test", "POSTGRES_USER": "u",
        "POSTGRES_PASSWORD": "tajne-haslo", "NOTIFY_URL": "http://sandbox", "NOTIFY_API_KEY": "tajny-klucz",
        "ALLOW_DATA_RESET": "true"}
PROD = {**BASE, "APP_ENV": "production", "ALLOW_DATA_RESET": "false"}


class FakeDb:
    def __init__(self, connected=True):
        self.connected, self.notes = connected, []

    def is_connected(self):
        return self.connected

    def list(self):
        return self.notes

    def count(self):
        return len(self.notes)

    def add(self, text, author="anonim"):
        self.notes.append({"id": len(self.notes) + 1, "text": text, "created_at": "2026-12-29", "author": author})
        return self.notes[-1]

    def reset(self):
        n, self.notes = len(self.notes), []
        return n


class FakeNotifier:
    def send(self, message):
        return "sandbox"


def client(env=BASE, database=None):
    return create_app(load_config(env), database or FakeDb(), FakeNotifier()).test_client()


# --- konfiguracja środowisk ---
@pytest.mark.parametrize("key", ["APP_ENV", "DB_HOST", "POSTGRES_PASSWORD", "NOTIFY_URL"])
def test_missing_variable_stops_start(key):
    with pytest.raises(ConfigError, match=key):
        load_config({k: v for k, v in BASE.items() if k != key})


def test_unknown_environment_is_rejected():
    with pytest.raises(ConfigError, match="Nieznane"):
        load_config({**BASE, "APP_ENV": "staging"})


def test_reset_flag_is_forbidden_on_production():
    with pytest.raises(ConfigError, match="zabronione"):
        load_config({**PROD, "ALLOW_DATA_RESET": "true"})


def test_app_refuses_database_of_other_environment():
    with pytest.raises(WrongEnvironmentError):
        Database(load_config(BASE)).check_owner("production")


# --- zachowanie zależne od środowiska ---
def test_reset_works_on_test():
    db = FakeDb()
    db.add("x")
    assert client(BASE, db).post("/api/test/reset").get_json() == {"deleted": 1}


def test_reset_does_not_exist_on_production():
    db = FakeDb()
    db.add("ważne dane")
    assert client(PROD, db).post("/api/test/reset").status_code == 404
    assert db.count() == 1


def test_page_shows_environment():
    assert "ŚRODOWISKO TESTOWE" in client(BASE).get("/").get_data(as_text=True)
    assert "PRODUKCJA" in client(PROD).get("/").get_data(as_text=True)


def test_config_endpoint_hides_secrets():
    body = client().get("/config").get_data(as_text=True)
    assert "notes_test" in body
    assert "tajne-haslo" not in body and "tajny-klucz" not in body


# --- API ---
def test_health_depends_on_database():
    assert client().get("/health").status_code == 200
    assert client(database=FakeDb(connected=False)).get("/health").status_code == 503
    assert client(database=FakeDb(connected=False)).get("/live").status_code == 200


def test_create_note_sends_notification():
    resp = client().post("/api/notes", json={"text": "abc"})
    assert resp.status_code == 201 and resp.get_json()["notification"] == "sandbox"


def test_author_is_optional():
    api = client()
    assert api.post("/api/notes", json={"text": "a", "author": "Jan"}).get_json()["author"] == "Jan"
    assert api.post("/api/notes", json={"text": "a"}).get_json()["author"] == "anonim"


@pytest.mark.parametrize("body", [{}, {"text": " "}, {"text": "x" * 501}, ["lista"]])
def test_invalid_note_is_rejected(body):
    assert client().post("/api/notes", json=body).status_code == 400


def test_security_headers():
    headers = client().get("/").headers
    assert headers["X-Content-Type-Options"] == "nosniff" and "Content-Security-Policy" in headers
