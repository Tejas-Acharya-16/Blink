"""Run:  python app.py   then open http://127.0.0.1:8000"""
import logging
import os
import threading
import webbrowser
from pathlib import Path

from flask import Flask, Response, request

import payments
import reader as ai
from api import Api, to_bytes

HERE = Path(__file__).parent


def load_env(path=HERE / ".env"):
    """KEY=value lines from .env, without overriding real environment variables."""
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, eq, value = line.partition("=")
            if eq and value.strip() and not key.strip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip('"'))


def create_app(data_dir="data", gateway=None, reader=None, reviewer_key=None, limit_rupees=500):
    api = Api(data_dir, gateway or payments.from_env(), reader or ai.from_env(), reviewer_key, limit_rupees)
    app = Flask(__name__, static_folder=str(HERE / "static"), static_url_path="")
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
    app.extensions["api"] = api

    @app.get("/")
    def page():
        return app.send_static_file("index.html")

    @app.route("/api/<path:path>", methods=["GET", "POST"])
    def call(path):
        status, body, kind = api.handle(request.method, path, request.args, request.headers.get("X-Reviewer-Key", ""),
                                        request.form, {k: f.read() for k, f in request.files.items()})
        return Response(to_bytes(body), status, content_type=kind, headers={"Cache-Control": "no-store"})

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    load_env()
    port = int(os.getenv("PORT", "8000"))
    application = create_app()
    api = application.extensions["api"]
    print(f"\n  Open          http://127.0.0.1:{port}\n  Reviewer key  {api.key}")
    print(f"  Payments      {api.gateway.mode}\n  AI            {api.reader.mode}\n")
    if os.getenv("BLINK_OPEN"):
        threading.Timer(1.5, webbrowser.open, [f"http://127.0.0.1:{port}"]).start()
    application.run(host="127.0.0.1", port=port)
