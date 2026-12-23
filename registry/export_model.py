"""Exporte la version champion et sa provenance pour l'image autonome."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import mlflow
from mlflow import MlflowClient

from registry.register_model import ALIAS, NOM_MODELE


def exporter(destination: Path, tracking_uri: str) -> None:
    if destination.exists():
        raise FileExistsError(f"{destination} existe déjà. Choisis un dossier de sortie absent.")
    mlflow.set_tracking_uri(tracking_uri)
    version = MlflowClient().get_model_version_by_alias(NOM_MODELE, ALIAS)
    uri = f"models:/{NOM_MODELE}/{version.version}"
    provenance = {"nom": NOM_MODELE, "version": str(version.version), "run_id": version.run_id}

    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as staging:
        modele = Path(mlflow.artifacts.download_artifacts(artifact_uri=uri, dst_path=staging))
        (modele / "parkcampus.json").write_text(json.dumps(provenance), encoding="utf-8")
        modele.rename(destination)
    print(f"{uri} exporté vers {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=Path("api/model"))
    parser.add_argument("--tracking-uri", default=os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    args = parser.parse_args()
    exporter(args.destination, args.tracking_uri)
