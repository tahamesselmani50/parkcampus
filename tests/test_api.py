import numpy as np
import pytest
from fastapi.testclient import TestClient

from api import app as module


class ModeleDeTest:
    def predict(self, variables):
        assert list(variables.columns) == [
            "places_occupees", "jour_cours", "evenement_prevu", "jour_semaine", "minute_journee"
        ]
        assert variables.loc[0, "jour_semaine"] == 0
        assert variables.loc[0, "minute_journee"] == 675
        assert variables["jour_semaine"].dtype == np.dtype("int32")
        assert variables["minute_journee"].dtype == np.dtype("int32")
        score = variables.loc[0, "places_occupees"] / 200
        return np.array([[1 - score, score]])


@pytest.fixture
def client(monkeypatch):
    champion = module.ModeleCharge(
        modele=ModeleDeTest(),
        seuil=0.85,
        indice_classe_positive=1,
        version=module.VersionModele(nom=module.NOM_MODELE, version="1", run_id="test"),
    )
    monkeypatch.setattr(module, "charger_champion", lambda: champion)
    with TestClient(module.app) as session:
        yield session


def test_health_expose_la_version(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["modele"]["version"] == "1"


@pytest.mark.parametrize(("occupation", "alerte"), [(169, False), (170, True), (180, True)])
def test_predict_applique_le_seuil_du_champion(client, occupation, alerte):
    response = client.post("/predict", json={**module.EXEMPLE, "places_occupees": occupation})
    assert response.status_code == 200
    prediction = response.json()
    assert prediction["score_saturation"] == occupation / 200
    assert prediction["seuil_alerte"] == 0.85
    assert prediction["alerte_saturation"] is alerte
    assert prediction["horizon_minutes"] == 30
    assert prediction["modele"] == client.get("/health").json()["modele"]


@pytest.mark.parametrize("modification", [
    {"places_occupees": -1},
    {"places_occupees": 201},
    {"places_occupees": "172"},
    {"jour_cours": 2},
    {"evenement_prevu": -1},
    {"timestamp": "date invalide"},
    {"timestamp": "2026-04-06T11:15:00+01:00"},
    {"timestamp": 1775470500},
    {"champ_inconnu": 1},
])
def test_predict_rejette_une_entree_invalide(client, modification):
    response = client.post("/predict", json={**module.EXEMPLE, **modification})
    assert response.status_code == 422


def test_predict_rejette_une_entree_incomplete(client):
    exemple = {cle: valeur for cle, valeur in module.EXEMPLE.items() if cle != "places_occupees"}
    assert client.post("/predict", json=exemple).status_code == 422
