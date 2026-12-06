"""RN-03 on the marketplace (R01): title format and the total size of the bullets."""

from __future__ import annotations

import pytest

from erp_product_content_ai.domain.content import ChannelRules, TitleFormat
from erp_product_content_ai.domain.content.policies import check_lengths
from erp_product_content_ai.domain.content.policies.title_format import check_title_format
from erp_product_content_ai.domain.shared import Channel
from tests.builders import a_draft, a_product


def _marketplace_format(channels: ChannelRules) -> TitleFormat:
    fmt = channels.channels[Channel.MARKETPLACE].title_format
    assert fmt is not None
    return fmt


def _title(channels: ChannelRules, title: str) -> list[tuple[str, str]]:
    mug = a_product().build()
    draft = a_draft().for_product(mug).on_channel(Channel.MARKETPLACE).build()
    draft = draft.model_copy(update={"title": title})
    findings = check_title_format(_marketplace_format(channels))(mug, draft)
    assert all(f.rule == "RN-03" and f.field == "title" for f in findings)
    return [(f.severity.value, f.evidence or "") for f in findings]


def test_rn03_clean_marketplace_title_passes(channels: ChannelRules) -> None:
    assert _title(channels, "Caneca de cerâmica Aurora azul 350 ml") == []


@pytest.mark.parametrize("char", list("!$?_{}^¬¦"))
def test_rn03_forbidden_character_in_the_title_is_an_error(
    channels: ChannelRules, char: str
) -> None:
    assert _title(channels, f"Caneca Aurora{char}") == [("error", char)]


def test_rn03_word_repeated_more_than_twice_is_an_error(channels: ChannelRules) -> None:
    # Accents and case ignored; articles and prepositions do not count (R01-A11).
    title = "Caneca Aurora caneca de café e CANECA de chá de cerâmica"
    assert _title(channels, title) == [("error", "caneca")]
    assert _title(channels, "Caneca Aurora e caneca de chá de cerâmica de mesa") == []


def test_rn03_title_all_in_capitals_is_a_warning(channels: ChannelRules) -> None:
    assert _title(channels, "CANECA AURORA 350 ML") == [("warning", "CANECA AURORA 350 ML")]
    assert _title(channels, "Caneca AURORA 350 ml") == []  # a brand in capitals is fine


def test_rn03_bullets_above_the_total_are_an_error(channels: ChannelRules) -> None:
    mug = a_product().build()
    limits = channels.channels[Channel.MARKETPLACE]
    assert limits.bullets_total_max == 1000  # R01-A13
    draft = a_draft().for_product(mug).on_channel(Channel.MARKETPLACE).build()
    fits = draft.model_copy(update={"bullets": ["x" * 250] * 4})
    assert check_lengths(channels)(mug, fits) == []
    too_long = draft.model_copy(update={"bullets": ["x" * 250] * 4 + ["y"]})
    [finding] = check_lengths(channels)(mug, too_long)
    assert (finding.field, finding.severity.value) == ("bullets", "error")
    assert "1001" in finding.message


def test_rn03_only_the_marketplace_has_title_format_and_bullet_total(
    channels: ChannelRules,
) -> None:
    for channel in (Channel.SITE, Channel.EMAIL):
        assert channels.channels[channel].title_format is None
        assert channels.channels[channel].bullets_total_max is None
