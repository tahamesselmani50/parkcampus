"""Génère huit semaines d'occupation simulée pour ParkCampus."""

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

CAPACITE = 200
SEUIL_SATURATION = 180
GRAINE = 42
DEBUT = datetime(2026, 4, 6)
NB_SEMAINES = 8
PAS = timedelta(minutes=15)
HORIZON = timedelta(minutes=30)
DECALAGE_CIBLE = HORIZON // PAS
NB_RELEVES = timedelta(weeks=NB_SEMAINES) // PAS
CSV_PATH = Path(__file__).with_name("parking.csv")
COLONNES = (
    "timestamp",
    "places_occupees",
    "jour_cours",
    "evenement_prevu",
    "sature_dans_30min",
)


def flux_moyens(heure: int, jour_cours: bool) -> tuple[int, int]:
    """Donne le nombre moyen d'arrivées et de départs par quart d'heure."""
    if not jour_cours:
        return (2, 2) if 9 <= heure < 17 else (0, 1)
    if 7 <= heure < 8:
        return 6, 1
    if 8 <= heure < 10:
        return 18, 2
    if 10 <= heure < 12:
        return 6, 2
    if 12 <= heure < 14:
        return 3, 6
    if 14 <= heure < 16:
        return 6, 4
    if 16 <= heure < 19:
        return 2, 15
    return 0, 3


def simuler_releves() -> list[dict]:
    rng = random.Random(GRAINE)
    releves = []
    occupation = 0
    # Un événement par semaine, en alternant mardi matin et jeudi après-midi.
    evenements = [
        DEBUT + timedelta(weeks=semaine, days=1, hours=10)
        if semaine % 2 == 0
        else DEBUT + timedelta(weeks=semaine, days=3, hours=14)
        for semaine in range(NB_SEMAINES)
    ]

    for index in range(NB_RELEVES):
        instant = DEBUT + index * PAS
        jour_cours = instant.weekday() < 5
        evenement_prevu = any(instant < date <= instant + HORIZON for date in evenements)
        arrivees_moyennes, departs_moyens = flux_moyens(instant.hour, jour_cours)
        arrivees = max(0, round(rng.gauss(arrivees_moyennes, 2)))
        departs = max(0, round(rng.gauss(departs_moyens, 2)))
        if evenement_prevu:
            arrivees += rng.randint(8, 14)
        occupation = max(0, min(CAPACITE, occupation + arrivees - departs))
        releves.append({
            "timestamp": instant.isoformat(timespec="minutes"),
            "places_occupees": occupation,
            "jour_cours": int(jour_cours),
            "evenement_prevu": int(evenement_prevu),
        })

    return releves


def exporter_csv(releves: list[dict], destination: Path) -> int:
    nombre_lignes = len(releves) - DECALAGE_CIBLE
    with destination.open("w", encoding="utf-8", newline="") as fichier:
        writer = csv.DictWriter(fichier, fieldnames=COLONNES, lineterminator="\n")
        writer.writeheader()
        for index in range(nombre_lignes):
            occupation_future = releves[index + DECALAGE_CIBLE]["places_occupees"]
            cible = int(occupation_future >= SEUIL_SATURATION)
            writer.writerow({**releves[index], "sature_dans_30min": cible})
    return nombre_lignes


if __name__ == "__main__":
    releves = simuler_releves()
    nombre_lignes = exporter_csv(releves, CSV_PATH)
    print(f"{len(releves)} relevés simulés, {nombre_lignes} lignes exportées dans {CSV_PATH}")
