# 🥚 Available Eggs

[![CI](https://github.com/edisol1/available_eggs/actions/workflows/ci.yml/badge.svg)](https://github.com/edisol1/available_eggs/actions/workflows/ci.yml)

A tiny web app where farms report the eggs they have available. One accessible form, server-side
validation with friendly messages, a live grid of all entries, JSON and CSV export, and SQLite
storage, so data survives restarts.

**Stack:** Python 3.10+ · Flask · SQLite (built into Python) · Waitress · vanilla HTML/CSS/JS (no build step) · pytest

![Entries grid](docs/screenshots/entries-grid.png)

---

## Quick start

You need **Python 3.10 or newer** (`python3 --version`). Nothing else: SQLite ships with Python.

**Get the code**

```bash
git clone https://github.com/edisol1/available_eggs.git
cd available_eggs
```

**macOS / Linux: one command**

```bash
make run
```

The first run creates a virtual environment in `.venv/` and installs the dependencies; later runs just start the app.
Then open **http://127.0.0.1:8000**.

**Any OS, including Windows, without `make`**

```bash
python -m pip install -r requirements.txt
python app.py
```

(On Windows use `py` in place of `python` if that's how Python is installed. A virtual environment is
recommended but optional: `python -m venv .venv`, then `.venv\Scripts\activate` on Windows or
`source .venv/bin/activate` on macOS/Linux.)

**Docker (optional)**

```bash
docker compose up --build
```

**Handy extras**

| Want to… | Run |
|---|---|
| Add 5 realistic sample entries | `make seed` or `python seed.py` |
| Use another port (if 8000 is busy) | `python app.py --port 8001` |
| Run the tests | `make test` or `python -m pip install -r requirements-dev.txt` then `python -m pytest -v` |
| Start over with an empty database | stop the app, delete `data/eggs.db` |

## Using the app

1. Fill in the form and press **Save entry**.
2. Problems are listed at the top (each one links to its field) and shown next to the field itself.
   Nothing is sent to the server until the form is valid.
3. On success you'll see the new entry's id, the form clears, and the entry appears (highlighted) at the top of the **Entries** grid.
4. **Download CSV** downloads `export.csv`, **View JSON** opens `/entries`, and the filter box searches the grid.

![Validation errors](docs/screenshots/validation-errors.png)

## Endpoints

| Method | Path | What it does | Success | Errors |
|---|---|---|---|---|
| `GET` | `/` | Renders the form and the entries grid | `200` HTML | |
| `POST` | `/submit` | Validates and saves one entry. Accepts JSON **or** form-encoded bodies | `201` `{"id": "<uuid>"}` | `400` `{"message": …, "errors": {field: message}}` |
| `GET` | `/entries` | All entries as a JSON array (oldest first) | `200` JSON | |
| `GET` | `/export.csv` | All entries as a CSV download (`export.csv`) | `200` `text/csv` | |
| `GET` | `/exportcsv` | Same as `/export.csv` (the brief uses both spellings) | `200` `text/csv` | |
| `GET` | `/healthz` | Liveness check that also confirms the database is reachable | `200` `OK` | `503` if the DB is unavailable |

Unknown paths return `404` JSON, and wrong methods (e.g. `GET /submit`) return `405` JSON. Unexpected errors return
`500` with a generic message: stack traces are logged, never sent to the client.

### Try it with curl

```bash
curl -i http://127.0.0.1:8000/healthz
```

```bash
curl -i -X POST http://127.0.0.1:8000/submit \
  -H "Content-Type: application/json" \
  -d '{"farm_name":"Sunny Acres Farm","contact_name":"Maria Lopez","location":"94952",
       "egg_type":"PastureRaised","size":"Large","grade":"AA","pack":"12ct_carton",
       "quantity_value":120,"quantity_unit":"dozen","price_per_dozen":4.75}'
```

```bash
curl -i -X POST http://127.0.0.1:8000/submit -d farm_name=Test -d quantity_value=abc
```

```bash
curl http://127.0.0.1:8000/entries
```

```bash
curl -OJ http://127.0.0.1:8000/export.csv
```

Example `400` response:

```json
{
  "message": "Please fix the highlighted fields.",
  "errors": {
    "contact_name": "Enter the name of a contact person.",
    "location": "Enter a ZIP code or city.",
    "quantity_value": "Quantity must be a number, like 120 or 12.5."
  }
}
```

## Data model and validation

All rules live in [`validation.py`](validation.py) (`FIELDS`). The server, the HTML template and the browser all read them from there.

| Field | Required | Rule |
|---|---|---|
| `farm_name`, `contact_name` | ✅ | text, max 120 chars |
| `phone` | | optional; 7–15 digits, `+ ( ) - .` and spaces allowed |
| `email` | | optional; must look like `name@domain.tld` |
| `location` | ✅ | a ZIP (`94103` or `94103-1234`) **or** a city name |
| `egg_type` | ✅ | `Conventional` · `CageFree` · `FreeRange` · `Organic` · `PastureRaised` |
| `size` | ✅ | `Medium` · `Large` · `XLarge` · `Jumbo` |
| `grade` | ✅ | `AA` · `A` · `B` |
| `pack` | ✅ | `12ct_carton` · `18ct_carton` · `24ct_tray` · `30dozen_case` · `Liquid_30lb` |
| `quantity_value` | ✅ | number > 0 (≤ 10,000,000); `1,200` is accepted |
| `quantity_unit` | ✅ | `dozen` · `eggs` · `cartons` · `trays` · `cases` · `lb` |
| `price_per_dozen` | | number ≥ 0, ≤ 1000, max 2 decimals; `$4.75` is accepted |
| `available_start`, `available_end` | | real dates `YYYY-MM-DD`; end can't be before start |
| `notes` | | text, max 1000 chars |

The server also adds `id` (UUID v4) and `created_at` (UTC, ISO-8601). Text is trimmed, and empty optional fields are stored as `null`.

## How it works

```mermaid
flowchart LR
    B["Browser<br/>templates/index.html + static/app.js"] -- "POST /submit (JSON)" --> R["Flask routes<br/>app.py"]
    C["curl / API client"] -- "HTTP" --> R
    R -- "validate_entry()" --> V["validation.py"]
    V -- "invalid → 400 {errors}" --> R
    V -- "clean entry" --> S["EntryStore<br/>storage.py"]
    S -- "parameterized INSERT / SELECT" --> D[("SQLite<br/>data/eggs.db")]
    S -- "rows" --> X["entries_to_csv()<br/>export.py"]
    R -- "201 {id} · JSON · CSV" --> B
```

The same flow as plain text:

```
                    ┌───────────── app.py (Flask) ─────────────┐
Browser / curl ───▶ │ before_request: start timer              │
                    │ route handler                            │
                    │   POST /submit  ─▶ validation.py ─┬─ invalid ─▶ 400 {errors}
                    │                                    └─ valid ───▶ storage.py ─▶ SQLite (data/eggs.db) ─▶ 201 {id}
                    │   GET /entries  ─▶ storage.all() ─▶ JSON
                    │   GET /export.csv ─▶ storage.all() ─▶ export.py ─▶ CSV download
                    │   GET /healthz  ─▶ SELECT 1 ─▶ "OK"
                    │ after_request: log "METHOD PATH STATUS ms" + security headers
                    └──────────────────────────────────────────┘
```

```
available_eggs/
├── app.py              # app factory, routes, request logging, error handlers, entry point
├── validation.py       # field rules + friendly messages (single source of truth)
├── storage.py          # SQLite repository (schema, insert, list, health check)
├── export.py           # CSV export (quoting, Excel BOM, formula-injection guard)
├── seed.py             # optional sample data
├── templates/index.html
├── static/             # app.js (validation mirror + grid), styles.css, favicon.svg
├── tests/              # unit, API and real-server end-to-end tests
├── docs/               # export.csv proof + screenshots
├── Makefile · Dockerfile · docker-compose.yml · requirements*.txt
└── .github/workflows/ci.yml
```

### Console logs

Every request is logged with method, path, status and duration:

```
2026-12-04 21:35:28 INFO  Available Eggs is running -> open http://127.0.0.1:8000
2026-12-04 21:35:28 INFO  Saving data to /…/available-eggs/data/eggs.db
2026-12-04 21:35:28 INFO  Press Ctrl+C to stop.
2026-12-04 21:35:30 INFO  GET / 200 10.8ms
2026-12-04 21:35:30 INFO  GET /entries 200 0.4ms
2026-12-04 21:35:31 INFO  Saved entry fbc5f99d-6548-4745-9d69-375eb7567aa3 (Sunny Acres Farm)
2026-12-04 21:35:31 INFO  POST /submit 201 2.3ms
2026-12-04 21:35:31 INFO  GET /entries 200 0.2ms
2026-12-04 21:35:39 INFO  POST /submit 400 0.5ms
2026-12-04 21:35:39 INFO  GET /export.csv 200 0.3ms
2026-12-04 21:35:39 INFO  GET /healthz 200 0.2ms
```

## Tests

```bash
make test
```

or, without make, `python -m pip install -r requirements-dev.txt` and then `python -m pytest -v`.

| File | What it proves |
|---|---|
| `tests/test_validation.py` | Every rule and message: required fields, numbers (`abc`, `3,50`, `NaN`…), ranges, cents, ZIP vs. city, choices, emails/phones, date order, length limits |
| `tests/test_api.py` | Every endpoint via Flask's test client: `201 {id}` with a UUID, JSON + form posts, `400` errors, invalid data not saved, multiple entries, CSV quoting/BOM/cents/formula guard, both CSV URLs, persistence across app instances, log lines, 404/405 JSON, security headers, favicon |
| `tests/test_server.py` | End-to-end: starts the **real server process**, submits over HTTP, **restarts it**, and checks the entry is still there and the console logs show `POST /submit 201` |

CI (GitHub Actions) runs the suite on Ubuntu, Windows and macOS with Python 3.10 and 3.13, and checks that the Docker
image builds and answers `/healthz`.

The UI was also checked in headless Chromium (Playwright) using [axe-core](https://github.com/dequelabs/axe-core).
It had **0 accessibility violations** (WCAG 2.1 AA + best practices) in light mode, dark mode and the error state, and
**0 browser-console messages** across the whole flow: load, invalid submit, valid submit, filter and reload.

## Export proof

- The real file: [`docs/export.csv`](docs/export.csv) (GitHub shows it as a table), produced by `python seed.py` and then `GET /export.csv`.
- The raw HTTP response:

![curl -i /export.csv](docs/screenshots/export-csv.png)

## Requirements checklist

| Requirement | Where |
|---|---|
| `GET /` renders the form | `app.py` `index()` → `templates/index.html` |
| `POST /submit` saves one record and returns `{ id }` | `app.py` `submit()`: `201 {"id": "<uuid4>"}` |
| `GET /entries` returns all records as JSON | `app.py` `entries()` |
| `GET /exportcsv` and `/export.csv` return CSV | `app.py` `export_csv()` (both URLs) + `export.py` |
| `GET /healthz` returns 200 | `app.py` `healthz()`: `200 OK` (also checks the DB) |
| Required fields, numeric fields, friendly errors | `validation.py`, error summary + inline messages in the UI |
| Data persists | SQLite file `data/eggs.db`; `tests/test_server.py` restarts the real server to prove it |
| One-command start | `make run` · `python app.py` · `docker compose up` |
| Console logs include method/path/status | `app.py` `log_and_harden()`; asserted in tests |
| At least one passing test | 57 tests, `make test` |
| README with setup, run, endpoints and diagram | this file |
| Export proof | `docs/export.csv` + screenshot |
| Entries shown as a grid in the UI | "Entries" table, newest first, with filter |

## Decisions and trade-offs

**Flask over FastAPI or Django.** One form and five endpoints don't need much framework. Flask keeps every step
explicit and easy to follow in a walkthrough. FastAPI's auto-generated docs are nice, but its Pydantic error messages
would have needed rewriting to be user-friendly anyway.

**SQLite over a JSONL file or Postgres.** SQLite needs zero setup (it's part of Python) and lives in one file. Unlike
an append-only JSONL file, it gives real transactions: a crash mid-write can't leave a half-written line, and
concurrent writes from several server threads are safe. It's also real SQL, so moving to Postgres later means changing
`storage.py` only; the rest of the app talks to `EntryStore`, not to SQL.

**One set of rules, checked twice.** `validation.py` defines every rule and message. The page embeds those rules as
JSON, so the browser can give instant feedback without a round trip. That also means invalid input never produces a
failed network request, which keeps the browser console clean. The server always re-validates, because anyone can
bypass a browser.

**`type="text" inputmode="decimal"` for numbers.** Phones still get a numeric keypad. But with `type="number"`,
browsers silently discard non-numeric input, so a user would see "Enter the quantity" instead of the more helpful
"Quantity must be a number, like 120 or 12.5". Following the same idea of being forgiving, `1,200` and `$4.75` are
accepted. European-style `3,50` is rejected rather than misread as 350.

**Quantity is stored as value + unit, not converted.** Converting a "case" or "30 lb liquid" to dozens depends on the
product, so the app stores exactly what the farm reported.

**Money.** Price is stored as `REAL`, but validation allows at most 2 decimals and the CSV always shows cents. For real
billing I'd store integer cents (or Postgres `NUMERIC`) to avoid floating-point rounding.

**IDs and time.** UUID v4 ids can't be guessed or enumerated and need no database round trip. `created_at` is stored
in UTC (ISO-8601 with `Z`); the browser formats it in the viewer's local time.

**HTTP details.** `/submit` returns `201 Created`, the precise status for "a new record now exists". It accepts JSON
(sent by the page) and classic form posts (e.g. `curl -d`). Validation errors are `400` with field → message, so any
client can show them.

**CSV.** Written with Python's `csv` module, so commas, quotes and newlines are escaped correctly (RFC 4180). The file
starts with a UTF-8 BOM so Excel shows characters like "–" correctly. Cells starting with `=`, `+`, `-` or `@` get a
leading `'`, so a spreadsheet can't execute them as formulas (CSV injection).

**Security basics.**
- SQL injection: parameterized SQL only.
- XSS: the grid renders user data with `textContent`, so a `<script>` in the notes field shows up as plain text.
- A strict Content-Security-Policy allows scripts and styles from this server only, with no inline code. `nosniff` and `Referrer-Policy` headers are also set.
- Request bodies are capped at 64 KB.

There is no login, which is out of scope for this exercise. That also means there's no user session for CSRF to abuse.
If auth were added, CSRF tokens and SameSite cookies would come with it.

**Accessibility.**
- Every input has a `<label>`, and related fields are grouped with `<fieldset>`/`<legend>`.
- An error summary receives focus and links to each field. Fields get `aria-invalid` and `aria-describedby` pointing at their message.
- Success is announced through a live region.
- The wide table is a keyboard-scrollable labelled region.
- Contrast meets WCAG AA in light and dark mode, focus outlines are visible, and reduced-motion preferences are respected.

**Runtime.**
- Waitress is a production-grade, pure-Python server that behaves the same on Windows, macOS and Linux. Flask's dev server is meant for development only.
- The default port is 8000 because macOS uses 5000 for AirPlay.
- If the port is busy, the app prints a one-line fix instead of a traceback. If Flask isn't installed, it prints the install command.

**No frontend framework.** One form and one table don't justify React plus a build step. Plain JS means there's nothing extra to install, and the UI code can be read top to bottom.

## Configuration

| Setting | Default | How |
|---|---|---|
| Port | `8000` | `--port 8001` or `PORT=8001` |
| Host | `127.0.0.1` (Docker: `0.0.0.0`) | `--host` or `HOST` |
| Database file | `data/eggs.db` next to `app.py` | `EGGS_DB_PATH=/path/to/file.db` |

## What I'd do next

- Edit and delete entries; pagination and server-side filtering for `/entries` once there are thousands of rows.
- Farm accounts (auth) so each farm can only edit its own entries.
- Postgres with migrations (Alembic) for multi-instance deployments; rate limiting on `/submit`.
- Structured (JSON) logs with request ids; an OpenAPI description of the API.
- Deploy to a free tier (e.g. Render or Fly.io) with a persistent volume for the database.
- Run the Playwright browser test in CI as well.
