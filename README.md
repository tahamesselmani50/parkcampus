# ParkCampus

**Prévision de la saturation d’un parking universitaire à 30 minutes**

Projet MLOps de l’École Polytechnique de Sousse, année 2026–2027.

**Binôme** · Taha Messelmani et Mohamed Rayen Boumiza

## Problème

Quand un parking approche de sa capacité maximale, une alerte à l’avance peut aider le campus à orienter les conducteurs vers un autre parking. ParkCampus estimera la probabilité qu’au moins **180 des 200 places** soient occupées dans 30 minutes.

## Données et évaluation

- **Données prévues** · Huit semaines simulées, avec un relevé toutes les 15 minutes. Le générateur modélisera les entrées et sorties selon les jours de cours, les horaires et les événements annoncés.
- **Entrées** · Occupation actuelle, horaire, jour de la semaine, présence de cours et événement prévu.
- **Cible** · `1` si l’occupation atteint au moins 180 places à l’instant `t + 30 min`, `0` sinon.
- **Comparaison** · Une référence qui prolonge l’état actuel, une régression logistique et une forêt aléatoire. Le F1 de la classe saturée servira à comparer les essais. Le rappel et la matrice de confusion feront apparaître les saturations manquées et les fausses alertes.
- **Découpage** · Semaines 1 à 4 pour l’entraînement, semaines 5 et 6 pour la sélection et semaines 7 et 8 pour le test final. La semaine 6 seule compte deux saturations. Les lignes dont la cible franchit une frontière entre lots sont retirées.

Les résultats mesureront la performance sur le scénario simulé. Une évaluation sur des relevés réels serait nécessaire avant un usage sur le campus.

## Architecture cible

```mermaid
flowchart LR
    A[Relevés simulés] --> B[Entraînement scikit-learn]
    B --> C[Suivi MLflow]
    C --> D[Model Registry]
    D --> E[API FastAPI]
    E --> F[Image Docker validée]
    G[Push GitHub] --> H[GitHub Actions et Jenkins]
    H -. Tests et construction .-> F
    F --> I[Publication GHCR]
    I --> J[Kubernetes]
```

## Feuille de route

| Étape | Livrable attendu | Vérification |
|---|---|---|
| Modèle | `data/`, `notebooks/` | CSV reproductible et comparaison des essais |
| Suivi | `training/` | Paramètres, métriques et modèles consultables dans MLflow |
| Registry et API | `registry/`, `api/`, `tests/` | Alias `champion`, routes `/health` et `/predict`, tests pytest |
| Conteneurs | `docker/` | API et MLflow démarrent ensemble avec Docker Compose |
| CI/CD | `.github/workflows/ci.yml`, `Jenkinsfile` | Tests et construction automatiques, publication sur GHCR depuis `develop`, webhook Jenkins |
| Bonus Kubernetes | `k8s/` | Deux réplicas et vérification du service pendant la mise à jour |

## Organisation du binôme

| Membre | Répartition proposée |
|---|---|
| Taha Messelmani | Génération des données, entraînement et suivi MLflow |
| Mohamed Rayen Boumiza | API, tests et Docker Compose |

Le binôme prévoit de réaliser ensemble l’intégration continue, le déploiement et la soutenance. Chacun travaille sur une branche `projet-*` avec sa propre identité Git. Les changements relus sont fusionnés dans `develop` et les commits suivent le format `Projet : …`.
