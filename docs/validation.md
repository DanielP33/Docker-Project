# Developer validation

Run local commands from the repository root.

## Continuous integration

The [Compose integration workflow](../.github/workflows/compose-integration.yml) runs for pull requests, pushes to `main`, and manual dispatch on a standard GitHub-hosted Ubuntu runner. It builds and starts the actual Compose services, executes offline translator tests, checks the rendered frontend and health endpoint, verifies Nginx over both HTTP and certificate-verified HTTPS, and tears down the containers. The [initial verified integration run](https://github.com/DanielP33/Docker-Project/actions/runs/51594823797) built and started both containers, passed all 14 offline unit tests, verified the running frontend/API and both HTTP/TLS endpoints, then removed the containers. The [extended regression run](https://github.com/DanielP33/Docker-Project/actions/runs/51604085386) also passed the deeper offline, live container and browser checks described below. See [the workflow's `main` runs](https://github.com/DanielP33/Docker-Project/actions/workflows/compose-integration.yml?query=branch%3Amain) for current default-branch results. The browser screenshot, when available, is captured from the real running frontend and attached to its workflow run. No external translation requests are sent by CI.

The extended regression suite also checks the actual published port bindings (loopback only), non-root translator process, absence of TLS secrets in the Nginx image, read-only certificate mount, rejected untrusted/mismatched TLS connections, malformed requests and body limits. A test-only Gunicorn container replaces only the async network client, so HTTP and browser success/failure/timeout/recovery paths can be exercised without sending any text to Google. A provider timeout returns 504, while a non-timeout provider failure returns 502. The local lab disables Gunicorn's optional management socket (container user has no writable home); the integration check rejects startup control-server errors.

## Local development tests

```sh
docker compose run --rm --no-deps translator python -m unittest discover -s tests -v
```
