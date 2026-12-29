# Lab 11 - wydzielanie środowiska produkcyjnego od testowego

Aplikacja Flask (notatki) wdrażana na dwa odseparowane środowiska w Kubernetesie (kind).
Ten sam obraz przechodzi najpierw przez TEST, a po testach i zatwierdzeniu trafia na PROD.

| | TEST | PROD |
|---|---|---|
| Namespace | `test` | `prod` |
| Aplikacja | http://localhost:8111 | http://localhost:8112 |
| Grafana | http://localhost:3011 | http://localhost:3012 |
| Repliki | 1 | 3 |
| Baza | `notes_test` (własny serwer i dysk) | `notes_prod` (własny serwer i dysk) |
| Usługa zewnętrzna | `notify-sandbox` | `notify-live` |
| Poziom logów | DEBUG | INFO |
| Czyszczenie danych | dozwolone | zablokowane |

## Struktura
- `app/` - aplikacja, `app/config.py` wczytuje i sprawdza konfigurację środowiska
- `k8s/app/` - aplikacja i baza: `base` + nakładki `overlays/test`, `overlays/prod` (wdraża pipeline)
- `k8s/platform/` - sieć, uprawnienia, limity, monitoring (wdraża administrator)
- `k8s/external/` - atrapa zewnętrznej usługi powiadomień
- `tests/unit` - testy jednostkowe, `tests/env` - testy działającego środowiska
- `.github/workflows/` - `ci-cd.yml` (TEST -> testy -> aprobata -> PROD), `rollback.yml`

## Uruchomienie
Wymagane: Docker Desktop, kind, kubectl, PowerShell 7, Python 3.12.
```powershell
./scripts/bootstrap.ps1                                         # klaster, sekrety, sieć, monitoring
docker build -t notes-app:local .
./scripts/deploy.ps1 -Environment test -Image notes-app:local -Local
./scripts/test-env.ps1 -Environment test
./scripts/deploy.ps1 -Environment prod -Image notes-app:local -Local
./scripts/status.ps1                                            # porównanie środowisk
./scripts/verify-separation.ps1                                 # dowód separacji
./scripts/rollback.ps1 -Environment prod                        # powrót do poprzedniej wersji
```
Hasła są losowane przez `bootstrap.ps1` i istnieją tylko w klastrze. Kubeconfigi pipeline'u
(osobne konto dla każdego środowiska) są w `~/.lab11`, poza repozytorium.
