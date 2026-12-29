"""
Testy działającego środowiska (po wdrożeniu).

  TEST: wszystkie testy, także te, które zapisują i czyszczą dane,
  PROD: tylko `pytest -m smoke`, czyli testy bez zapisu.

Zmienne: BASE_URL, EXPECTED_ENV (test/production), EXPECTED_VERSION (opcjonalnie).
"""
import os

import pytest
import requests

URL = os.environ["BASE_URL"]
ENV = os.environ["EXPECTED_ENV"]
EXPECTED = {
    "test": {"db": "notes_test", "notify": "sandbox", "reset": True},
    "production": {"db": "notes_prod", "notify": "live", "reset": False},
}[ENV]


def call(method, path, **kwargs):
    return requests.request(method, URL + path, timeout=10, **kwargs)


# ---------- smoke: tylko odczyt ----------
@pytest.mark.smoke
def test_health_and_version():
    body = call("GET", "/health").json()
    assert body["status"] == "ok" and body["app_env"] == ENV
    if os.getenv("EXPECTED_VERSION"):
        assert body["version"] == os.environ["EXPECTED_VERSION"]


@pytest.mark.smoke
def test_configuration_of_this_environment():
    cfg = call("GET", "/config").json()["configmap"]
    assert cfg["POSTGRES_DB"] == EXPECTED["db"]
    assert EXPECTED["notify"] in cfg["NOTIFY_URL"]
    assert cfg["ALLOW_DATA_RESET"] is EXPECTED["reset"]


@pytest.mark.smoke
def test_reading_notes():
    resp = call("GET", "/api/notes")
    assert resp.status_code == 200 and isinstance(resp.json(), list)
    assert call("GET", "/").status_code == 200


# ---------- pełne testy: zapisują dane, więc tylko na TEST ----------
@pytest.fixture
def clean_data():
    if ENV != "test":
        pytest.fail("Testy zapisujące dane wolno uruchamiać tylko na TEST")
    assert call("POST", "/api/test/reset").status_code == 200
    yield
    call("POST", "/api/test/reset")          # test sprząta po sobie


def test_create_read_delete(clean_data):
    note = call("POST", "/api/notes", json={"text": "test automatyczny", "author": "CI"}).json()
    assert note["author"] == "CI"
    assert note["notification"] == "sandbox"          # endpoint piaskownicy, nie live
    assert [n["id"] for n in call("GET", "/api/notes").json()] == [note["id"]]
    assert call("DELETE", f"/api/notes/{note['id']}").status_code == 204
    assert call("GET", "/api/notes").json() == []


def test_validation(clean_data):
    assert call("POST", "/api/notes", json={}).status_code == 400
    assert call("DELETE", "/api/notes/999999").status_code == 404


def test_sql_injection_is_only_text(clean_data):
    text = "'); DROP TABLE notes; --"
    assert call("POST", "/api/notes", json={"text": text}).status_code == 201
    assert call("GET", "/api/notes").json()[0]["text"] == text
