import unittest
from unittest.mock import patch

from app import app
from translator import TranslationTimeout, TranslationUnavailable


class TranslatorAppTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    @patch("app.translate_text")
    def test_health_is_local(self, translator):
        response = self.client.get("/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"status": "ok"})
        translator.assert_not_called()

    def test_index_renders(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Translator Web App", response.data)

    @patch("app.translate_text", return_value="Ola")
    def test_valid_translation(self, translator):
        response = self.client.post(
            "/translate",
            json={"text": "Hi", "source_lang": " EN ", "target_lang": "PT"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"translated_text": "Ola"})
        translator.assert_called_once_with("Hi", "en", "pt")

    @patch("app.translate_text", return_value="hello")
    def test_default_languages(self, translator):
        response = self.client.post("/translate", json={"text": "bonjour"})
        self.assertEqual(response.status_code, 200)
        translator.assert_called_once_with("bonjour", "auto", "en")

    @patch("app.translate_text")
    def test_invalid_inputs(self, translator):
        for body in [
            [],
            {},
            {"text": "   "},
            {"text": 4},
            {"text": "x" * 5001},
            {"text": "Hi", "source_lang": []},
            {"text": "Hi", "target_lang": "auto"},
            {"text": "Hi", "source_lang": "not-a-language"},
        ]:
            with self.subTest(body=repr(body)[:70]):
                self.assertEqual(self.client.post("/translate", json=body).status_code, 400)
        translator.assert_not_called()

    def test_non_json_and_malformed_json(self):
        self.assertEqual(self.client.post("/translate", data="x").status_code, 415)
        self.assertEqual(
            self.client.post("/translate", data="{", content_type="application/json").status_code,
            400,
        )

    def test_large_request(self):
        response = self.client.post(
            "/translate",
            data='{"text":"' + "x" * 70000 + '"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 413)

    @patch("app.translate_text", side_effect=TranslationUnavailable("private detail"))
    def test_provider_failure(self, _translator):
        response = self.client.post("/translate", json={"text": "Hi"})
        self.assertEqual(response.status_code, 502)
        self.assertNotIn(b"private detail", response.data)

    @patch("app.translate_text", side_effect=TranslationTimeout("private detail"))
    def test_provider_timeout(self, _translator):
        response = self.client.post("/translate", json={"text": "Hi"})
        self.assertEqual(response.status_code, 504)
        self.assertNotIn(b"private detail", response.data)


if __name__ == "__main__":
    unittest.main()
