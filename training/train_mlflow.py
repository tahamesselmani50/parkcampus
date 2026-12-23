"""Rejoue les essais ParkCampus et enregistre leurs résultats dans MLflow."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
from uuid import uuid4

import mlflow
import mlflow.sklearn
from mlflow.models import infer_signature
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_recall_curve
from sklearn.metrics import precision_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

DATASET = Path(__file__).resolve().parents[1] / "data" / "parking.csv"
EXPERIENCE = "parkcampus-saturation"
REFERENCE = "Règle : occupation >= 180"
SEUIL_OCCUPATION = 180
CIBLE = "sature_dans_30min"
VARIABLES = [
    "places_occupees",
    "jour_cours",
    "evenement_prevu",
    "jour_semaine",
    "minute_journee",
]


def preparer_lots(dataset: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(dataset, parse_dates=["timestamp"]).sort_values("timestamp")
    if df.empty or not df["timestamp"].diff().dropna().eq(pd.Timedelta(minutes=15)).all():
        raise ValueError("Le CSV doit contenir un relevé continu tous les quarts d'heure.")
    df["jour_semaine"] = df["timestamp"].dt.dayofweek
    df["minute_journee"] = df["timestamp"].dt.hour * 60 + df["timestamp"].dt.minute
    debut = df["timestamp"].min()
    debut_validation = debut + pd.Timedelta(weeks=4)
    debut_test = debut + pd.Timedelta(weeks=6)
    moment_cible = df["timestamp"] + pd.Timedelta(minutes=30)

    train = df.loc[moment_cible < debut_validation]
    validation = df.loc[(df["timestamp"] >= debut_validation) & (moment_cible < debut_test)]
    test = df.loc[df["timestamp"] >= debut_test]
    return train, validation, test


def choisir_seuil(cible: pd.Series, scores: np.ndarray) -> float:
    precisions, rappels, seuils = precision_recall_curve(cible, scores)
    precisions, rappels = precisions[:-1], rappels[:-1]
    sommes = precisions + rappels
    f1 = np.divide(2 * precisions * rappels, sommes, out=np.zeros_like(sommes), where=sommes > 0)
    # En cas d'égalité, le premier seuil est le plus bas.
    return float(seuils[np.argmax(f1)])


def mesurer(cible: pd.Series, predictions, lot: str) -> dict[str, float]:
    vn, fp, fn, vp = confusion_matrix(cible, predictions, labels=[0, 1]).ravel()
    return {
        f"{lot}_precision": float(precision_score(cible, predictions, zero_division=0)),
        f"{lot}_rappel": float(recall_score(cible, predictions, zero_division=0)),
        f"{lot}_f1": float(f1_score(cible, predictions, zero_division=0)),
        f"{lot}_vrais_negatifs": int(vn),
        f"{lot}_fausses_alertes": int(fp),
        f"{lot}_saturations_ratees": int(fn),
        f"{lot}_saturations_detectees": int(vp),
    }


def entrainer(dataset: Path, tracking_uri: str) -> dict:
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(EXPERIENCE)
    train, validation, test = preparer_lots(dataset)
    if set(train[CIBLE]) != {0, 1} or set(validation[CIBLE]) != {0, 1}:
        raise ValueError("Les lots d'entraînement et de validation doivent contenir les deux classes.")
    batch = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8]
    params_communs = {
        "sha256_csv": sha256(dataset.read_bytes()).hexdigest(),
        "horizon_minutes": 30,
        "semaine_debut_validation": 5,
        "semaine_debut_test": 7,
        "n_train": len(train),
        "n_validation": len(validation),
        "n_test": len(test),
    }
    logistic = LogisticRegression(class_weight="balanced", max_iter=1000)
    foret = RandomForestClassifier(
        n_estimators=100, max_depth=8, min_samples_leaf=10,
        class_weight="balanced", random_state=42,
    )
    candidats = {
        REFERENCE: (None, {}, ()),
        "Régression logistique": (
            make_pipeline(StandardScaler(), logistic), logistic.get_params(), (),
        ),
        "Forêt aléatoire": (foret, foret.get_params(), ("sklearn.tree._tree.Tree",)),
    }
    essais = []
    for nom, (modele, params_modele, types_skops) in candidats.items():
        with mlflow.start_run(run_name=nom, tags={"lot": batch}) as run:
            mlflow.log_params(params_communs)
            mlflow.log_params(params_modele)
            model_uri = None
            if modele is None:
                seuil, unite = SEUIL_OCCUPATION, "places"
                predictions = validation["places_occupees"].ge(seuil)
            else:
                modele.fit(train[VARIABLES], train[CIBLE])
                scores = modele.predict_proba(validation[VARIABLES])[:, 1]
                seuil, unite = choisir_seuil(validation[CIBLE], scores), "score"
                predictions = scores >= seuil
                exemple = train[VARIABLES].head(3)
                enregistrement = mlflow.sklearn.log_model(
                    modele,
                    name="modele",
                    serialization_format="skops",
                    skops_trusted_types=list(types_skops),
                    pyfunc_predict_fn="predict_proba",
                    input_example=exemple,
                    signature=infer_signature(exemple, modele.predict_proba(exemple)),
                    metadata={"seuil_alerte": seuil, "indice_classe_positive": 1},
                )
                model_uri = enregistrement.model_uri
            mlflow.log_params({"seuil_alerte": seuil, "unite_seuil": unite})
            mesures = mesurer(validation[CIBLE], predictions, "val")
            mlflow.log_metrics(mesures)
            essais.append({
                "essai": nom, "seuil": seuil, "unite": unite,
                "run_id": run.info.run_id, "model_uri": model_uri, **mesures,
            })

    essais.sort(key=lambda e: (-e["val_f1"], -e["val_rappel"], -e["val_precision"], e["essai"]))
    champion = essais[0]
    modele = candidats[champion["essai"]][0]
    if modele is None:
        predictions_test = test["places_occupees"].ge(champion["seuil"])
    else:
        predictions_test = modele.predict_proba(test[VARIABLES])[:, 1] >= champion["seuil"]
    resultats_test = mesurer(test[CIBLE], predictions_test, "test")
    rapport = {
        "lot": batch, "experimentation": params_communs, "essais": essais,
        "champion": champion["essai"], "test": resultats_test,
    }
    with mlflow.start_run(run_id=champion["run_id"]):
        mlflow.log_metrics(resultats_test)
        mlflow.set_tag("selection", "champion_du_lot")
        mlflow.log_dict(rapport, "evaluation/rapport.json")
    return rapport


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATASET)
    parser.add_argument("--tracking-uri", default=os.getenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000"))
    args = parser.parse_args()

    rapport = entrainer(args.data, args.tracking_uri)
    print(f"Lot MLflow : {rapport['lot']}")
    for essai in rapport["essais"]:
        print(f"{essai['essai']:26s} F1 = {essai['val_f1']:.4f}  "
              f"seuil = {essai['seuil']:.4f} ({essai['unite']})  run = {essai['run_id']}")
    print(f"Champion : {rapport['champion']}  |  F1 test = {rapport['test']['test_f1']:.4f}")
