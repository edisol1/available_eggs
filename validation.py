"""Validation rules for an "Available Eggs" entry.

This file is the single source of truth for what a valid entry looks like:

* The server runs ``validate_entry()`` on every submission (it never trusts
  the browser).
* The HTML template reads the same ``FIELDS`` dict to render labels, required
  markers, max lengths and dropdown options.
* The page embeds ``client_rules()`` as JSON so the browser can show the same
  friendly messages instantly, before anything is sent.

Every rule and every error message lives here, so the three can't drift apart.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Mapping

# --- Allowed values (code stored in the DB -> label shown to people) --------

EGG_TYPES = {
    "Conventional": "Conventional",
    "CageFree": "Cage-free",
    "FreeRange": "Free-range",
    "Organic": "Organic",
    "PastureRaised": "Pasture-raised",
}
SIZES = {"Medium": "Medium", "Large": "Large", "XLarge": "Extra large", "Jumbo": "Jumbo"}
GRADES = {"AA": "Grade AA", "A": "Grade A", "B": "Grade B"}
PACKS = {
    "12ct_carton": "12-count carton",
    "18ct_carton": "18-count carton",
    "24ct_tray": "24-count tray",
    "30dozen_case": "30-dozen case",
    "Liquid_30lb": "Liquid, 30 lb",
}
QUANTITY_UNITS = {
    "dozen": "dozen",
    "eggs": "eggs",
    "cartons": "cartons",
    "trays": "trays",
    "cases": "cases",
    "lb": "lb",
}

# --- Patterns shared with the browser (kept JS-compatible on purpose) -------

PATTERNS = {
    # 120 | 12.5 | 1,200 | 1,200.50 | .5   (a leading "$" and spaces are removed first)
    "number": r"^-?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?$|^-?\.[0-9]+$",
    "email": r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    "phone": r"^\+?[0-9\s().-]+$",
    "zip_like": r"^[0-9\s-]+$",
    "zip": r"^[0-9]{5}(?:-[0-9]{4})?$",
    "date": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
}

# --- Field definitions (order = form order = DB column order = CSV order) ---

FIELDS: dict[str, dict[str, Any]] = {
    "farm_name": {
        "label": "Farm name", "kind": "text", "required": True, "max_length": 120,
        "messages": {"required": "Enter the farm name."},
    },
    "contact_name": {
        "label": "Contact name", "kind": "text", "required": True, "max_length": 120,
        "messages": {"required": "Enter the name of a contact person."},
    },
    "phone": {
        "label": "Phone", "kind": "phone", "max_length": 30, "min_digits": 7, "max_digits": 15,
        "messages": {"invalid": "Enter a valid phone number, like (555) 123-4567."},
    },
    "email": {
        "label": "Email", "kind": "email", "max_length": 254,
        "messages": {"invalid": "Enter a valid email address, like name@farm.com."},
    },
    "location": {
        "label": "Location (ZIP or city)", "kind": "location", "required": True, "max_length": 120,
        "messages": {
            "required": "Enter a ZIP code or city.",
            "invalid": "ZIP codes need 5 digits, like 94103 (or ZIP+4, like 94103-1234).",
            "too_short": "Enter a ZIP code or a city name (at least 2 characters).",
        },
    },
    "egg_type": {
        "label": "Type", "kind": "choice", "required": True, "choices": EGG_TYPES,
        "messages": {"required": "Select the type of eggs."},
    },
    "size": {
        "label": "Size", "kind": "choice", "required": True, "choices": SIZES,
        "messages": {"required": "Select the egg size."},
    },
    "grade": {
        "label": "Grade", "kind": "choice", "required": True, "choices": GRADES,
        "messages": {"required": "Select the egg grade."},
    },
    "pack": {
        "label": "Pack", "kind": "choice", "required": True, "choices": PACKS,
        "messages": {"required": "Select how the eggs are packed."},
    },
    "quantity_value": {
        "label": "Quantity", "kind": "number", "required": True,
        "min_exclusive": 0, "max": 10_000_000,
        "messages": {
            "required": "Enter the quantity available.",
            "invalid": "Quantity must be a number, like 120 or 12.5.",
            "min": "Quantity must be greater than 0.",
            "max": "Quantity must be 10,000,000 or less.",
        },
    },
    "quantity_unit": {
        "label": "Unit", "kind": "choice", "required": True, "choices": QUANTITY_UNITS,
        "messages": {"required": "Select a unit for the quantity."},
    },
    "price_per_dozen": {
        "label": "Price per dozen (USD)", "kind": "number", "min": 0, "max": 1000, "decimals": 2,
        "messages": {
            "invalid": "Price per dozen must be a number, like 3.25.",
            "min": "Price per dozen can't be negative.",
            "max": "Price per dozen must be $1,000 or less.",
            "decimals": "Price per dozen can have at most 2 decimal places (cents).",
        },
    },
    "available_start": {
        "label": "Available from", "kind": "date",
        "messages": {"invalid": "Enter the start date as a real date (YYYY-MM-DD)."},
    },
    "available_end": {
        "label": "Available until", "kind": "date", "not_before": "available_start",
        "messages": {
            "invalid": "Enter the end date as a real date (YYYY-MM-DD).",
            "before_start": "The end date can't be before the start date.",
        },
    },
    "notes": {
        "label": "Notes", "kind": "text", "max_length": 1000, "messages": {},
    },
}

FIELD_NAMES = list(FIELDS)
REQUIRED_FIELDS = [name for name, rule in FIELDS.items() if rule.get("required")]

# Fill in the generic messages so every rule has a complete, readable set.
for _rule in FIELDS.values():
    _msgs = _rule["messages"]
    if "max_length" in _rule:
        _msgs.setdefault("too_long", f"{_rule['label']} must be {_rule['max_length']:,} characters or fewer.")
    if _rule["kind"] == "choice":
        allowed = ", ".join(_rule["choices"])
        _msgs.setdefault("invalid", f"Choose a valid {_rule['label'].lower()} (one of: {allowed}).")
    _msgs.setdefault("invalid", f"{_rule['label']} is not valid.")


def client_rules() -> dict[str, Any]:
    """The rules the browser needs (embedded in the page as JSON)."""
    return {"fields": FIELDS, "patterns": PATTERNS}


# --- The validator ----------------------------------------------------------


def validate_entry(data: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Check a submission.

    Accepts a dict (JSON body) or a form MultiDict. Returns ``(clean, errors)``:
    ``clean`` holds normalized values (trimmed text, floats, ISO dates, ``None``
    for empty optional fields); ``errors`` maps field name -> friendly message.
    The entry is valid only when ``errors`` is empty.
    """
    clean: dict[str, Any] = {}
    errors: dict[str, str] = {}

    for name, rule in FIELDS.items():
        value, error = _check_field(rule, data.get(name))
        if error:
            errors[name] = error
        else:
            clean[name] = value

    # Cross-field rule: the availability window can't end before it starts.
    for name, rule in FIELDS.items():
        other = rule.get("not_before")
        if other and clean.get(name) and clean.get(other) and clean[name] < clean[other]:
            errors[name] = rule["messages"]["before_start"]

    return clean, errors


def _check_field(rule: dict[str, Any], raw: Any) -> tuple[Any, str | None]:
    msgs = rule["messages"]

    # Normalize everything to text first, exactly like an HTML form would send it.
    # (JSON clients may send real numbers; booleans/lists/objects are never valid.)
    if raw is None:
        text = ""
    elif isinstance(raw, bool) or not isinstance(raw, (str, int, float)):
        return None, msgs["invalid"]
    else:
        text = str(raw).strip()

    if text == "":
        return None, (msgs["required"] if rule.get("required") else None)

    if "max_length" in rule and len(text) > rule["max_length"]:
        return None, msgs["too_long"]

    kind = rule["kind"]
    if kind == "text":
        return text, None
    if kind == "email":
        return (text, None) if re.fullmatch(PATTERNS["email"], text) else (None, msgs["invalid"])
    if kind == "phone":
        digits = sum(ch.isdigit() for ch in text)
        ok = re.fullmatch(PATTERNS["phone"], text) and rule["min_digits"] <= digits <= rule["max_digits"]
        return (text, None) if ok else (None, msgs["invalid"])
    if kind == "location":
        if re.fullmatch(PATTERNS["zip_like"], text):  # looks like a ZIP -> must be a real ZIP format
            return (text, None) if re.fullmatch(PATTERNS["zip"], text) else (None, msgs["invalid"])
        return (text, None) if len(text) >= 2 else (None, msgs["too_short"])
    if kind == "choice":
        return (text, None) if text in rule["choices"] else (None, msgs["invalid"])
    if kind == "number":
        return _check_number(rule, text)
    if kind == "date":
        return _check_date(rule, text)
    raise ValueError(f"Unknown field kind: {kind}")  # programming error, not user error


def _check_number(rule: dict[str, Any], text: str) -> tuple[float | None, str | None]:
    msgs = rule["messages"]
    cleaned = re.sub(r"[\s$]", "", text)  # be forgiving: "$3.50" and "1 200" are fine
    if not re.fullmatch(PATTERNS["number"], cleaned):
        return None, msgs["invalid"]
    number_text = cleaned.replace(",", "")
    value = float(number_text)

    if "min_exclusive" in rule and value <= rule["min_exclusive"]:
        return None, msgs["min"]
    if "min" in rule and value < rule["min"]:
        return None, msgs["min"]
    if "max" in rule and value > rule["max"]:
        return None, msgs["max"]
    if "decimals" in rule and "." in number_text and len(number_text.split(".")[1]) > rule["decimals"]:
        return None, msgs["decimals"]
    return value, None


def _check_date(rule: dict[str, Any], text: str) -> tuple[str | None, str | None]:
    if not re.fullmatch(PATTERNS["date"], text):
        return None, rule["messages"]["invalid"]
    try:
        return date.fromisoformat(text).isoformat(), None  # also rejects 2026-02-30
    except ValueError:
        return None, rule["messages"]["invalid"]
