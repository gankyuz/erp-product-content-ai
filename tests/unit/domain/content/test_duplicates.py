"""R03: the same meta description on different SKUs is a warning (not an error)."""

from __future__ import annotations

from erp_product_content_ai.domain.content import ContentDraft, FindingSeverity
from erp_product_content_ai.domain.content.policies import check_duplicate_meta_descriptions
from erp_product_content_ai.domain.shared import Channel
from tests.builders import a_draft, a_product


def _draft(sku: str, meta: str, channel: Channel = Channel.SITE) -> ContentDraft:
    product = a_product().with_sku(sku).build()
    return (
        a_draft()
        .for_product(product)
        .on_channel(channel)
        .with_text("meta_description", meta)
        .build()
    )


def test_rn03_same_meta_description_on_two_skus_is_a_warning_on_both() -> None:
    a = _draft("SKU-A", "Caneca de cerâmica azul com 350 ml para o dia a dia.")
    b = _draft("SKU-B", "  caneca de ceramica azul com 350 ml   para o dia a dia ")
    c = _draft("SKU-C", "Prato fundo de cerâmica branca com 22 cm.")
    found = check_duplicate_meta_descriptions([a, b, c])

    assert set(found) == {("SKU-A", Channel.SITE), ("SKU-B", Channel.SITE)}
    [finding] = found[("SKU-A", Channel.SITE)]
    assert finding.severity == FindingSeverity.WARNING
    assert (finding.rule, finding.field) == ("RN-03", "meta_description")
    assert "SKU-B" in finding.message
    assert finding.evidence == a.meta_description


def test_rn03_same_sku_on_other_channels_and_empty_metas_are_not_duplicates() -> None:
    meta = "Caneca de cerâmica azul com 350 ml para o dia a dia."
    drafts = [
        _draft("SKU-A", meta, Channel.SITE),
        _draft("SKU-A", meta, Channel.EMAIL),
        _draft("SKU-B", "", Channel.SITE),
        _draft("SKU-C", "", Channel.SITE),
    ]
    assert check_duplicate_meta_descriptions(drafts) == {}
