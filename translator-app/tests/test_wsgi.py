"""Socket-level regression tests via Gunicorn with a test-only provider."""

import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import unittest


class LiveMockedWSGITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_dir = Path(__file__).resolve().parent
        env = os.environ.copy()
        env["PYTHONPATH"] = str(test_dir.parent)
        # Request an unused port dynamically inside the disposable test container.
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cls.port = sock.getsockname()[1]
        cls.process = subprocess.Popen(
            [
                sys.executable, "-m", "gunicorn",
                "--chdir", str(test_dir),
                "--bind", f"127.0.0.1:{cls.port}",
                "--workers", "1",
                "--timeout", "20",
                "--no-control-socket",
                "mock_provider_app:app",
            ],
            env=env,
        )
        cls.addClassCleanup(cls.stop_process)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if cls.process.poll() is not None:
                raise RuntimeError(f"Mock Gunicorn exited with status {cls.process.returncode}")
            try:
                status, _, data = cls.request("GET", "/healthz")
                if status == 200 and json.loads(data) == {"status": "ok"}:
                    return
            except OSError:
                pass
            time.sleep(0.15)
        raise RuntimeError("Mock Gunicorn failed to become healthy")

    @classmethod
    def stop_process(cls):
        if cls.process.poll() is None:
            cls.process.terminate()
            try:
                cls.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.process.kill()
                cls.process.wait(timeout=5)

    @classmethod
    def request(cls, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", cls.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, response.getheader("Content-Type"), response.read()
        finally:
            conn.close()

    def post_json(self, payload):
        return self.request(
            "POST", "/translate", json.dumps(payload).encode(),
            {"Content-Type": "application/json"},
        )

    def assert_json(self, payload, expected_status):
        status, content_type, data = self.post_json(payload)
        self.assertEqual(status, expected_status, data[:300])
        self.assertTrue(content_type.startswith("application/json"))
        return json.loads(data)

    def test_real_index_and_health(self):
        status, content_type, data = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertTrue(content_type.startswith("text/html"))
        self.assertIn(b"Translator Web App", data)
        self.assertIn(b"translation-form", data)
        self.assertEqual(self.request("GET", "/healthz")[0], 200)

    def test_normalizes_codes_and_preserves_unicode(self):
        data = self.assert_json(
            {"text": "Olá, 🌊", "source_lang": " PT ", "target_lang": " EN "}, 200
        )
        self.assertEqual(data, {"translated_text": "MOCK pt → en: Olá, 🌊"})

    def test_defaults_and_boundary_length(self):
        data = self.assert_json({"text": "x" * 5000}, 200)
        self.assertEqual(data["translated_text"], "MOCK auto → en: " + "x" * 5000)
        self.assert_json({"text": "x" * 5001}, 400)

    def test_schema_language_and_payload_errors(self):
        invalid = [
            None, True, 17, "text", [], {},
            {"text": None}, {"text": False}, {"text": []},
            {"text": " \n\t "},
            {"text": "Hi", "source_lang": 3},
            {"text": "Hi", "target_lang": []},
            {"text": "Hi", "source_lang": "not-a-language"},
            {"text": "Hi", "target_lang": "auto"},
            {"text": "Hi", "target_lang": ""},
        ]
        for payload in invalid:
            with self.subTest(payload=repr(payload)):
                data = self.assert_json(payload, 400)
                self.assertIn("error", data)
                self.assertNotIn("translated_text", data)

    def test_malformed_wrong_content_type_and_oversized_body(self):
        cases = [
            (b'{"text":', {"Content-Type": "application/json"}, 400),
            (b'text=Hi', {"Content-Type": "application/x-www-form-urlencoded"}, 415),
            (b"{}", {}, 415),
            (b'{"text":"' + b"x" * 70000 + b'"}', {"Content-Type": "application/json"}, 413),
        ]
        for body, headers, expected in cases:
            with self.subTest(status=expected):
                status, content_type, data = self.request("POST", "/translate", body, headers)
                self.assertEqual(status, expected, data[:200])
                self.assertTrue(content_type.startswith("application/json"))

    def test_provider_errors_never_expose_details_and_recovery(self):
        for text, expected in [
            ("__provider_empty__", 502),
            ("__provider_failure__", 502),
            ("__provider_timeout__", 504),
        ]:
            with self.subTest(text=text):
                data = self.assert_json({"text": text}, expected)
                self.assertIn("error", data)
                self.assertNotIn("PRIVATE-PROVIDER-DETAIL", json.dumps(data))
                self.assertNotIn("translated_text", data)
        self.assertEqual(
            self.assert_json({"text": "recovered"}, 200),
            {"translated_text": "MOCK auto → en: recovered"},
        )

    def test_unknown_routes_and_methods(self):
        self.assertEqual(self.request("GET", "/missing-route")[0], 404)
        self.assertEqual(self.request("GET", "/translate")[0], 405)
        self.assertEqual(self.request("POST", "/healthz")[0], 405)


if __name__ == "__main__":
    unittest.main()
