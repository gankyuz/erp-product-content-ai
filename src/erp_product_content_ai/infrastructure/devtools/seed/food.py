"""What the synthetic emporium sells: café, mel e chocolate (T18, ADR 0012 §1).

Vocabulary from config/catalog.yaml (R09). Each `Group` keeps values that must
go together, so the clean catalog never contradicts itself:

- roast point and Agtron disc follow the final Annex IV of Portaria 570
  (R09-A34): clara 75/85/95, média 55/65, escura 25/35/45;
- the grind goes with the brew method (ASSUMPTION: no official source links
  them, R09 gaps);
- chocolate type goes with cocoa content, allergens, lactose and gluten
  (milk chocolate contains milk and lactose; a chocolate with cookies contains
  wheat and gluten; R09-A27, A28);
- the "café especial" proofs (ABIC Especial, BSCA seal with its score) appear
  only together (R09-A37, A38);
- regions and geographical indications: R09-A7 and A24 (only the indications
  the research names with their kind).

Brands, farms and certifiers are invented. Prices are plausible retail prices
in R$ for an emporium, chosen by hand (ASSUMPTION: no price research).
"""

from __future__ import annotations

from collections.abc import Mapping

from erp_product_content_ai.infrastructure.devtools.seed.kinds import Group, ProductKind

_GROSS = ("net_weight", 1.04, 1.15)
_NO_GLUTEN = "Não contém glúten"
_NONE: Group = {}

# --- Café ----------------------------------------------------------------------------

_ROAST: tuple[Group, ...] = (
    {"roast_level": "Clara", "roast_agtron": "85", "_roast": "torra clara"},
    {"roast_level": "Clara", "roast_agtron": "75", "_roast": "torra clara"},
    {"roast_level": "Média", "roast_agtron": "65", "_roast": "torra média"},
    {"roast_level": "Média", "roast_agtron": "55", "_roast": "torra média"},
    {"roast_level": "Escura", "roast_agtron": "45", "_roast": "torra escura"},
    {"roast_level": "Escura", "roast_agtron": "35", "_roast": "torra escura"},
)
_GRIND: tuple[Group, ...] = (
    {"grind": "Fina", "brew_method": "Espresso, moka", "_grind": "moagem fina"},
    {"grind": "Média", "brew_method": "Coado (filtro de papel ou pano)", "_grind": "moagem média"},
    {"grind": "Grossa", "brew_method": "Prensa francesa", "_grind": "moagem grossa"},
)
# Species with the regions where they are grown (R09-A1, A7, A24).
_ORIGIN: tuple[Group, ...] = (
    {
        "coffee_species": "100% arábica",
        "coffee_variety": "Bourbon amarelo",
        "origin_region": "Mantiqueira de Minas (MG)",
        "geographical_indication": "Mantiqueira de Minas (IP)",
        "altitude": "1100 a 1300 m",
    },
    {
        "coffee_species": "100% arábica",
        "coffee_variety": "Catuaí vermelho",
        "origin_region": "Cerrado Mineiro (MG)",
        "altitude": "900 a 1100 m",
    },
    {
        "coffee_species": "100% arábica",
        "coffee_variety": "Mundo Novo",
        "origin_region": "Alta Mogiana (SP)",
        "altitude": None,
    },
    {
        "coffee_species": "100% arábica",
        "coffee_variety": "Catuaí amarelo",
        "origin_region": "Chapada Diamantina (BA)",
        "altitude": "1000 a 1200 m",
    },
    {
        "coffee_species": "Predominantemente arábica",
        "coffee_variety": None,
        "origin_region": "Sul de Minas (MG)",
        "altitude": None,
    },
    {
        "coffee_species": "100% canéfora",
        "coffee_variety": None,
        "origin_region": "Rondônia (RO)",
        "altitude": None,
    },
)
_PROCESS: tuple[Group, ...] = tuple(
    {"processing_method": p}
    for p in ("Natural (via seca)", "Cereja descascado", "Despolpado", "Desmucilado")
)
_CUP: tuple[Group, ...] = (
    {
        "sensory_notes": "Chocolate, caramelo",
        "body": "Alta",
        "acidity": "Baixa",
        "sweetness": "Média-alta",
    },
    {
        "sensory_notes": "Frutas vermelhas, floral",
        "body": "Média",
        "acidity": "Alta",
        "sweetness": "Média",
    },
    {
        "sensory_notes": "Cítrico, mel",
        "body": "Média-baixa",
        "acidity": "Média-alta",
        "sweetness": "Média",
    },
    {
        "sensory_notes": "Castanha, cacau, tostado",
        "body": "Média-alta",
        "acidity": "Média-baixa",
        "sweetness": "Média",
    },
    {
        "sensory_notes": "Rapadura, baunilha",
        "body": "Média",
        "acidity": "Média",
        "sweetness": "Alta",
    },
    {
        "sensory_notes": "Amêndoa, frutado",
        "body": "Média",
        "acidity": "Média",
        "sweetness": "Média-alta",
    },
)
# Most coffees carry no quality certification; the proofs go together (R09-A37, A38).
_QUALITY: tuple[Group, ...] = (
    _NONE,
    _NONE,
    _NONE,
    {"coffee_quality_certification": "ABIC Gourmet"},
    {"coffee_quality_certification": "ABIC Especial"},
    {"coffee_quality_certification": "BSCA (selo nº 0427)", "sca_score": "84"},
)
_ORGANIC: tuple[Group, ...] = (
    _NONE,
    _NONE,
    _NONE,
    {"organic_certification": "Certificadora Serra Verde, SisOrg nº 1182"},
)
_COFFEE_COMMON = {
    "product_type": ("Café",),
    "gluten_statement": (_NO_GLUTEN,),
    "shelf_life": ("12 meses", "18 meses"),
    "harvest": ("2024/2025", "2025/2026"),
}
_COFFEE_PRICES = {250: (19.9, 49.9), 500: (34.9, 89.9), 1000: (59.9, 159.9)}
_COFFEE_BLURB = "Café {_roast}, {coffee_group}."

# --- Mel -------------------------------------------------------------------------------

_FLORAL: tuple[Group, ...] = (
    {
        "floral_origin": "Laranjeira",
        "honey_botanical_type": "Unifloral",
        "honey_color": "Âmbar extra claro",
        "sensory_notes": "Floral, doce",
        "_honey": "Mel de laranjeira",
    },
    {
        "floral_origin": "Eucalipto",
        "honey_botanical_type": "Unifloral",
        "honey_color": "Âmbar",
        "sensory_notes": "Caramelizado, cera",
        "_honey": "Mel de eucalipto",
    },
    {
        "floral_origin": "Flores silvestres",
        "honey_botanical_type": "Multifloral",
        "honey_color": "Âmbar claro",
        "sensory_notes": "Floral, frutal",
        "_honey": "Mel silvestre",
    },
    {
        "floral_origin": "Assa-peixe",
        "honey_botanical_type": "Unifloral",
        "honey_color": "Âmbar extra claro",
        "sensory_notes": "Floral, refrescante",
        "_honey": "Mel de assa-peixe",
    },
    {
        "floral_origin": "Aroeira",
        "honey_botanical_type": "Unifloral",
        "honey_color": "Âmbar escuro",
        "sensory_notes": "Caramelizado, melado de cana",
        "_honey": "Mel de aroeira",
    },
    {
        "floral_origin": "Cipó-uva",
        "honey_botanical_type": "Unifloral",
        "honey_color": "Âmbar claro",
        "sensory_notes": "Frutal, doce",
        "_honey": "Mel de cipó-uva",
    },
    {
        "floral_origin": "Bracatinga",
        "honey_botanical_type": "Melato",
        "honey_color": "Âmbar escuro",
        "sensory_notes": "Caramelizado, melado de cana",
        "_honey": "Melato de bracatinga",
    },
)
_PRESENTATION: tuple[Group, ...] = (
    {"honey_presentation": "Líquido", "_state": ""},
    {"honey_presentation": "Líquido", "_state": ""},
    {"honey_presentation": "Cremoso", "_state": " cremoso"},
    {"honey_presentation": "Cristalizado", "_state": " cristalizado"},
    {"honey_presentation": "Com pedaços de favo", "_state": " com favo"},
)
# Honey indications from the research search (R09-A24, "busca").
_HONEY_REGION: tuple[Group, ...] = (
    {"origin_region": "Pantanal (MS)", "geographical_indication": "Pantanal (IP)"},
    {"origin_region": "Ortigueira (PR)", "geographical_indication": "Ortigueira (DO)"},
    {"origin_region": "Sul de Minas (MG)"},
    {"origin_region": "Oeste do Paraná (PR)"},
    {"origin_region": "Sertão do Piauí (PI)"},
)
_SEAL: tuple[Group, ...] = (_NONE, _NONE, _NONE, {"artisanal_seal": "Sim"})
_HONEY_PRICES = {250: (19.9, 39.9), 500: (29.9, 64.9), 1000: (49.9, 109.9)}

# --- Chocolate -------------------------------------------------------------------------

_MILK_INGREDIENTS = (
    "Açúcar, manteiga de cacau, leite em pó integral, massa de cacau, "
    "emulsificante lecitina de soja"
)
_WHITE_INGREDIENTS = (
    "Açúcar, manteiga de cacau, leite em pó integral, emulsificante lecitina de soja"
)
_DARK_INGREDIENTS = "Massa de cacau, açúcar, manteiga de cacau, emulsificante lecitina de soja"
_BAR: tuple[Group, ...] = (
    {
        "chocolate_type": "Chocolate ao leite",
        "cocoa_percentage": "40%",
        "allergens": "Leite, soja",
        "allergens_may_contain": "Amendoim, avelã",
        "lactose_statement": "Sim",
        "gluten_statement": _NO_GLUTEN,
        "ingredients": _MILK_INGREDIENTS,
    },
    {
        "chocolate_type": "Chocolate ao leite",
        "cocoa_percentage": "45%",
        "allergens": "Leite, soja, avelã",
        "lactose_statement": "Sim",
        "gluten_statement": _NO_GLUTEN,
        "ingredients": _MILK_INGREDIENTS + ", avelã",
        "_extra": " com avelã",
    },
    {
        "chocolate_type": "Chocolate ao leite",
        "cocoa_percentage": "35%",
        "allergens": "Leite, soja, trigo",
        "lactose_statement": "Sim",
        "gluten_statement": "Contém glúten",
        "ingredients": _MILK_INGREDIENTS + ", biscoito de trigo",
        "_extra": " com biscoito",
    },
    {
        "chocolate_type": "Chocolate meio amargo",
        "cocoa_percentage": "55%",
        "allergens": "Soja",
        "allergens_may_contain": "Leite",
        "lactose_statement": "Não",
        "gluten_statement": _NO_GLUTEN,
        "ingredients": _DARK_INGREDIENTS,
    },
    {
        "chocolate_type": "Chocolate amargo",
        "cocoa_percentage": "70%",
        "allergens": "Soja",
        "allergens_may_contain": "Leite, castanhas",
        "lactose_statement": "Não",
        "gluten_statement": _NO_GLUTEN,
        "ingredients": _DARK_INGREDIENTS,
    },
    {
        "chocolate_type": "Chocolate amargo",
        "cocoa_percentage": "80%",
        "allergens": "Soja",
        "allergens_may_contain": "Leite",
        "lactose_statement": "Não",
        "gluten_statement": _NO_GLUTEN,
        "ingredients": _DARK_INGREDIENTS,
    },
    {
        "chocolate_type": "Chocolate branco",
        "cocoa_percentage": "30%",
        "allergens": "Leite, soja",
        "lactose_statement": "Sim",
        "gluten_statement": _NO_GLUTEN,
        "ingredients": _WHITE_INGREDIENTS,
    },
)
# Name parts: the type as written in the name, and what comes after the cocoa content.
_BAR = tuple({"_bar": g["chocolate_type"], "_extra": "", **g} for g in _BAR)
_COCOA_ORIGIN: tuple[Group, ...] = tuple(
    {"cocoa_origin": o}
    for o in ("Sul da Bahia (BA)", "Tomé-Açu (PA)", "Linhares (ES)", "Rondônia (RO)")
)
_CHOCOLATE_PRICES = {80: (8.9, 19.9), 100: (11.9, 29.9), 150: (16.9, 39.9)}

# Invented brand names (no real brand intended).
_COFFEE_BRANDS = ("Grão Mineiro", "Torra da Serra", "Fazenda Água Limpa", "Café Vale Alto")
_HONEY_BRANDS = ("Apiário Flor do Campo", "Mel da Chapada", "Sítio Boa Vista")
_CHOCOLATE_BRANDS = ("Cacau da Serra", "Tabuleta Cacau", "Casa Theobroma")

FOOD_KINDS: tuple[ProductKind, ...] = (
    ProductKind(
        "alimentos",
        "Café {_roast} em grãos {net_weight}",
        (19.9, 159.9),
        (_COFFEE_BLURB, "Café em grãos de {_roast}, para moer na hora."),
        {**_COFFEE_COMMON, "coffee_group": ("Torrado em grão",), "net_weight": (250, 500, 1000)},
        groups=(_ROAST, _ORIGIN, _PROCESS, _CUP, _QUALITY, _ORGANIC),
        brands=_COFFEE_BRANDS,
        derived={"weight": _GROSS},
        forms={"coffee_group": {"Torrado em grão": "torrado em grão"}},
        price_by_weight=_COFFEE_PRICES,
    ),
    ProductKind(
        "alimentos",
        "Café {_roast} {_grind} {net_weight}",
        (19.9, 89.9),
        (_COFFEE_BLURB, "Café torrado e moído, {_grind}."),
        {**_COFFEE_COMMON, "coffee_group": ("Torrado e moído",), "net_weight": (250, 500)},
        groups=(_ROAST, _GRIND, _ORIGIN, _PROCESS, _CUP, _QUALITY, _ORGANIC),
        brands=_COFFEE_BRANDS,
        derived={"weight": _GROSS},
        forms={"coffee_group": {"Torrado e moído": "torrado e moído"}},
        price_by_weight=_COFFEE_PRICES,
    ),
    ProductKind(
        "alimentos",
        "Café descafeinado {_roast} {_grind} {net_weight}",
        (24.9, 69.9),
        ("Café descafeinado torrado e moído, {_roast}.",),
        {
            **_COFFEE_COMMON,
            "coffee_group": ("Torrado e moído",),
            "is_decaffeinated": ("Sim",),
            "net_weight": (250,),
        },
        groups=(_ROAST[2:], _GRIND, _ORIGIN[:4], _CUP),
        brands=_COFFEE_BRANDS,
        share=0.3,
        derived={"weight": _GROSS},
        price_by_weight={250: (24.9, 69.9)},
    ),
    ProductKind(
        "alimentos",
        "{_honey}{_state} {net_weight}",
        (19.9, 109.9),
        ("{_honey} em pote de vidro.", "{_honey}, florada {floral_origin}."),
        {
            "product_type": ("Mel",),
            "net_weight": (250, 500, 1000),
            "shelf_life": ("24 meses",),
            "gluten_statement": (_NO_GLUTEN,),
            "honey_extraction": ("Centrifugado", "Centrifugado", "Prensado", "Escorrido"),
            "ingredients": ("Mel",),
        },
        groups=(_FLORAL, _PRESENTATION, _HONEY_REGION, _SEAL, _ORGANIC),
        brands=_HONEY_BRANDS,
        share=1.6,
        derived={"weight": _GROSS},
        price_by_weight=_HONEY_PRICES,
    ),
    ProductKind(
        "alimentos",
        "{_bar} {cocoa_percentage} cacau{_extra} {net_weight}",
        (8.9, 39.9),
        ("{_bar} em barra, com {cocoa_percentage} de cacau.",),
        {
            "product_type": ("Chocolate",),
            "net_weight": (80, 100, 150),
            "shelf_life": ("10 meses", "12 meses"),
        },
        groups=(_BAR, _COCOA_ORIGIN, _ORGANIC),
        brands=_CHOCOLATE_BRANDS,
        share=1.6,
        derived={"weight": _GROSS},
        price_by_weight=_CHOCOLATE_PRICES,
    ),
)

FOOD_BRANDS: Mapping[str, tuple[str, ...]] = {
    "alimentos": _COFFEE_BRANDS + _HONEY_BRANDS + _CHOCOLATE_BRANDS,
}
