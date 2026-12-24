#!/usr/bin/env python3
"""Browser regression against an isolated mock-provider Gunicorn container.

Uses the GitHub-hosted runner's preinstalled ChromeDriver and standard
WebDriver HTTP protocol; no extra packages or real translation requests.
"""

import http.client
import json
import os
from pathlib import Path
import subprocess
import shutil
import time


def http_json(port, method, path, body=None, timeout=15):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        headers = {"Content-Type": "application/json"} if body is not None else {}
        conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        response = conn.getresponse()
        payload = json.loads(response.read())
        if response.status >= 400:
            raise AssertionError(f"WebDriver {method} {path}: {response.status}: {payload}")
        return payload
    finally:
        conn.close()


def wait_until(predicate, timeout=12):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if result := predicate():
                return result
        except (OSError, AssertionError, ValueError):
            pass
        time.sleep(0.15)
    raise AssertionError("Browser or service did not reach expected state before timeout")


def main():
    port = 9515
    log = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "docker-translator-chromedriver.log"
    with log.open("w") as stream:
        driver = subprocess.Popen(
            ["chromedriver", f"--port={port}", "--allowed-ips=127.0.0.1", "--verbose"],
            stdout=stream, stderr=subprocess.STDOUT,
        )
        session_id = None
        try:
            wait_until(lambda: http_json(port, "GET", "/status")["value"]["ready"])
            wait_until(lambda: http_json(5001, "GET", "/healthz")["status"] == "ok")
            session = http_json(port, "POST", "/session", {
                "capabilities": {
                    "alwaysMatch": {
                        "browserName": "chrome",
                        "pageLoadStrategy": "none",
                        "timeouts": {"implicit": 0, "pageLoad": 10000, "script": 10000},
                        "goog:chromeOptions": {
                            "binary": shutil.which("google-chrome") or shutil.which("chromium"),
                            "args": [
                                "--headless=new", "--no-sandbox", "--disable-dev-shm-usage",
                                "--remote-debugging-pipe",
                                "--disable-background-networking", "--no-first-run",
                                "--window-size=1280,900",
                            ]
                        },
                    }
                }
            }, timeout=75)
            session_id = session["value"]["sessionId"]
            print("ChromeDriver session started", flush=True)
            prefix = f"/session/{session_id}"

            def command(method, path, body=None):
                return http_json(port, method, prefix + path, body)["value"]

            def element(selector):
                return command("POST", "/element", {"using": "css selector", "value": selector})[
                    "element-6066-11e4-a52e-4f735466cecf"
                ]

            def text(selector):
                return command("GET", f"/element/{element(selector)}/text")

            def fill(selector, value):
                path = f"/element/{element(selector)}"
                command("POST", path + "/clear", {})
                command("POST", path + "/value", {"text": value})

            def submit():
                command("POST", f"/element/{element('button[type=submit]')}/click", {})

            def enabled():
                return command("GET", f"/element/{element('button[type=submit]')}/enabled")

            command("POST", "/url", {"url": "http://127.0.0.1:5001/"})
            wait_until(lambda: text("h1") == "Translator Web App", timeout=20)
            print("Real mocked-service frontend rendered", flush=True)
            fill("#source-lang", "en")
            fill("#target-lang", "pt")
            fill("#text", "Hello from browser")
            submit()
            wait_until(lambda: text("#translated-text") == "MOCK en → pt: Hello from browser" and enabled())
            assert text("#translation-error") == ""
            print("Browser successful translation path passed", flush=True)

            for input_text, message in [
                ("__provider_failure__", "Translation provider unavailable."),
                ("__provider_timeout__", "Translation provider timed out."),
            ]:
                fill("#text", input_text)
                submit()
                wait_until(lambda: message in text("#translation-error") and enabled())
                assert text("#translated-text") == ""
                assert "PRIVATE-PROVIDER-DETAIL" not in text("#translation-error")

            fill("#text", "validate language")
            fill("#target-lang", "auto")
            submit()
            wait_until(lambda: "Unsupported target language." in text("#translation-error") and enabled())
            assert text("#translated-text") == ""

            fill("#target-lang", "fr")
            fill("#text", "recovered")
            submit()
            wait_until(lambda: text("#translated-text") == "MOCK en → fr: recovered" and enabled())
            assert text("#translation-error") == ""
            print("Real browser: success, 502, 504, input validation, error clearing and recovery passed (mock provider)")
        finally:
            if session_id is not None:
                try:
                    http_json(port, "DELETE", f"/session/{session_id}")
                except (OSError, AssertionError):
                    pass
            driver.terminate()
            try:
                driver.wait(timeout=5)
            except subprocess.TimeoutExpired:
                driver.kill()
                driver.wait(timeout=5)


if __name__ == "__main__":
    main()
