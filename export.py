"""CSV export of all entries."""

from __future__ import annotations

import csv
import io
from typing import Any, Iterable

from storage import COLUMNS

# A UTF-8 byte-order mark tells Excel the file is UTF-8; without it Excel shows
# "Mon–Fri" as "Monâ€“Fri". Google Sheets, Numbers and pandas all ignore it.
UTF8_BOM = "﻿"

# Spreadsheet apps execute cells that start with these characters as formulas
# ("CSV injection"). Prefixing a single quote makes them plain text.
_FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


def entries_to_csv(entries: Iterable[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)  # handles quoting of commas, quotes and newlines
    writer.writerow(COLUMNS)
    for entry in entries:
        writer.writerow([_cell(column, entry.get(column)) for column in COLUMNS])
    return UTF8_BOM + buffer.getvalue()


def _cell(column: str, value: Any) -> Any:
    if value is None:
        return ""
    if column == "price_per_dozen":
        return f"{value:.2f}"  # money always shows cents: 2.1 -> "2.10"
    if isinstance(value, str) and value.startswith(_FORMULA_TRIGGERS):
        return "'" + value
    return value
