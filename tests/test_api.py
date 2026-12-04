"""HTTP-level tests for every endpoint, using Flask's test client."""

import csv
import io
import logging
import uuid

from app import create_app
from storage import COLUMNS


def submit(client, data, as_json=True):
    return client.post("/submit", json=data) if as_json else client.post("/submit", data=data)


def csv_rows(client, path="/export.csv"):
    return list(csv.DictReader(io.StringIO(client.get(path).data.decode("utf-8-sig"))))


# ---- GET /healthz and GET / -------------------------------------------------

def test_healthz_returns_200_ok(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.get_data(as_text=True) == "OK"


def test_home_page_renders_the_form(client):
    response = client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert '<form id="entry-form"' in html
    for field in ("farm_name", "contact_name", "phone", "email", "location", "egg_type", "size", "grade",
                  "pack", "quantity_value", "quantity_unit", "price_per_dozen", "available_start",
                  "available_end", "notes"):
        assert f'name="{field}"' in html, f"form is missing {field}"
    for option in ("PastureRaised", "XLarge", "AA", "30dozen_case", "Liquid_30lb"):
        assert f'value="{option}"' in html


# ---- POST /submit -------------------------------------------------------------

def test_submit_saves_entry_and_returns_uuid(client, valid_entry):
    response = submit(client, valid_entry)

    assert response.status_code == 201
    body = response.get_json()
    assert set(body) == {"id"}
    assert uuid.UUID(body["id"]).version == 4


def test_submit_accepts_classic_form_posts(client, valid_entry):
    response = submit(client, valid_entry, as_json=False)
    assert response.status_code == 201
    assert client.get("/entries").get_json()[0]["farm_name"] == "Sunny Acres Farm"


def test_missing_required_fields_return_400_with_friendly_errors(client):
    response = submit(client, {"farm_name": "Only a name"})

    assert response.status_code == 400
    body = response.get_json()
    assert body["message"] == "Please fix the highlighted fields."
    assert "farm_name" not in body["errors"]
    assert body["errors"]["contact_name"] == "Enter the name of a contact person."
    assert body["errors"]["quantity_value"] == "Enter the quantity available."


def test_non_numeric_quantity_and_price_are_rejected(client, valid_entry):
    valid_entry.update(quantity_value="lots", price_per_dozen="four dollars")
    errors = submit(client, valid_entry).get_json()["errors"]
    assert errors == {
        "quantity_value": "Quantity must be a number, like 120 or 12.5.",
        "price_per_dozen": "Price per dozen must be a number, like 3.25.",
    }


def test_invalid_submission_is_not_saved(client, valid_entry):
    valid_entry["egg_type"] = "Chocolate"
    assert submit(client, valid_entry).status_code == 400
    assert client.get("/entries").get_json() == []


def test_body_must_be_a_json_object(client):
    response = client.post("/submit", data="[1, 2]", content_type="application/json")
    assert response.status_code == 400
    assert response.get_json() == {"error": "The request body must be a JSON object."}


def test_submit_only_accepts_post(client):
    response = client.get("/submit")
    assert response.status_code == 405
    assert "error" in response.get_json()


# ---- GET /entries -------------------------------------------------------------

def test_entries_lists_every_record_as_json(client, valid_entry):
    first_id = submit(client, valid_entry).get_json()["id"]
    second = dict(valid_entry, farm_name="Hilltop Hens", egg_type="Organic", phone="", price_per_dozen="")
    second_id = submit(client, second).get_json()["id"]

    response = client.get("/entries")
    entries = response.get_json()

    assert response.status_code == 200
    assert response.mimetype == "application/json"
    assert [e["id"] for e in entries] == [first_id, second_id]
    assert list(entries[0]) == COLUMNS  # every field, in a stable order
    assert entries[0]["quantity_value"] == 120 and entries[0]["price_per_dozen"] == 4.75
    assert entries[1]["phone"] is None and entries[1]["price_per_dozen"] is None
    assert entries[0]["created_at"].endswith("Z")


def test_entries_is_empty_list_when_nothing_saved(client):
    assert client.get("/entries").get_json() == []


# ---- GET /exportcsv and /export.csv -------------------------------------------

def test_csv_export_downloads_all_records(client, valid_entry):
    submit(client, valid_entry)
    submit(client, dict(valid_entry, farm_name='Comma, "Quote" Farm', notes="line one\nline two",
                        price_per_dozen="2.1"))

    for path in ("/export.csv", "/exportcsv"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.mimetype == "text/csv"
        assert 'attachment; filename="export.csv"' in response.headers["Content-Disposition"]
        assert response.data.startswith(b"\xef\xbb\xbf")  # UTF-8 BOM so Excel reads accents/dashes

        rows = csv_rows(client, path)
        assert len(rows) == 2
        assert list(rows[0]) == COLUMNS
        assert rows[0]["farm_name"] == "Sunny Acres Farm"
        assert rows[0]["notes"] == "Pickup Mon–Fri, 8am–4pm."  # non-ASCII survives
        assert rows[1]["farm_name"] == 'Comma, "Quote" Farm'  # quoting round-trips
        assert rows[1]["notes"] == "line one\nline two"
        assert rows[1]["price_per_dozen"] == "2.10"  # money keeps its cents


def test_csv_export_with_no_entries_has_just_the_header(client):
    text = client.get("/export.csv").data.decode("utf-8-sig")
    assert text.strip() == ",".join(COLUMNS)


def test_csv_export_neutralizes_spreadsheet_formulas(client, valid_entry):
    submit(client, dict(valid_entry, notes='=HYPERLINK("http://evil.example","click")'))
    assert csv_rows(client)[0]["notes"].startswith("'=")


# ---- Persistence, logging, hardening ------------------------------------------

def test_data_survives_an_app_restart(db_path, valid_entry):
    first_run = create_app(db_path).test_client()
    entry_id = submit(first_run, valid_entry).get_json()["id"]

    second_run = create_app(db_path).test_client()  # brand-new app object, same database file
    assert [e["id"] for e in second_run.get("/entries").get_json()] == [entry_id]


def test_every_request_is_logged_with_method_path_and_status(client, valid_entry, caplog):
    with caplog.at_level(logging.INFO, logger="eggs"):
        client.get("/healthz")
        submit(client, valid_entry)
        submit(client, {})
        client.get("/nope")

    lines = [record.getMessage() for record in caplog.records]
    assert any(line.startswith("GET /healthz 200 ") for line in lines)
    assert any(line.startswith("POST /submit 201 ") for line in lines)
    assert any(line.startswith("POST /submit 400 ") for line in lines)
    assert any(line.startswith("GET /nope 404 ") for line in lines)


def test_unknown_route_returns_helpful_json_404(client):
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert "/entries" in response.get_json()["error"]


def test_security_headers_are_set(client):
    headers = client.get("/").headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_favicon_does_not_404(client):
    response = client.get("/favicon.ico", follow_redirects=True)
    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"


def test_unexpected_errors_return_generic_500_without_details(app, caplog):
    def boom():
        raise RuntimeError("secret internal detail")

    app.add_url_rule("/boom", view_func=boom)
    response = app.test_client().get("/boom")

    assert response.status_code == 500
    assert response.get_json() == {"error": "Something went wrong on our side. Please try again."}
    assert "secret internal detail" not in response.get_data(as_text=True)  # logged, never leaked
    assert "secret internal detail" in caplog.text


def test_oversized_requests_are_rejected(client):
    response = client.post("/submit", data={"notes": "x" * 70_000})
    assert response.status_code == 413
    assert response.get_json() == {"error": "That request is too large."}


def test_healthz_reports_503_when_database_is_unavailable(app, monkeypatch):
    monkeypatch.setattr(app.extensions["entry_store"], "is_healthy", lambda: False)
    response = app.test_client().get("/healthz")
    assert response.status_code == 503
