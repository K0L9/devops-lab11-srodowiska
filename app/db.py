"""Obsługa bazy PostgreSQL (psycopg 3). Każde środowisko ma własny serwer bazy."""
import logging
import time

import psycopg

log = logging.getLogger("app.db")


class WrongEnvironmentError(RuntimeError):
    """Baza należy do innego środowiska niż aplikacja."""


class Database:
    def __init__(self, cfg: dict):
        self.app_env = cfg["APP_ENV"]
        self.params = {
            "host": cfg["DB_HOST"], "port": cfg["DB_PORT"], "dbname": cfg["POSTGRES_DB"],
            "user": cfg["POSTGRES_USER"], "password": cfg["POSTGRES_PASSWORD"], "connect_timeout": 3,
        }

    def connect(self) -> psycopg.Connection:
        return psycopg.connect(**self.params)

    def is_connected(self) -> bool:
        try:
            with self.connect() as conn:
                conn.execute("SELECT 1")
            return True
        except psycopg.Error as exc:
            log.warning("Brak połączenia z bazą: %s", exc)
            return False

    def init(self, retries: int = 15, delay: float = 2.0) -> None:
        """Czeka na bazę, tworzy tabele i sprawdza, czy baza należy do tego środowiska."""
        for attempt in range(1, retries + 1):
            try:
                with self.connect() as conn:
                    # kilka podów startuje naraz -> blokada, żeby tabele tworzył tylko jeden
                    conn.execute("SELECT pg_advisory_xact_lock(11)")
                    conn.execute(
                        "CREATE TABLE IF NOT EXISTS notes (id SERIAL PRIMARY KEY, text TEXT NOT NULL,"
                        " created_at TIMESTAMPTZ NOT NULL DEFAULT now())"
                    )
                    # migracja 1.1.0: kolumna z wartością domyślną, więc wersja 1.0.0 nadal działa po rollbacku
                    conn.execute("ALTER TABLE notes ADD COLUMN IF NOT EXISTS author TEXT NOT NULL DEFAULT 'anonim'")
                    conn.execute(
                        "CREATE TABLE IF NOT EXISTS environment (only_row BOOLEAN PRIMARY KEY DEFAULT true"
                        " CHECK (only_row), name TEXT NOT NULL)"
                    )
                    # pierwszy start "podpisuje" bazę nazwą środowiska
                    conn.execute("INSERT INTO environment (name) VALUES (%s) ON CONFLICT DO NOTHING",
                                 (self.app_env,))
                    owner = conn.execute("SELECT name FROM environment").fetchone()[0]
                self.check_owner(owner)
                log.info("Baza gotowa, należy do środowiska: %s", owner)
                return
            except psycopg.Error as exc:
                log.warning("Próba %d/%d, baza niedostępna: %s", attempt, retries, exc)
                time.sleep(delay)
        raise RuntimeError("Baza niedostępna, aplikacja nie wystartuje")

    def check_owner(self, owner: str) -> None:
        """Ostatnia linia obrony: aplikacja TEST podpięta do bazy PROD (lub odwrotnie) nie wystartuje."""
        if owner != self.app_env:
            raise WrongEnvironmentError(f"Baza należy do '{owner}', a aplikacja działa jako '{self.app_env}'")

    @staticmethod
    def _to_dict(row) -> dict:
        return {"id": row[0], "text": row[1], "created_at": row[2].isoformat(), "author": row[3]}

    def add(self, text: str, author: str) -> dict:
        with self.connect() as conn:
            row = conn.execute("INSERT INTO notes (text, author) VALUES (%s, %s)"
                               " RETURNING id, text, created_at, author", (text, author)).fetchone()
        return self._to_dict(row)

    def list(self) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute("SELECT id, text, created_at, author FROM notes ORDER BY id").fetchall()
        return [self._to_dict(r) for r in rows]

    def count(self) -> int:
        with self.connect() as conn:
            return conn.execute("SELECT count(*) FROM notes").fetchone()[0]

    def delete(self, note_id: int) -> bool:
        with self.connect() as conn:
            return conn.execute("DELETE FROM notes WHERE id = %s", (note_id,)).rowcount == 1

    def reset(self) -> int:
        """Usuwa wszystkie notatki (tylko TEST)."""
        with self.connect() as conn:
            return conn.execute("DELETE FROM notes").rowcount
