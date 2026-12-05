"""How measures are written: clean (canonical unit), mixed units and ambiguous formats."""

from __future__ import annotations

import re

# Non-canonical units the seed may use, with the factor from the canonical unit
# (physical conversion), and the smallest/largest canonical amount for which
# the alternative still looks like something a person would type.
ALTERNATIVES: dict[str, tuple[tuple[str, float, float, float], ...]] = {
    "cm": (("mm", 10.0, 0.0, 100.0), ("m", 0.01, 10.0, float("inf"))),
    "g": (("kg", 0.001, 100.0, float("inf")),),
    "ml": (("L", 0.001, 100.0, float("inf")),),
}

# Normalization (T04) refuses "1.200 g" or "1,000 ml": a separator followed by
# exactly three digits could be a thousands separator or a decimal mark.
_AMBIGUOUS = re.compile(r"\d[.,]\d{3}(?!\d)")


def is_ambiguous(text: str) -> bool:
    return bool(_AMBIGUOUS.search(text))


def number(value: float, sep: str = ",") -> str:
    """Up to 3 decimals, no trailing zeros, `sep` as decimal mark."""
    rounded = round(value, 3)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:.3f}".rstrip("0").replace(".", sep)


def clean(amount: float, unit: str, *, compact: bool = False) -> str:
    """Canonical unit: "350 ml" (or "350ml" when compact)."""
    return f"{number(amount)}{'' if compact else ' '}{unit}"


def mixed(amount: float, unit: str) -> list[str]:
    """Spellings of the amount in a non-canonical unit that are not ambiguous."""
    out: list[str] = []
    for alt, factor, low, high in ALTERNATIVES.get(unit, ()):
        if not low <= amount <= high:
            continue
        for sep in (",", "."):
            for space in (" ", ""):
                text = f"{number(amount * factor, sep)}{space}{alt}"
                if not is_ambiguous(text) and text not in out:
                    out.append(text)
    return out


def ambiguous(amount: float, unit: str) -> str | None:
    """Thousands separator spelling ("1.200 g") for whole amounts from 1000 to 999999."""
    if amount != int(amount) or not 1000 <= amount < 1_000_000:
        return None
    return f"{int(amount):,} {unit}".replace(",", ".")
