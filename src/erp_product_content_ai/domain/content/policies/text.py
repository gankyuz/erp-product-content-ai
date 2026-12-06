"""Text helpers shared by the policies: accent- and case-insensitive word search.

``fold`` keeps the length of the text unchanged for Portuguese letters (each
accented letter becomes one plain letter), so a match in the folded text points
at the same position in the original, and the evidence can quote the draft.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable


def fold(text: str) -> str:
    """Lower case without accents: ``"Hipoalergênico"`` -> ``"hipoalergenico"``."""
    out = []
    for char in text:
        base = unicodedata.normalize("NFD", char)
        stripped = "".join(c for c in base if not unicodedata.combining(c))
        out.append(stripped.casefold() if len(stripped.casefold()) == 1 else char.lower())
    return "".join(out)


def word_pattern(phrase: str) -> re.Pattern[str]:
    """Whole-word pattern for ``phrase`` over folded text; spaces match any whitespace."""
    body = r"\s+".join(re.escape(w) for w in fold(phrase).split())
    return re.compile(r"(?<!\w)" + body + r"(?!\w)")


def find_phrase(phrase: str, text: str) -> str | None:
    """The excerpt of ``text`` where ``phrase`` appears as whole words, ignoring
    accents and case; None when it does not appear."""
    match = word_pattern(phrase).search(fold(text))
    return text[match.start() : match.end()] if match else None


def find_any(phrases: Iterable[str], text: str) -> str | None:
    """The first excerpt of ``text`` matching any of ``phrases`` (see ``find_phrase``)."""
    for phrase in phrases:
        found = find_phrase(phrase, text)
        if found is not None:
            return found
    return None


# Portuguese articles, prepositions (with their contractions) and conjunctions.
# Grammar, not a business rule: used to skip function words when counting words.
_FUNCTION_WORDS = (
    "a o as os um uma uns umas "
    "de do da dos das em no na nos nas num numa por pelo pela pelos pelas "
    "para pra com sem sob sobre entre até após ante contra desde perante "
    "ao aos à às dum duma "
    "e ou mas nem que se como porém contudo todavia"
)
FUNCTION_WORDS = frozenset(fold(_FUNCTION_WORDS).split())
