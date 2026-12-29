"""
Konfiguracja zależna od środowiska.

Kod jest identyczny na TEST i PROD, różnią się tylko zmienne środowiskowe.
W Kubernetesie pochodzą one z ConfigMap (jawne) i Secret (hasła, klucze).
Brak wymaganej zmiennej przerywa start: lepiej nie wystartować niż działać
na domyślnych wartościach z niewłaściwego środowiska.
"""
import os

ENVIRONMENTS = ("test", "production")

REQUIRED = ["APP_ENV", "DB_HOST", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD",
            "NOTIFY_URL", "NOTIFY_API_KEY"]

# Wartości, których endpoint /config nigdy nie pokazuje
SECRET_KEYS = ["POSTGRES_PASSWORD", "NOTIFY_API_KEY"]


class ConfigError(RuntimeError):
    """Błędna lub niepełna konfiguracja środowiska."""


def load_config(env=os.environ) -> dict:
    missing = [key for key in REQUIRED if not env.get(key)]
    if missing:
        raise ConfigError(f"Brak zmiennych środowiskowych: {', '.join(missing)}")
    if env["APP_ENV"] not in ENVIRONMENTS:
        raise ConfigError(f"Nieznane środowisko APP_ENV={env['APP_ENV']}, dozwolone: {ENVIRONMENTS}")

    cfg = {key: env[key] for key in REQUIRED}
    cfg["DB_PORT"] = env.get("DB_PORT", "5432")
    cfg["LOG_LEVEL"] = env.get("LOG_LEVEL", "INFO").upper()
    # Czyszczenie danych to funkcja tylko dla testów, domyślnie wyłączona
    cfg["ALLOW_DATA_RESET"] = env.get("ALLOW_DATA_RESET", "false").lower() == "true"
    if cfg["ALLOW_DATA_RESET"] and cfg["APP_ENV"] == "production":
        raise ConfigError("ALLOW_DATA_RESET=true jest zabronione na produkcji")
    # Wersja jest wbudowana w obraz, nie w konfigurację środowiska
    cfg["APP_VERSION"] = env.get("APP_VERSION", "local")
    cfg["GIT_SHA"] = env.get("GIT_SHA", "local")[:7]
    return cfg
