import pytest

from app import create_app


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "test-eggs.db"


@pytest.fixture
def app(db_path):
    app = create_app(db_path)
    app.config.update(TESTING=True)
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def valid_entry():
    """A complete, valid submission (fresh copy per test)."""
    return {
        "farm_name": "Sunny Acres Farm",
        "contact_name": "Maria Lopez",
        "phone": "(707) 555-0142",
        "email": "maria@sunnyacres.example",
        "location": "94952",
        "egg_type": "PastureRaised",
        "size": "Large",
        "grade": "AA",
        "pack": "12ct_carton",
        "quantity_value": "120",
        "quantity_unit": "dozen",
        "price_per_dozen": "4.75",
        "available_start": "2026-12-07",
        "available_end": "2026-12-21",
        "notes": "Pickup Mon–Fri, 8am–4pm.",
    }
