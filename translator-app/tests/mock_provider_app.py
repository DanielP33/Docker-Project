"""TEST ONLY: a deterministic provider double, never the default WSGI app.

Run this module only in an isolated CI/container test. It replaces the
external client before Gunicorn starts accepting requests.
"""

from types import SimpleNamespace

import httpx

import translator
from app import app


class MockTranslator:
    def __init__(self, *, raise_exception=False):
        if not raise_exception:
            raise AssertionError("The adapter must surface provider failures")

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def translate(self, text, *, src, dest):
        if text == "__provider_timeout__":
            raise httpx.ReadTimeout("PRIVATE-PROVIDER-DETAIL")
        if text == "__provider_failure__":
            raise RuntimeError("PRIVATE-PROVIDER-DETAIL")
        if text == "__provider_empty__":
            return SimpleNamespace(text=" ")
        return SimpleNamespace(text=f"MOCK {src} → {dest}: {text}")


# Deliberately use the real adapter and Flask app; only the network-facing
# client is replaced. No valid input can reach the external provider.
translator.Translator = MockTranslator
