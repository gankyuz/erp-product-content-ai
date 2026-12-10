"""RN-03 — title format of channels that have one (marketplace, R01).

Severities follow how well R01 could confirm each rule:

- forbidden characters ``! $ ? _ { } ^ ¬ ¦`` (R01-A11, A12, confirmed): error;
- the same word more than ``max_word_repeats`` times, articles, prepositions and
  conjunctions aside, ignoring accents and case (R01-A11, confirmed): error;
- the whole title in capitals (R01-A14, old guides, not confirmed): warning.
"""

from __future__ import annotations

import re
from collections import Counter

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies.base import Policy
from erp_product_content_ai.domain.content.policies.text import FUNCTION_WORDS, fold
from erp_product_content_ai.domain.content.rules import TitleFormat
from erp_product_content_ai.domain.shared import CASE, MessageParams

_WORD = re.compile(r"[^\W\d_]+")


def _finding(
    severity: FindingSeverity, message: str, evidence: str, params: MessageParams
) -> ValidationFinding:
    return ValidationFinding(
        rule="RN-03",
        check="title_format",
        severity=severity,
        field="title",
        message=message,
        evidence=evidence,
        params=params,
    )


def check_title_format(fmt: TitleFormat) -> Policy:
    """RN-03: forbidden characters, repeated words and all capitals in the title."""

    def _check(_: Product, c: ContentDraft) -> list[ValidationFinding]:
        title = c.title
        out: list[ValidationFinding] = []
        forbidden = "".join(dict.fromkeys(ch for ch in title if ch in fmt.forbidden_chars))
        if forbidden:
            out.append(
                _finding(
                    FindingSeverity.ERROR,
                    f"title has forbidden characters for {c.channel}",
                    " ".join(forbidden),
                    {
                        CASE: "forbidden_chars",
                        "chars": " ".join(forbidden),
                        "channel": c.channel.value,
                    },
                )
            )
        words = [w for w in (fold(w) for w in _WORD.findall(title)) if w not in FUNCTION_WORDS]
        for word, n in Counter(words).items():
            if n > fmt.max_word_repeats:
                out.append(
                    _finding(
                        FindingSeverity.ERROR,
                        f"title repeats a word {n} times, max {fmt.max_word_repeats}",
                        word,
                        {
                            CASE: "repeated_word",
                            "word": word,
                            "count": n,
                            "max": fmt.max_word_repeats,
                        },
                    )
                )
        letters = [ch for ch in title if ch.isalpha()]
        if fmt.no_all_caps and len(letters) > 1 and all(ch.isupper() for ch in letters):
            out.append(
                _finding(
                    FindingSeverity.WARNING, "title is all in capitals", title, {CASE: "all_caps"}
                )
            )
        return out

    return _check
