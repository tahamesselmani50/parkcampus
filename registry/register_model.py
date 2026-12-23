import argparse
import os

import mlflow
from mlflow import MlflowClient

NOM_MODELE = "parkcampus-modele"
ALIAS = "champion"
SOURCE_INITIALE = "models:/m-8e8269b1cac34da482ecf81fe25e4228"


def promouvoir(source: str, tracking_uri: str):
    mlflow.set_tracking_uri(tracking_uri)
    version = mlflow.register_model(source, NOM_MODELE)
    MlflowClient().set_registered_model_alias(NOM_MODELE, ALIAS, version.version)
    return version


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Promeut un modèle ParkCampus du Tracking vers le Registry.")
    parser.add_argument("--source", default=SOURCE_INITIALE)
    parser.add_argument("--tracking-uri", default=os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    args = parser.parse_args()

    version = promouvoir(args.source, args.tracking_uri)
    print(f"{NOM_MODELE} — version {version.version}, alias {ALIAS}")
