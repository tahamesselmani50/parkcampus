"""API de prévision de la saturation à 30 minutes."""

from contextlib import asynccontextmanager
from dataclasses import dataclass
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
import mlflow
from mlflow import MlflowClient
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, NaiveDatetime, field_validator

NOM_MODELE = "parkcampus-modele"
ALIAS = "champion"
EXEMPLE = {
    "timestamp": "2026-04-06T11:15:00",
    "places_occupees": 172,
    "jour_cours": 1,
    "evenement_prevu": 0,
}


class Releve(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [EXEMPLE]})

    timestamp: NaiveDatetime = Field(description="Date et heure locales du campus, au format ISO.")
    places_occupees: int = Field(strict=True, ge=0, le=200)
    jour_cours: int = Field(strict=True, ge=0, le=1)
    evenement_prevu: int = Field(
        strict=True, ge=0, le=1, description="Événement annoncé dans les 30 prochaines minutes."
    )

    @field_validator("timestamp", mode="before")
    @classmethod
    def verifier_format_timestamp(cls, value):
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Utilise une date et heure ISO, par exemple 2026-04-06T11:15:00.")
        return value


class VersionModele(BaseModel):
    nom: str
    version: str
    run_id: str


class EtatAPI(BaseModel):
    status: str
    modele: VersionModele
    seuil_alerte: float


class Prediction(BaseModel):
    score_saturation: float = Field(ge=0, le=1)
    seuil_alerte: float = Field(ge=0, le=1)
    alerte_saturation: bool
    horizon_minutes: int = 30
    modele: VersionModele


@dataclass(frozen=True)
class ModeleCharge:
    modele: mlflow.pyfunc.PyFuncModel
    seuil: float
    indice_classe_positive: int
    version: VersionModele


def charger_champion() -> ModeleCharge:
    dossier = os.getenv("PARKCAMPUS_MODEL_DIR")
    if dossier:
        chemin = Path(dossier).resolve()
        provenance = VersionModele.model_validate_json(
            (chemin / "parkcampus.json").read_text(encoding="utf-8")
        )
        modele = mlflow.pyfunc.load_model(str(chemin))
    else:
        uri = os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")
        mlflow.set_tracking_uri(uri)
        version = MlflowClient(tracking_uri=uri).get_model_version_by_alias(NOM_MODELE, ALIAS)
        modele = mlflow.pyfunc.load_model(f"models:/{NOM_MODELE}/{version.version}")
        provenance = VersionModele(nom=NOM_MODELE, version=str(version.version), run_id=version.run_id)
    metadata = modele.metadata.metadata or {}
    seuil = float(metadata["seuil_alerte"])
    indice = int(metadata["indice_classe_positive"])
    if not 0 <= seuil <= 1 or indice not in (0, 1):
        raise ValueError("Les métadonnées du modèle ParkCampus sont invalides.")
    return ModeleCharge(
        modele=modele,
        seuil=seuil,
        indice_classe_positive=indice,
        version=provenance,
    )


@asynccontextmanager
async def lifespan(application: FastAPI):
    application.state.champion = charger_champion()
    yield


app = FastAPI(
    title="ParkCampus",
    description="Estime le risque qu’au moins 180 places soient occupées dans 30 minutes.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health", response_model=EtatAPI)
def health(request: Request):
    champion = request.app.state.champion
    return EtatAPI(status="ok", modele=champion.version, seuil_alerte=champion.seuil)


@app.post("/predict", response_model=Prediction)
def predict(releve: Releve, request: Request):
    champion = request.app.state.champion
    instant = releve.timestamp
    variables = pd.DataFrame([{
        "places_occupees": releve.places_occupees,
        "jour_cours": releve.jour_cours,
        "evenement_prevu": releve.evenement_prevu,
        "jour_semaine": instant.weekday(),
        "minute_journee": instant.hour * 60 + instant.minute,
    }]).astype({"jour_semaine": "int32", "minute_journee": "int32"})
    scores = champion.modele.predict(variables)
    score = float(scores[0][champion.indice_classe_positive])
    if not 0 <= score <= 1:
        raise HTTPException(status_code=500, detail="Score du modèle invalide.")
    return Prediction(
        score_saturation=score,
        seuil_alerte=champion.seuil,
        alerte_saturation=score >= champion.seuil,
        modele=champion.version,
    )
