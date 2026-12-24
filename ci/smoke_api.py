"""Vérifie l'image autonome de l'API depuis son conteneur."""

import json
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8000"
EXEMPLE = {
    "timestamp": "2026-04-06T11:15:00",
    "places_occupees": 199,
    "jour_cours": 1,
    "evenement_prevu": 0,
}


def attendre_api() -> dict:
    deadline = monotonic() + 60
    while True:
        try:
            with urlopen(f"{BASE}/health", timeout=3) as response:
                return json.load(response)
        except (URLError, OSError):
            if monotonic() >= deadline:
                raise
            sleep(1)


def predire(data: dict):
    request = Request(
        f"{BASE}/predict",
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    return urlopen(request, timeout=5)


if __name__ == "__main__":
    health = attendre_api()
    assert health["status"] == "ok"
    with predire(EXEMPLE) as response:
        prediction = json.load(response)
    assert prediction["modele"] == health["modele"]
    assert prediction["horizon_minutes"] == 30
    assert 0 <= prediction["score_saturation"] <= 1
    assert prediction["alerte_saturation"] == (
        prediction["score_saturation"] >= health["seuil_alerte"]
    )
    try:
        with predire({**EXEMPLE, "places_occupees": 201}):
            raise AssertionError("Une occupation hors limites doit être rejetée.")
    except HTTPError as error:
        assert error.code == 422
    print(json.dumps({"health": health, "prediction": prediction, "entrée_invalide": 422}))
