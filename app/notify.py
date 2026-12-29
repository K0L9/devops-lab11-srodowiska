"""
Klient zewnętrznej usługi powiadomień.

Adres i klucz są inne w każdym środowisku: TEST używa piaskownicy (sandbox),
która niczego nie wysyła, a PROD prawdziwego endpointu (live).
"""
import logging

import requests

log = logging.getLogger("app.notify")


class Notifier:
    def __init__(self, cfg: dict):
        self.url = cfg["NOTIFY_URL"]
        self.api_key = cfg["NOTIFY_API_KEY"]

    def send(self, message: str) -> str:
        """Zwraca tryb usługi (sandbox/live) albo 'failed'. Awaria usługi nie blokuje zapisu notatki."""
        try:
            resp = requests.post(f"{self.url}/send", json={"message": message},
                                 headers={"X-Api-Key": self.api_key}, timeout=3)
            resp.raise_for_status()
            return resp.json()["mode"]
        except (requests.RequestException, KeyError, ValueError) as exc:
            log.error("Powiadomienie nie zostało wysłane: %s", exc)
            return "failed"
