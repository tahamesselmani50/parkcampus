pipeline {
    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 25, unit: 'MINUTES')
    }

    environment {
        CI_CONTAINER = "parkcampus-ci-${BUILD_TAG}"
        CI_IMAGE = "parkcampus-ci:${BUILD_TAG}"
        API_IMAGE = "parkcampus-api:${BUILD_TAG}"
        GHCR_IMAGE = 'ghcr.io/tahamesselmani50/parkcampus'
    }

    stages {
        stage('Récupérer le dépôt') {
            steps {
                deleteDir()
                script {
                    checkout scm
                    env.PARKCAMPUS_GIT_SHA = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                }
            }
        }
        stage('Préparer les dépendances') {
            steps {
                sh '''
                    docker build --target ci-env -f docker/Dockerfile -t "$CI_IMAGE" .
                    docker run -d --name "$CI_CONTAINER" "$CI_IMAGE" sleep infinity
                '''
            }
        }
        stage('Entraîner et exporter le champion') {
            steps {
                sh 'docker exec "$CI_CONTAINER" sh ci/prepare_model.sh'
            }
        }
        stage('Tester l’API') {
            steps {
                sh '''
                    docker exec "$CI_CONTAINER" python -m pytest -q
                    docker cp "$CI_CONTAINER:/app/api/model" api/model
                '''
            }
        }
        stage('Construire et tester le conteneur') {
            steps {
                sh '''
                    docker build --platform linux/amd64 --provenance=false -f docker/Dockerfile \
                        --label "org.opencontainers.image.source=https://github.com/tahamesselmani50/parkcampus" \
                        --label "org.opencontainers.image.revision=$PARKCAMPUS_GIT_SHA" -t "$API_IMAGE" .
                    container_id=$(docker run -d --network none "$API_IMAGE")
                    trap 'result=$?; if [ "$result" -ne 0 ]; then docker logs "$container_id" || true; fi; docker rm -f "$container_id" >/dev/null || true' EXIT
                    docker exec -i "$container_id" python - < ci/smoke_api.py
                '''
            }
        }
        stage('Publier sur GHCR') {
            when { branch 'develop' }
            steps {
                withCredentials([usernamePassword(credentialsId: 'parkcampus-ghcr',
                    usernameVariable: 'GHCR_USER', passwordVariable: 'GHCR_TOKEN')]) {
                    sh '''
                        set +x
                        DOCKER_CONFIG=$(mktemp -d)
                        export DOCKER_CONFIG
                        trap 'docker logout ghcr.io >/dev/null 2>&1 || true; rmdir "$DOCKER_CONFIG" 2>/dev/null || true' EXIT
                        printf '%s' "$GHCR_TOKEN" | docker login ghcr.io --username "$GHCR_USER" --password-stdin
                        tag="$GHCR_IMAGE:jenkins-$PARKCAMPUS_GIT_SHA"
                        docker tag "$API_IMAGE" "$tag"
                        docker push "$tag"
                    '''
                }
            }
        }
    }

    post {
        always {
            sh 'docker rm -f "$CI_CONTAINER" >/dev/null 2>&1 || true'
        }
    }
}
