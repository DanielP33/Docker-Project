# Translator web app

The container runs a Flask web UI and JSON endpoint via Gunicorn as a non-root user. The translator calls an external provider through [googletrans](https://pypi.org/project/googletrans/4.0.2/), an unofficial client that can fail or change behavior. Use dummy data only; the translated text leaves the local machine.

## Run locally

From the repository root, `docker compose up --build -d translator`, then open http://localhost:5000.

Standalone equivalent (from this directory):

```sh
docker build -t translator-web-app:local .
docker run --rm -p 127.0.0.1:5000:5000 translator-web-app:local
```

For direct Python development and tests (from this directory):

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python app.py
```

## API

- `GET /healthz`: local application health; no external request.
- `POST /translate`: accepts JSON fields `text`, `source_lang` (defaults to auto), and `target_lang` (defaults to en). Maximum text length is 5,000 characters; use provider language codes.
- Invalid input returns JSON 400/413/415; a failed provider call returns 502/504.

## Original Docker Swarm exercise (optional)

The original project explored publishing a translator image to Docker Hub and deploying multiple replicas. This exercise is retained for learning; it is not required for local Compose usage.

On a **disposable** Swarm lab manager, first choose a registry you control and build/publish your image (replace `REGISTRY/translator-web-app:lab` with your own tag). Workers must have access to that image. Then initialize, join workers (if applicable), and deploy:

```sh
# On the lab manager:
docker swarm init
docker swarm join-token worker
docker service create --name translator-web-app --replicas 3 REGISTRY/translator-web-app:lab
docker service ls

# Clean up the demo service:
docker service rm translator-web-app
```

Keep the network private, and do not publish the demo's unauthenticated API to the public internet. The join token is intended only for your Swarm workers; don't commit it. The original Docker Hub image may predate this refresh, so build from source for the current variant.
