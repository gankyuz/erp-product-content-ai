"""Seed Odoo with a synthetic catalog.  Task: T02.

Run: python scripts/seed_odoo.py --products 300

Requirements:
- 200–500 products across ~8 categories, including sensitive ones
  (cosmeticos, alimentos, infantil) so RN-05 is exercised.
- Realistic dirt, on purpose and labeled in data/seed_manifest.json:
  ~15% empty descriptions, ~10% supplier copy-paste, mixed units
  ("50mm", "5 cm", "0,05m"), ~5% contradictory attributes,
  ~5% near-duplicate products, ~5% missing required attributes.
- Deterministic: fixed Faker seed so runs are reproducible.
- Uses xmlrpc.client against ODOO_URL from .env; idempotent (skip existing SKUs).
"""

from __future__ import annotations


def main() -> int:
    raise NotImplementedError("T02")


if __name__ == "__main__":
    raise SystemExit(main())
