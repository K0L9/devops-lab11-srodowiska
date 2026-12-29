"""Stały ruch na PROD (10 żądań/s) podczas wdrożenia: python scripts/availability.py [sekundy]"""
import collections
import sys
import time

import requests

seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 60
results = collections.Counter()
end = time.time() + seconds
while time.time() < end:
    start = time.time()
    try:
        # nowe połączenie za każdym razem, żeby ruch trafiał do różnych podów
        resp = requests.get("http://127.0.0.1:8112/api/notes", timeout=3)
        results[f"HTTP {resp.status_code}"] += 1
    except requests.RequestException:
        results["brak odpowiedzi"] += 1
    time.sleep(max(0, 0.1 - (time.time() - start)))
print(f"Żądań do PROD: {sum(results.values())}, wyniki: {dict(results)}")
