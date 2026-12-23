"""Initialise un Registry Compose vide à partir du CSV versionné."""

import os

from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from registry.register_model import ALIAS, NOM_MODELE, promouvoir
from training.train_mlflow import DATASET, entrainer


def initialiser(tracking_uri: str) -> None:
    client = MlflowClient(tracking_uri=tracking_uri)
    try:
        champion = client.get_model_version_by_alias(NOM_MODELE, ALIAS)
    except MlflowException as error:
        if error.error_code != "RESOURCE_DOES_NOT_EXIST":
            raise
    else:
        print(f"Champion existant : {NOM_MODELE}/{champion.version}")
        return

    rapport = entrainer(DATASET, tracking_uri)
    gagnant = rapport["essais"][0]
    if gagnant["model_uri"] is None:
        raise RuntimeError("La règle de référence a gagné la comparaison. Aucun modèle à déployer.")
    version = promouvoir(gagnant["model_uri"], tracking_uri)
    print(f"{NOM_MODELE}/{version.version} enregistré sous @{ALIAS}")


if __name__ == "__main__":
    initialiser(os.environ["MLFLOW_TRACKING_URI"])
