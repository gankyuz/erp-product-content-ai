"""RN-02 — every material named in the text exists in the source data.

Conservative by design: only the materials of a short, explicit list are
recognized, and a material counts as present when the product name or any
attribute value (``material``, ``composition``, ``model``...) names it. A
material of the list that is in none of them is an error ("porcelana" for a
mug registered as ceramic). Words outside the list are never flagged: the
fidelity judge sees the rest (ADR 0006).

ASSUMPTION: the list, the spelling variants and the "kind of" relations below
are the project's choice, without a research source. Left out on purpose:
words that are also common non-material words once accents are ignored or in
everyday Portuguese ("lã" = "lá", "cobre" = verb, "ferro", "papel", "cristal").
"""

from __future__ import annotations

from dataclasses import dataclass

from erp_product_content_ai.domain.catalog import Product
from erp_product_content_ai.domain.content.draft import ContentDraft
from erp_product_content_ai.domain.content.findings import FindingSeverity, ValidationFinding
from erp_product_content_ai.domain.content.policies.text import find_any


@dataclass(frozen=True)
class Material:
    name: str
    words: tuple[str, ...]  # spellings matched in the text (accents and case ignored)
    # More specific materials that make this general word true: a porcelain mug is
    # a ceramic one, a polypropylene bottle is a plastic one.
    general_for: tuple[str, ...] = ()


KNOWN_MATERIALS: tuple[Material, ...] = (
    Material("cerâmica", ("cerâmica", "cerâmicas", "cerâmico", "cerâmicos"), ("porcelana",)),
    Material("porcelana", ("porcelana",)),
    Material("vidro", ("vidro", "vidros")),
    Material(
        "plástico",
        ("plástico", "plásticos", "plástica"),
        ("polipropileno", "polietileno", "tritan", "acrílico"),
    ),
    Material("polipropileno", ("polipropileno",)),
    Material("polietileno", ("polietileno",)),
    Material("tritan", ("tritan",)),
    Material("acrílico", ("acrílico", "acrílica")),
    Material("silicone", ("silicone",)),
    Material("aço inox", ("aço inox", "aço inoxidável", "inox", "inoxidável")),
    Material("alumínio", ("alumínio",)),
    Material("ferro fundido", ("ferro fundido",)),
    Material("madeira", ("madeira",)),
    Material("bambu", ("bambu",)),
    Material("couro", ("couro",)),
    Material("algodão", ("algodão",)),
    Material("poliéster", ("poliéster",)),
    Material("elastano", ("elastano",)),
    Material("viscose", ("viscose",)),
    Material("linho", ("linho",)),
    Material("seda", ("seda",)),
    Material("poliamida", ("poliamida", "nylon", "náilon")),
)
_BY_NAME = {m.name: m for m in KNOWN_MATERIALS}


def _in_source(material: Material, source: str) -> bool:
    if find_any(material.words, source) is not None:
        return True
    return any(find_any(_BY_NAME[n].words, source) is not None for n in material.general_for)


def check_materials_in_source(p: Product, c: ContentDraft) -> list[ValidationFinding]:
    """RN-02: a known material named in the text must be in the name or attributes."""
    source = "\n".join([p.name, *(str(a.value) for a in p.attributes)])
    text = c.all_text()
    out: list[ValidationFinding] = []
    for material in KNOWN_MATERIALS:
        found = find_any(material.words, text)
        if found is not None and not _in_source(material, source):
            out.append(
                ValidationFinding(
                    rule="RN-02",
                    check="materials_in_source",
                    severity=FindingSeverity.ERROR,
                    message=f"material {material.name!r} is not in the product data",
                    evidence=found,
                    params={"material": material.name},
                )
            )
    return out
