"""Add a few realistic sample entries, handy for a demo:  python seed.py

Every sample goes through the same validate_entry() as a real submission.
"""

from __future__ import annotations

import os

from app import DEFAULT_DB_PATH
from storage import EntryStore
from validation import validate_entry

SAMPLES = [
    {
        "farm_name": "Sunny Acres Farm", "contact_name": "Maria Lopez", "phone": "(707) 555-0142",
        "email": "maria@sunnyacres.example", "location": "94952", "egg_type": "PastureRaised",
        "size": "Large", "grade": "AA", "pack": "12ct_carton", "quantity_value": "120",
        "quantity_unit": "dozen", "price_per_dozen": "4.75", "available_start": "2026-12-07",
        "available_end": "2026-12-21", "notes": "Pickup Mon–Fri, 8am–4pm. Can deliver within 25 miles.",
    },
    {
        "farm_name": "Hilltop Hens Co-op", "contact_name": "Dev Patel", "email": "orders@hilltophens.example",
        "location": "Petaluma, CA", "egg_type": "Organic", "size": "XLarge", "grade": "A",
        "pack": "30dozen_case", "quantity_value": "12", "quantity_unit": "cases", "price_per_dozen": "5.25",
        "available_start": "2026-12-05",
    },
    {
        "farm_name": "Red Barn Poultry", "contact_name": "Sam Okafor", "phone": "559-555-0187",
        "location": "93721", "egg_type": "Conventional", "size": "Medium", "grade": "B", "pack": "24ct_tray",
        "quantity_value": "300", "quantity_unit": "trays", "price_per_dozen": "2.10",
        "notes": "Grade B: ideal for bakeries and food service.",
    },
    {
        "farm_name": "Prairie Wind Farms", "contact_name": "Jo Anders", "phone": "402.555.0119",
        "location": "Lincoln, NE", "egg_type": "CageFree", "size": "Jumbo", "grade": "AA",
        "pack": "18ct_carton", "quantity_value": "450", "quantity_unit": "cartons", "price_per_dozen": "3.95",
        "available_start": "2026-12-10", "available_end": "2027-01-31",
    },
    {
        "farm_name": "Golden Yolk Processing", "contact_name": "Lee Chen", "email": "lee@goldenyolk.example",
        "location": "95376", "egg_type": "FreeRange", "size": "Large", "grade": "A", "pack": "Liquid_30lb",
        "quantity_value": "1,500", "quantity_unit": "lb", "price_per_dozen": "3.40",
        "notes": 'Pasteurized liquid whole egg, "ready to ship" in 30 lb bag-in-box.',
    },
]


def main() -> None:
    store = EntryStore(os.environ.get("EGGS_DB_PATH") or DEFAULT_DB_PATH)
    for sample in SAMPLES:
        clean, errors = validate_entry(sample)
        if errors:
            raise SystemExit(f"Sample '{sample['farm_name']}' is invalid: {errors}")
        saved = store.add(clean)
        print(f"Added {saved['id']}  {saved['farm_name']}")
    print(f"Done: {len(SAMPLES)} sample entries saved to {store.db_path}")


if __name__ == "__main__":
    main()
