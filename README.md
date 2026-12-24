<p align="center">
  <img src="assets/docker-lab-banner.svg" alt="Docker Project: two local container labs, a Flask translator on port 5000 and an Nginx HTTPS site on port 8443." width="100%">
</p>

# Docker Project

[![Compose integration](https://github.com/DanielP33/Docker-Project/actions/workflows/compose-integration.yml/badge.svg?branch=main&event=push)](https://github.com/DanielP33/Docker-Project/actions/workflows/compose-integration.yml)

**Two independent container services, built and run together.** My cloud-computing training labs demonstrate a modern Flask/Gunicorn web API, a separate Nginx HTTPS site, loopback-only ports, and a local development certificate kept out of the image.

### 30-second overview

- **Build:** two Dockerfiles, pinned runtime versions and one Compose file.
- **Run:** a Flask translator and a static HTTPS site on separate local ports.
- **Verify:** local HTTP, trusted development TLS, health checks and offline tests.

Choose a demo below, or launch both with the [quick start](#quick-start).

| Demo | Purpose | Local endpoint |
|---|---|---|
| [Flask translator](translator-app/) | Python web UI and JSON API, served with Gunicorn | http://localhost:5000 |
| [Nginx HTTPS](nginx%20ssl/) | Static content served over TLS with a development certificate | https://localhost:8443 |

## Architecture

```mermaid
flowchart LR
    B[Browser / curl] -->|HTTP :5000| F[Flask + Gunicorn]
    F -->|HTTPS outbound| G[Translation provider]
    B -->|HTTP :8080 / HTTPS :8443| N[Nginx]
    C[Locally generated certificate] -. read-only bind mount .-> N
```

These demos are independent. The Nginx server does not proxy the translator.

## Quick start

Requirements: Docker with the Compose v2 plugin, Git, and OpenSSL (1.1.1 or later). Run the shell commands from the repository root in Linux, macOS or WSL.

```sh
git clone https://github.com/DanielP33/Docker-Project.git
cd Docker-Project

# Create a development key and certificate before starting Nginx.
sh scripts/generate-local-certificate.sh
docker compose up --build -d
docker compose ps
```

Visit the endpoints above. The browser will warn about the self-signed certificate. This is expected in the lab; it does not establish trusted production HTTPS.

Only want the translator? Skip certificate generation and use `docker compose up --build -d translator`.

## Real application preview

<p align="center">
  <img src="assets/translator-ui.png" width="720" alt="Actual running Flask translator: text area, source and target language code fields, and Translate button.">
</p>

Captured from the real running Gunicorn container during [the Compose CI run](https://github.com/DanielP33/Docker-Project/actions/runs/51594823797). The form is shown before any translation is requested.

## Verify the lab

```sh
# Tests the local service without sending anything to the translation provider.
curl --fail http://localhost:5000/healthz

# Nginx syntax, HTTP response and TLS verification against the local cert.
docker compose exec nginx nginx -t
curl --fail http://localhost:8080/
curl --fail --cacert 'nginx ssl/ssl/nginx-selfsigned.crt' https://localhost:8443/

# Offline application tests, using a mocked provider.
docker compose run --rm --no-deps translator python -m unittest discover -s tests -v
```

An optional manual translation request (sends dummy text to the provider):

```sh
curl --fail-with-body http://localhost:5000/translate \
  -H 'Content-Type: application/json' \
  --data '{"text":"Hello","source_lang":"en","target_lang":"pt"}'
```

A successful response has a `translated_text` string. The provider may be unavailable or rate-limit requests. The app returns a JSON 502/504 instead of exposing an internal exception; its local health check does not imply the external provider is working.

## Tear down

```sh
docker compose down
```

Generated certificates remain in the ignored local directory. Remove them when they are no longer needed. No account or cloud infrastructure is required.

## Continuous integration

The [Compose integration workflow](.github/workflows/compose-integration.yml) runs for pull requests, pushes to `main`, and manual dispatch on a standard GitHub-hosted Ubuntu runner. It builds and starts the actual Compose services, executes offline translator tests, checks the rendered frontend and health endpoint, verifies Nginx over both HTTP and certificate-verified HTTPS, and tears down the containers. The [initial verified integration run](https://github.com/DanielP33/Docker-Project/actions/runs/51594823797) built and started both containers, passed all 14 offline unit tests, verified the running frontend/API and both HTTP/TLS endpoints, then removed the containers. The [extended regression run](https://github.com/DanielP33/Docker-Project/actions/runs/51604085386) also passed the deeper offline, live container and browser checks described below. See [the workflow's `main` runs](https://github.com/DanielP33/Docker-Project/actions/workflows/compose-integration.yml?query=branch%3Amain) for current default-branch results. The browser screenshot, when available, is captured from the real running frontend and attached to its workflow run. No external translation requests are sent by CI.

The extended regression suite also checks the actual published port bindings (loopback only), non-root translator process, absence of TLS secrets in the Nginx image, read-only certificate mount, rejected untrusted/mismatched TLS connections, malformed requests and body limits. A test-only Gunicorn container replaces only the async network client, so HTTP and browser success/failure/timeout/recovery paths can be exercised without sending any text to Google. A provider timeout returns 504, while a non-timeout provider failure returns 502. The local lab disables Gunicorn's optional management socket (container user has no writable home); the integration check rejects startup control-server errors.

## Design and limitations

- Both services bind to loopback only by default. This is a local learning lab, not a public production deployment.
- The translator uses an unofficial Google Translate client. Text leaves this computer for translation, so do not enter sensitive or private data. No guarantee of service availability or translation accuracy.
- Python/Nginx image patch tags and Python direct dependencies are pinned; images are not digest-locked and transitive Python dependencies are not fully locked.
- No TLS key is baked into the image or committed. OpenSSL creates a local certificate with localhost SANs; Nginx receives the files at startup.
- See [the translator notes](translator-app/readme.md) for individual builds and the original Docker Swarm exercise, and [the Nginx notes](nginx%20ssl/readme.md) for standalone TLS details.

## Skills demonstrated

Dockerfiles · Docker Compose · Python/Flask · WSGI · Nginx · HTTPS/TLS · health checks · API validation · mocked tests · Docker Swarm concepts
