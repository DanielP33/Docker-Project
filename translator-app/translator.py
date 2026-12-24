"""Adapter around the unofficial asynchronous translation client."""

import asyncio

import httpx

from googletrans import LANGUAGES, Translator


class TranslationUnavailable(Exception):
    """The provider did not return a usable translation."""


class TranslationTimeout(TranslationUnavailable):
    """The provider did not complete within the request deadline."""


def supported_language(code, *, allow_auto=False):
    return code in LANGUAGES or (allow_auto and code == "auto")


async def _translate(text, source_language, target_language):
    async with Translator(raise_exception=True) as client:
        result = await client.translate(
            text, src=source_language, dest=target_language
        )
        if not isinstance(result.text, str) or not result.text.strip():
            raise TranslationUnavailable("Empty provider response")
        return result.text


async def _translate_with_deadline(text, source_language, target_language):
    return await asyncio.wait_for(
        _translate(text, source_language, target_language), timeout=12
    )


def translate_text(text, source_language="auto", target_language="en"):
    """Translate a single string from the synchronous WSGI request handler."""
    try:
        return asyncio.run(
            _translate_with_deadline(text, source_language, target_language)
        )
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise TranslationTimeout("Translation timed out") from exc
    except TranslationUnavailable:
        raise
    except Exception as exc:
        # Keep external client failures behind the adapter boundary.
        raise TranslationUnavailable("Translation provider unavailable") from exc
