#!/usr/bin/env python3
"""Exercise the actual production Compose services without contacting Google."""

import http.client
import json
import ssl
import subprocess
from pathlib import Path


def request(port, method, path, body=None, headers=None, context=None, host="localhost"):
    if context is None:
        conn = http.client.HTTPConnection(host, port, timeout=5)
    else:
        conn = http.client.HTTPSConnection(host, port, timeout=5, context=context)
    try:
        conn.request(method, path, body=body, headers=headers or {})
        response = conn.getresponse()
        return response.status, response.getheader("Content-Type"), response.read()
    finally:
        conn.close()


def assert_status(port, method, path, expected, *, body=None, headers=None, context=None):
    status, content_type, data = request(port, method, path, body, headers, context)
    assert status == expected, (method, path, status, expected, data[:300])
    return content_type, data


def compose(*args):
    return subprocess.check_output(["docker", "compose", *args], text=True).strip()


def verify_port_bindings(service, expected):
    container = compose("ps", "-q", service)
    ports = json.loads(subprocess.check_output(
        ["docker", "inspect", "--format", "{{json .NetworkSettings.Ports}}", container],
        text=True,
    ))
    for container_port, host_port in expected.items():
        assert ports.get(container_port) == [{"HostIp": "127.0.0.1", "HostPort": host_port}], ports


def main():
    # Live Compose container identity, published port and filesystem checks.
    verify_port_bindings("translator", {"5000/tcp": "5000"})
    verify_port_bindings("nginx", {"80/tcp": "8080", "443/tcp": "8443"})
    uid = compose("exec", "-T", "translator", "id", "-u")
    assert int(uid) != 0, "Translator is running as root"
    nginx_image = compose("images", "-q", "nginx")
    subprocess.run(
        [
            "docker", "run", "--rm", "--entrypoint", "sh", nginx_image, "-ec",
            "test ! -e /etc/nginx/ssl/nginx-selfsigned.key && "
            "test ! -e /etc/nginx/ssl/nginx-selfsigned.crt",
        ],
        check=True,
    )
    nginx_container = compose("ps", "-q", "nginx")
    mounts = json.loads(subprocess.check_output(
        ["docker", "inspect", "--format", "{{json .Mounts}}", nginx_container],
        text=True,
    ))
    assert any(m["Destination"] == "/etc/nginx/ssl" and not m["RW"] for m in mounts)
    print("Port bindings, non-root translator, read-only TLS mount and key-free image verified")

    # Actual default application; invalid inputs cannot invoke the provider.
    content_type, index = assert_status(5000, "GET", "/", 200)
    assert content_type.startswith("text/html")
    assert b"translation-form" in index and b"Translator Web App" in index
    _, css = assert_status(5000, "GET", "/static/styles.css", 200)
    assert b"font-family" in css
    _, health = assert_status(5000, "GET", "/healthz", 200)
    assert json.loads(health) == {"status": "ok"}
    assert_status(5000, "GET", "/missing-route", 404)
    assert_status(5000, "GET", "/translate", 405)

    for body, content_type, expected in [
        (b'{"text":""}', "application/json", 400),
        (b'{"text":null}', "application/json", 400),
        (b'[]', "application/json", 400),
        (b'{"text":', "application/json", 400),
        (b'{"text":"Hi","target_lang":"auto"}', "application/json", 400),
        (b'{"text":"Hi","source_lang":42}', "application/json", 400),
        (b'{"text":"' + b"x" * 5001 + b'"}', "application/json", 400),
        (b'{"text":"' + b"x" * 70000 + b'"}', "application/json", 413),
        (b"text=Hi", "application/x-www-form-urlencoded", 415),
    ]:
        response_type, data = assert_status(
            5000, "POST", "/translate", expected, body=body,
            headers={"Content-Type": content_type},
        )
        assert response_type.startswith("application/json")
        assert "error" in json.loads(data) and "translated_text" not in json.loads(data)
    _, health = assert_status(5000, "GET", "/healthz", 200)
    assert json.loads(health) == {"status": "ok"}
    assert "Control server error" not in compose("logs", "--no-color", "translator"), "Gunicorn logged a control server startup error"
    print("Live translator index, stylesheet, health, route/method errors, nine invalid payloads and clean Gunicorn startup verified")

    # Actual Nginx server, verifying both trusted and rejected TLS connections.
    _, page = assert_status(8080, "GET", "/", 200)
    assert b"Welcome to Daniel's Nginx" in page
    assert_status(8080, "GET", "/missing-route", 404)
    assert_status(8080, "GET", "/.htaccess", 403)
    cert = str(Path("nginx ssl/ssl/nginx-selfsigned.crt"))
    trusted = ssl.create_default_context(cafile=cert)
    _, tls_page = assert_status(8443, "GET", "/", 200, context=trusted)
    assert page == tls_page
    try:
        request(8443, "GET", "/", context=ssl.create_default_context())
    except ssl.SSLCertVerificationError:
        pass
    else:
        raise AssertionError("Untrusted self-signed certificate was accepted")
    # Use the same trusted certificate with a mismatched TLS hostname, while
    # connecting to loopback directly; no DNS lookup or external request.
    import socket
    with socket.create_connection(("127.0.0.1", 8443), timeout=5) as conn:
        try:
            tls = trusted.wrap_socket(conn, server_hostname="not-localhost.invalid")
        except ssl.SSLCertVerificationError:
            pass
        else:
            tls.close()
            raise AssertionError("Certificate with a mismatched hostname was accepted")
    print("Nginx HTTP/HTTPS, 404/403 and rejection of untrusted/mismatched TLS verified")


if __name__ == "__main__":
    main()
