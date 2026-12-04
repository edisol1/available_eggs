"""Unit tests for the validation rules (no web server involved)."""

import pytest

from validation import REQUIRED_FIELDS, validate_entry


def test_valid_entry_is_accepted_and_normalized(valid_entry):
    valid_entry.update(farm_name="  Sunny Acres Farm  ", quantity_value="1,200", price_per_dozen="$4.75", notes="")
    clean, errors = validate_entry(valid_entry)

    assert errors == {}
    assert clean["farm_name"] == "Sunny Acres Farm"  # trimmed
    assert clean["quantity_value"] == 1200.0  # thousands separator understood
    assert clean["price_per_dozen"] == 4.75  # "$" understood
    assert clean["notes"] is None  # empty optional -> None


def test_only_required_fields_is_enough(valid_entry):
    minimal = {name: valid_entry[name] for name in REQUIRED_FIELDS}
    clean, errors = validate_entry(minimal)
    assert errors == {}
    assert clean["phone"] is None and clean["price_per_dozen"] is None


def test_every_required_field_gets_its_own_friendly_message():
    _, errors = validate_entry({})
    assert set(errors) == {
        "farm_name", "contact_name", "location", "egg_type", "size",
        "grade", "pack", "quantity_value", "quantity_unit",
    }
    assert errors["farm_name"] == "Enter the farm name."
    assert errors["quantity_value"] == "Enter the quantity available."


def test_whitespace_only_counts_as_missing(valid_entry):
    valid_entry["farm_name"] = "   "
    _, errors = validate_entry(valid_entry)
    assert errors == {"farm_name": "Enter the farm name."}


@pytest.mark.parametrize("bad", ["abc", "12 dozen", "1.2.3", "3,50", "--5", "1e5", "NaN", "Infinity"])
def test_quantity_must_be_a_number(valid_entry, bad):
    valid_entry["quantity_value"] = bad
    _, errors = validate_entry(valid_entry)
    assert errors == {"quantity_value": "Quantity must be a number, like 120 or 12.5."}


@pytest.mark.parametrize(("value", "message"), [
    ("0", "Quantity must be greater than 0."),
    ("-5", "Quantity must be greater than 0."),
    ("10000001", "Quantity must be 10,000,000 or less."),
])
def test_quantity_range(valid_entry, value, message):
    valid_entry["quantity_value"] = value
    _, errors = validate_entry(valid_entry)
    assert errors == {"quantity_value": message}


@pytest.mark.parametrize(("value", "message"), [
    ("cheap", "Price per dozen must be a number, like 3.25."),
    ("-1", "Price per dozen can't be negative."),
    ("4.999", "Price per dozen can have at most 2 decimal places (cents)."),
    ("1000.01", "Price per dozen must be $1,000 or less."),
])
def test_price_rules(valid_entry, value, message):
    valid_entry["price_per_dozen"] = value
    _, errors = validate_entry(valid_entry)
    assert errors == {"price_per_dozen": message}


def test_json_numbers_are_accepted_but_booleans_are_not(valid_entry):
    valid_entry.update(quantity_value=12.5, price_per_dozen=3)
    clean, errors = validate_entry(valid_entry)
    assert errors == {}
    assert clean["quantity_value"] == 12.5

    valid_entry["quantity_value"] = True
    _, errors = validate_entry(valid_entry)
    assert "quantity_value" in errors


@pytest.mark.parametrize("value", ["94952", "94952-1234", "Petaluma, CA", "St. Paul"])
def test_location_accepts_zip_or_city(valid_entry, value):
    valid_entry["location"] = value
    assert validate_entry(valid_entry)[1] == {}


@pytest.mark.parametrize("value", ["9495", "949521", "94952-12"])
def test_location_rejects_malformed_zip(valid_entry, value):
    valid_entry["location"] = value
    _, errors = validate_entry(valid_entry)
    assert "5 digits" in errors["location"]


def test_choices_must_be_from_the_allowed_list(valid_entry):
    valid_entry.update(egg_type="Brown", size="Huge", grade="C", pack="bag", quantity_unit="tons")
    _, errors = validate_entry(valid_entry)
    assert set(errors) == {"egg_type", "size", "grade", "pack", "quantity_unit"}
    assert errors["egg_type"].startswith("Choose a valid type (one of: Conventional, CageFree")


@pytest.mark.parametrize(("field", "value"), [
    ("email", "not-an-email"),
    ("email", "a@b"),
    ("phone", "call me"),
    ("phone", "123"),
])
def test_optional_contact_fields_are_checked_when_present(valid_entry, field, value):
    valid_entry[field] = value
    _, errors = validate_entry(valid_entry)
    assert list(errors) == [field]


def test_dates_must_be_real_and_in_order(valid_entry):
    valid_entry["available_start"] = "2026-02-30"
    assert "available_start" in validate_entry(valid_entry)[1]

    valid_entry.update(available_start="2026-12-21", available_end="2026-12-07")
    _, errors = validate_entry(valid_entry)
    assert errors == {"available_end": "The end date can't be before the start date."}


def test_text_length_limits(valid_entry):
    valid_entry["notes"] = "x" * 1001
    _, errors = validate_entry(valid_entry)
    assert errors == {"notes": "Notes must be 1,000 characters or fewer."}
