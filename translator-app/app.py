"""Local translator demonstration and JSON API."""

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from translator import (
    TranslationTimeout,
    TranslationUnavailable,
    supported_language,
    translate_text,
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
MAX_TEXT_LENGTH = 5000


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/healthz")
def health():
    return jsonify(status="ok")


@app.errorhandler(RequestEntityTooLarge)
def too_large(_error):
    return jsonify(error="Request body is too large."), 413


@app.post("/translate")
def translate():
    if not request.is_json:
        return jsonify(error="Content-Type must be application/json."), 415

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Expected a JSON object."), 400

    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        return jsonify(error="Text to translate is required."), 400
    if len(text) > MAX_TEXT_LENGTH:
        return jsonify(error=f"Text must not exceed {MAX_TEXT_LENGTH} characters."), 400

    source = data.get("source_lang", "auto")
    target = data.get("target_lang", "en")
    if not isinstance(source, str) or not isinstance(target, str):
        return jsonify(error="Language codes must be strings."), 400
    source = source.strip().lower()
    target = target.strip().lower()
    if not supported_language(source, allow_auto=True):
        return jsonify(error="Unsupported source language."), 400
    if not supported_language(target):
        return jsonify(error="Unsupported target language."), 400

    try:
        result = translate_text(text, source, target)
    except TranslationTimeout:
        return jsonify(error="Translation provider timed out. Try again later."), 504
    except TranslationUnavailable:
        return jsonify(error="Translation provider unavailable. Try again later."), 502

    return jsonify(translated_text=result)


if __name__ == "__main__":
    # Local development only. Docker uses Gunicorn.
    app.run(host="127.0.0.1")
