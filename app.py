"""Available Eggs: a tiny web app that captures egg availability from farms.

Run it:   python app.py        then open http://127.0.0.1:8000

Request flow:  browser/curl -> Flask route (below) -> validation.py -> storage.py -> SQLite file
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from pathlib import Path

try:
    from flask import Flask, Response, g, jsonify, redirect, render_template, request, url_for
    from waitress import create_server
    from werkzeug.exceptions import HTTPException
except ModuleNotFoundError as missing:  # friendlier than a traceback on a fresh machine
    sys.exit(f"Missing package '{missing.name}'. Install dependencies first:\n"
             f"    python -m pip install -r requirements.txt")

from export import entries_to_csv
from storage import EntryStore
from validation import client_rules, validate_entry

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "eggs.db"

log = logging.getLogger("eggs")


def create_app(db_path: str | Path | None = None) -> Flask:
    """Application factory: tests pass their own temporary database path."""
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # a form submission is tiny; reject huge bodies
    # Keep fields in form order in JSON responses and in the rules embedded in the page
    # (both Flask and Jinja's |tojson sort keys alphabetically by default).
    app.json.sort_keys = False
    app.jinja_env.policies["json.dumps_kwargs"] = {"sort_keys": False}

    store = EntryStore(db_path or os.environ.get("EGGS_DB_PATH") or DEFAULT_DB_PATH)
    app.extensions["entry_store"] = store

    # ---- Cross-cutting: request logging + security headers -----------------

    @app.before_request
    def start_timer() -> None:
        g.started = time.perf_counter()

    @app.after_request
    def log_and_harden(response: Response) -> Response:
        elapsed_ms = (time.perf_counter() - g.get("started", time.perf_counter())) * 1000
        log.info("%s %s %s %.1fms", request.method, request.path, response.status_code, elapsed_ms)

        # Only load scripts/styles/images from this server: blocks injected scripts.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    # ---- Routes --------------------------------------------------------------

    @app.get("/")
    def index():
        return render_template("index.html", rules=client_rules())

    @app.post("/submit")
    def submit():
        # Accept JSON (what the page sends) and classic form posts (curl -d / no-JS).
        if request.is_json:
            data = request.get_json(silent=True)
            if not isinstance(data, dict):
                return jsonify(error="The request body must be a JSON object."), 400
        else:
            data = request.form

        entry, errors = validate_entry(data)
        if errors:
            return jsonify(message="Please fix the highlighted fields.", errors=errors), 400

        saved = store.add(entry)
        log.info("Saved entry %s (%s)", saved["id"], saved["farm_name"])
        return jsonify(id=saved["id"]), 201  # 201 Created: a new record now exists

    @app.get("/entries")
    def entries():
        return jsonify(store.all())

    # The brief names both /exportcsv and /export.csv, so both work.
    @app.get("/exportcsv")
    @app.get("/export.csv")
    def export_csv():
        return Response(
            entries_to_csv(store.all()),
            mimetype="text/csv",
            headers={"Content-Disposition": 'attachment; filename="export.csv"'},
        )

    @app.get("/healthz")
    def healthz():
        # Checks the database too, so "healthy" means "can actually serve requests".
        if store.is_healthy():
            return Response("OK", mimetype="text/plain")
        return Response("Database unavailable", status=503, mimetype="text/plain")

    @app.get("/favicon.ico")
    def favicon():
        return redirect(url_for("static", filename="favicon.svg"), code=301)

    # ---- Errors: always JSON with a readable message, never a stack trace ----

    @app.errorhandler(HTTPException)
    def http_error(error: HTTPException):
        messages = {
            404: "Not found. Try /, /entries, /export.csv or /healthz.",
            405: "That HTTP method isn't allowed on this URL.",
            413: "That request is too large.",
        }
        return jsonify(error=messages.get(error.code, error.description)), error.code

    @app.errorhandler(Exception)
    def unexpected_error(error: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.path)
        return jsonify(error="Something went wrong on our side. Please try again."), 500

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Available Eggs web app.")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    # 8000, not Flask's usual 5000: macOS uses port 5000 for AirPlay Receiver.
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-5s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    app = create_app()

    # Waitress: a production-grade, pure-Python server that works the same on
    # Windows, macOS and Linux (Flask's built-in server is for development only).
    try:
        server = create_server(app, host=args.host, port=args.port, threads=4)
    except OSError as error:
        log.error("Can't start on port %s (%s). Is something else using it?", args.port, error.strerror)
        log.error("Try another port:  python app.py --port %s", args.port + 1)
        sys.exit(1)

    shown_host = "localhost" if args.host in ("0.0.0.0", "::") else args.host
    log.info("Available Eggs is running -> open http://%s:%s", shown_host, args.port)
    log.info("Saving data to %s", app.extensions["entry_store"].db_path)
    log.info("Press Ctrl+C to stop.")
    try:
        server.run()
    except KeyboardInterrupt:
        log.info("Stopped.")


if __name__ == "__main__":
    main()
