# Docker et Docker Compose

## Démarrer ParkCampus

Depuis la racine du dépôt, avec Docker Desktop en mode conteneurs Linux :

```powershell
docker compose -f docker/docker-compose.yml up -d --build
```

Compose attend que MLflow soit disponible. Le service ponctuel `bootstrap` entraîne les essais et enregistre le champion si le Registry est neuf. L’API démarre lorsque cette étape se termine avec le code 0. Les runs, les modèles et les versions sont conservés dans le volume `parkcampus_mlflow-state`.

- [MLflow en conteneur](http://127.0.0.1:8502)
- [Swagger en conteneur](http://127.0.0.1:8802/docs)
- [Santé et version du modèle](http://127.0.0.1:8802/health)

Les ports hôte peuvent être modifiés avec `PARKCAMPUS_MLFLOW_PORT` et `PARKCAMPUS_API_PORT`.

```powershell
docker compose -f docker/docker-compose.yml ps -a
docker compose -f docker/docker-compose.yml logs bootstrap

$releve = @{
    timestamp = '2026-04-06T11:15:00'
    places_occupees = 199
    jour_cours = 1
    evenement_prevu = 0
} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8802/predict -Method Post -ContentType 'application/json' -Body $releve
```

Pour arrêter les conteneurs tout en conservant le volume MLflow, exécuter `docker compose -f docker/docker-compose.yml down`.

## Construire une image autonome

Le script d’export récupère la version pointée par l’alias `champion` et conserve son seuil, sa version et son run MLflow. Par défaut, il vise le serveur MLflow local sur le port 5000. Pour exporter depuis Compose, utiliser le port 8502. Le dossier `api/model` est généré et exclu de Git. S’il contient déjà le modèle à embarquer, passer directement à la construction de l’image.

```powershell
..venvScriptspython.exe -m registry.export_model --tracking-uri http://127.0.0.1:8502
docker build -f docker/Dockerfile -t parkcampus-api:1.0 .
docker run --rm --name parkcampus-autonome -p 127.0.0.1:8803:8000 parkcampus-api:1.0
```

L’image autonome embarque le modèle exporté. Elle sert la même API sur [Swagger, port 8803](http://127.0.0.1:8803/docs) et peut fonctionner sans connexion à MLflow.
