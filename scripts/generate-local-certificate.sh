#!/bin/sh
# Generate a small self-signed TLS certificate for the local Nginx lab.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
DIR="$ROOT/nginx ssl/ssl"
CRT="$DIR/nginx-selfsigned.crt"
KEY="$DIR/nginx-selfsigned.key"

command -v openssl >/dev/null 2>&1 || {
    echo 'OpenSSL is required.' >&2
    exit 1
}
if [ -e "$CRT" ] || [ -e "$KEY" ]; then
    echo "Certificate or key already exists in $DIR; remove the pair yourself before regenerating." >&2
    exit 1
fi
umask 077
mkdir -p "$DIR"
openssl req -x509 -nodes -newkey rsa:2048 -sha256 -days 30 \
    -keyout "$KEY" -out "$CRT" -subj '/CN=localhost' \
    -addext 'subjectAltName=DNS:localhost,IP:127.0.0.1'
chmod 600 "$KEY"
printf 'Local certificate generated at %s\n' "$CRT"
