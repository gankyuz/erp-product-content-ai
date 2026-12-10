"""Message parameters: the values behind a message, for any interface to word it (ADR 0010).

The domain keeps a technical ``message`` in English for logs and tests; the
screens build their own text from a code and these parameters.
"""

from __future__ import annotations

ParamValue = str | int | float
MessageParams = dict[str, ParamValue]

# Key of ``MessageParams`` that picks one wording among the cases of a code,
# e.g. ``lengths`` with ``{"case": "meta_empty"}``.
CASE = "case"


def message_code(code: str, params: MessageParams) -> str:
    """``code`` or ``code.case``: the key an interface translates."""
    case = params.get(CASE)
    return f"{code}.{case}" if case else code
