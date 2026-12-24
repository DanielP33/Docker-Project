# Nginx HTTPS lab

A static Nginx site with HTTP and HTTPS listeners, demonstrating container image configuration and TLS. The root Compose file binds HTTP to `127.0.0.1:8080` and HTTPS to `127.0.0.1:8443`. This is a local demo, not a production certificate-authority setup.

From the repository root:

```sh
sh scripts/generate-local-certificate.sh
docker compose up --build -d nginx
docker compose exec nginx nginx -t
curl --fail http://localhost:8080/
curl --fail --cacert 'nginx ssl/ssl/nginx-selfsigned.crt' https://localhost:8443/
docker compose down
```

Instead of embedding a private key in an image, the script creates a self-signed key and certificate on the host and Compose mounts that directory read-only into `/etc/nginx/ssl`. Both files are excluded from Git and the Nginx build context. The generated certificate is valid for 30 days and contains localhost/127.0.0.1 SANs. The script refuses to overwrite an existing certificate or key.

For a standalone build, run these commands from the repository root after generating the certificate:

```sh
docker build -t daniel-nginx-lab 'nginx ssl'
docker run --rm -p 127.0.0.1:8080:80 -p 127.0.0.1:8443:443 \
  --mount "type=bind,source=$(pwd)/nginx ssl/ssl,target=/etc/nginx/ssl,readonly" \
  daniel-nginx-lab
```

The HTTP listener serves the same static page independently; it is intentionally retained to demonstrate port mapping. Do not copy this development configuration directly to a public service. Use a valid hostname, trusted certificate issuance/renewal and appropriate network controls for real deployments.
