import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from googletrans import Translator

from translator import TranslationTimeout, TranslationUnavailable, translate_text


class AdapterTests(unittest.TestCase):
    def test_installed_client_constructs_and_closes_without_request(self):
        async def open_and_close():
            async with Translator(raise_exception=True):
                pass
        asyncio.run(open_and_close())

    @patch("translator.Translator")
    def test_async_client_and_cleanup(self, constructor):
        client = constructor.return_value.__aenter__.return_value
        client.translate = AsyncMock(return_value=SimpleNamespace(text="Ola"))
        self.assertEqual(translate_text("Hi", "en", "pt"), "Ola")
        constructor.assert_called_once_with(raise_exception=True)
        client.translate.assert_awaited_once_with("Hi", src="en", dest="pt")
        constructor.return_value.__aexit__.assert_awaited_once()

    @patch("translator.Translator")
    def test_empty_provider_result(self, constructor):
        client = constructor.return_value.__aenter__.return_value
        client.translate = AsyncMock(return_value=SimpleNamespace(text=" "))
        with self.assertRaises(TranslationUnavailable):
            translate_text("Hi")

    @patch("translator.Translator")
    def test_client_failure(self, constructor):
        client = constructor.return_value.__aenter__.return_value
        client.translate = AsyncMock(side_effect=RuntimeError("remote error"))
        with self.assertRaises(TranslationUnavailable):
            translate_text("Hi")

    @patch("translator.Translator")
    def test_native_httpx_timeout_maps_to_translation_timeout(self, constructor):
        client = constructor.return_value.__aenter__.return_value
        client.translate = AsyncMock(side_effect=httpx.ReadTimeout("upstream private detail"))
        with self.assertRaises(TranslationTimeout):
            translate_text("Hi")
        constructor.return_value.__aexit__.assert_awaited_once()

    @patch("translator._translate_with_deadline", side_effect=TimeoutError)
    def test_timeout(self, _translate):
        with self.assertRaises(TranslationTimeout):
            translate_text("Hi")


if __name__ == "__main__":
    unittest.main()
