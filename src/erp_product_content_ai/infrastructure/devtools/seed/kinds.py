"""What the synthetic store sells: product kinds per category, fictitious brands, prices.

Every attribute key here is a key of config/catalog.yaml; the generator checks
that each category in the catalog has kinds and that every kind can fill the
category's required attributes.

Brands are invented for this project. Prices are plausible retail prices in
R$ for a Brazilian online store, chosen by hand (ASSUMPTION: no price research).
Measures are written in the canonical unit of config/catalog.yaml (cm, g, ml).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

Option = str | int
# A coherent group of values chosen together. None = the attribute is left out
# for that choice; keys starting with "_" only feed the product name.
Group = Mapping[str, Option | None]


@dataclass(frozen=True)
class ProductKind:
    """A kind of product and the attribute values it can take.

    - `name` and `blurbs` are `str.format` templates over attribute keys; the
      brand is appended to the name by the generator.
    - `options`: attribute key -> choices (measures are numbers in the canonical unit).
    - `presets`: groups of values that must go together (e.g. material and
      composition), so clean products never contradict themselves.
    - `multi`: variant attributes that take several values, with (min, max).
      Sizes are picked as a contiguous run of `options["size"]`.
    - `derived`: key -> (source key, min factor, max factor), e.g. gross weight
      from net weight, so that weight >= net weight on clean products.
    - `forms`: how a value appears inside the name (grammatical agreement).
    - `groups`: independent sets of coherent choices (T18); one `Group` of each
      set is picked, e.g. chocolate type with its cocoa content, allergens and
      lactose, or roast point with its Agtron disc.
    - `price_by_weight`: price range per net weight (g), when it depends on it.
    - `brands`: brands of this kind, when the category's brands do not fit it
      (a beekeeper does not sell coffee).
    - `share`: relative weight when drawing a kind of the category.
    """

    category: str
    name: str
    price: tuple[float, float]
    blurbs: tuple[str, ...]
    options: Mapping[str, tuple[Option, ...]] = field(default_factory=dict)
    presets: tuple[Mapping[str, Option], ...] = ()
    multi: Mapping[str, tuple[int, int]] = field(default_factory=dict)
    derived: Mapping[str, tuple[str, float, float]] = field(default_factory=dict)
    forms: Mapping[str, Mapping[str, str]] = field(default_factory=dict)
    groups: tuple[tuple[Group, ...], ...] = ()
    price_by_weight: Mapping[int, tuple[float, float]] = field(default_factory=dict)
    brands: tuple[str, ...] = ()  # empty = the category's brands (BRANDS)
    share: float = 1.0  # how often the kind is drawn within its category


_FEM = {"Masculino": "masculina", "Feminino": "feminina", "Unissex": "unissex"}
_MASC = {"Masculino": "masculino", "Feminino": "feminino", "Unissex": "unissex"}
_GENDERS: tuple[Option, ...] = ("Masculino", "Feminino", "Unissex")
_CARE: tuple[Option, ...] = ("Lavar à máquina com água fria", "Lavar à mão; não usar alvejante")
_GROSS = ("net_weight", 1.04, 1.15)  # packaging: gross weight a bit above net weight
_BOTTLE = ("net_volume", 1.0, 1.15)  # container capacity >= net volume

KINDS: tuple[ProductKind, ...] = (
    # --- Casa e cozinha -------------------------------------------------
    ProductKind(
        "cozinha",
        "Caneca de {material} {capacity}",
        (24.9, 69.9),
        ("Caneca de {material} para café, chá e outras bebidas quentes.",),
        {
            "material": ("Cerâmica", "Porcelana", "Vidro", "Ágata"),
            "capacity": (300, 350, 400, 450),
            "color": ("Branco", "Preto", "Azul", "Verde", "Terracota"),
        },
    ),
    ProductKind(
        "cozinha",
        # ASSUMPTION: the pan diameter is stored as "Largura" (catalog has no diameter).
        "Panela de {material} {width}",
        (89.9, 649.9),
        ("Panela de {material} com tampa, para arroz, feijão, molhos e massas.",),
        {
            "material": ("Alumínio", "Inox", "Ferro fundido", "Cerâmica"),
            "width": (16, 20, 24, 28),
            "color": ("Preto", "Vermelho", "Grafite", "Cobre"),
            "weight": (1200, 1800, 2600, 3400),
        },
    ),
    ProductKind(
        "cozinha",
        "Garrafa térmica de {material} {capacity}",
        (49.9, 189.9),
        ("Garrafa térmica de {material} para café, chá ou água.",),
        {
            "material": ("Inox", "Plástico", "Vidro"),
            "capacity": (500, 750, 1000, 1800),
            "color": ("Preto", "Branco", "Azul", "Vermelho"),
        },
    ),
    ProductKind(
        "cozinha",
        "Tábua de corte de {material} {length} x {width}",
        (34.9, 159.9),
        ("Tábua de corte de {material} para carnes, legumes e pães.",),
        {
            "material": ("Bambu", "Madeira teca", "Polietileno"),
            "length": (30, 35, 40, 45),
            "width": (20, 25, 30),
        },
    ),
    ProductKind(
        "cozinha",
        "Pote hermético de {material} {capacity}",
        (19.9, 79.9),
        ("Pote de {material} com tampa hermética, para guardar alimentos.",),
        {"material": ("Vidro", "Plástico"), "capacity": (350, 640, 1050, 1520)},
    ),
    # --- Moda: variants by color and size (R04-A8) ------------------------
    ProductKind(
        "moda",
        "Camiseta básica {gender} {composition}",
        (39.9, 89.9),
        ("Camiseta básica de malha, gola careca e modelagem regular.",),
        {
            "gender": _GENDERS,
            "size": ("PP", "P", "M", "G", "GG", "XGG"),
            "color": ("Branco", "Preto", "Azul-marinho", "Cinza mescla", "Verde-musgo"),
            "care_instructions": _CARE,
        },
        presets=(
            {"material": "Malha", "composition": "100% algodão"},
            {"material": "Malha", "composition": "50% algodão e 50% poliéster"},
        ),
        multi={"color": (2, 3), "size": (3, 5)},
        forms={"gender": _FEM},
    ),
    ProductKind(
        "moda",
        "Calça jeans {gender} corte reto",
        (119.9, 249.9),
        ("Calça jeans com cinco bolsos e fechamento por zíper e botão.",),
        {
            "gender": _GENDERS,
            "size": ("36", "38", "40", "42", "44", "46", "48"),
            "color": ("Azul claro", "Azul médio", "Azul escuro", "Preto"),
            "care_instructions": _CARE,
        },
        presets=(
            {"material": "Jeans", "composition": "98% algodão e 2% elastano"},
            {"material": "Jeans", "composition": "100% algodão"},
        ),
        multi={"color": (2, 3), "size": (4, 5)},
        forms={"gender": _FEM},
    ),
    ProductKind(
        "moda",
        "Vestido midi de {material}",
        (129.9, 299.9),
        ("Vestido midi de {material}, com alças largas e caimento leve.",),
        {
            "gender": ("Feminino",),
            "size": ("PP", "P", "M", "G", "GG"),
            "color": ("Preto", "Terracota", "Verde-oliva", "Estampado floral"),
        },
        presets=(
            {"material": "Viscose", "composition": "100% viscose"},
            {"material": "Linho", "composition": "100% linho"},
            {"material": "Malha", "composition": "95% poliéster e 5% elastano"},
        ),
        multi={"color": (2, 3), "size": (3, 4)},
    ),
    ProductKind(
        "moda",
        "Tênis casual {gender} de {material}",
        (149.9, 399.9),
        ("Tênis casual de {material}, com cadarço e palmilha acolchoada.",),
        {
            "gender": _GENDERS,
            "size": ("34", "35", "36", "37", "38", "39", "40", "41", "42", "43", "44"),
            "color": ("Branco", "Preto", "Caramelo", "Azul-marinho"),
        },
        presets=(
            {"material": "Lona", "composition": "Cabedal em lona de algodão; solado de borracha"},
            {
                "material": "Couro sintético",
                "composition": "Cabedal em poliuretano; solado de borracha",
            },
            {"material": "Couro", "composition": "Cabedal em couro bovino; solado de borracha"},
        ),
        multi={"color": (2, 2), "size": (4, 6)},
        forms={"gender": _MASC},
    ),
    ProductKind(
        "moda",
        "Moletom {gender} com capuz",
        (119.9, 259.9),
        ("Moletom com capuz, bolso canguru e punhos em ribana.",),
        {
            "gender": _GENDERS,
            "size": ("P", "M", "G", "GG", "XGG"),
            "color": ("Preto", "Cinza mescla", "Bege", "Verde-musgo"),
            "care_instructions": _CARE,
        },
        presets=(
            {"material": "Moletom flanelado", "composition": "50% algodão e 50% poliéster"},
            {"material": "Moletom peluciado", "composition": "80% algodão e 20% poliéster"},
        ),
        multi={"color": (2, 3), "size": (3, 5)},
        forms={"gender": _MASC},
    ),
    # --- Cosméticos -------------------------------------------------------
    ProductKind(
        "cosmeticos",
        "Batom cremoso {color}",
        (24.9, 69.9),
        ("Batom de textura cremosa e aplicação uniforme.",),
        {"color": ("Vermelho", "Nude", "Rosa", "Vinho", "Coral"), "net_weight": (3, 4)},
    ),
    ProductKind(
        "cosmeticos",
        "Base líquida matte {net_volume}",
        (39.9, 129.9),
        ("Base líquida de acabamento matte e cobertura média.",),
        {"net_volume": (30, 35, 40)},
        derived={"capacity": _BOTTLE},
    ),
    ProductKind(
        "cosmeticos",
        "Máscara para cílios preta {net_weight}",
        (29.9, 89.9),
        ("Máscara para cílios com escova de cerdas curvas.",),
        {"net_weight": (8, 9, 10)},
    ),
    ProductKind(
        "cosmeticos",
        "Loção hidratante corporal {net_volume}",
        (24.9, 79.9),
        ("Loção hidratante corporal com fragrância suave.",),
        {"net_volume": (200, 250, 400)},
        derived={"capacity": _BOTTLE},
    ),
    ProductKind(
        "cosmeticos",
        "Esmalte cremoso {color} {net_volume}",
        (6.9, 19.9),
        ("Esmalte de acabamento cremoso.",),
        {"color": ("Vermelho", "Nude", "Rosa", "Vinho", "Branco"), "net_volume": (8, 9, 10)},
    ),
    # --- Higiene pessoal --------------------------------------------------
    ProductKind(
        "higiene_pessoal",
        "Sabonete em barra {net_weight}",
        (2.9, 9.9),
        ("Sabonete em barra com fragrância suave, para o banho diário.",),
        {"net_weight": (85, 90, 120)},
        derived={"weight": _GROSS},
    ),
    ProductKind(
        "higiene_pessoal",
        "Shampoo uso diário {net_volume}",
        (14.9, 49.9),
        ("Shampoo para uso diário, para todos os tipos de cabelo.",),
        {"net_volume": (300, 350, 400, 1000)},
        derived={"capacity": _BOTTLE},
    ),
    ProductKind(
        "higiene_pessoal",
        "Creme dental menta {net_weight}",
        (3.9, 14.9),
        ("Creme dental com sabor de menta.",),
        {"net_weight": (70, 90, 180)},
        derived={"weight": _GROSS},
    ),
    ProductKind(
        "higiene_pessoal",
        "Desodorante aerossol {net_volume}",
        (12.9, 29.9),
        ("Desodorante aerossol com fragrância fresca.",),
        {"net_volume": (150, 200)},
        derived={"capacity": _BOTTLE},
    ),
    # --- Perfumaria -------------------------------------------------------
    ProductKind(
        "perfumaria",
        "Eau de parfum {gender} {net_volume}",
        (149.9, 699.9),
        ("Eau de parfum com notas amadeiradas e cítricas.",),
        {"gender": _GENDERS, "net_volume": (30, 50, 75, 100)},
        derived={"capacity": _BOTTLE},
        forms={"gender": _MASC},
    ),
    ProductKind(
        "perfumaria",
        "Deo colônia {net_volume}",
        (59.9, 189.9),
        ("Deo colônia de fragrância floral, para uso diário.",),
        {"net_volume": (100, 150, 250)},
        derived={"capacity": _BOTTLE},
    ),
    ProductKind(
        "perfumaria",
        "Body splash {net_volume}",
        (29.9, 79.9),
        ("Body splash de fragrância leve.",),
        {"net_volume": (200, 250)},
        derived={"capacity": _BOTTLE},
    ),
    # --- Outros alimentos (fora do foco, ADR 0012; só no perfil multicategoria) ---
    ProductKind(
        "alimentos_outros",
        "Azeite de oliva extravirgem {net_volume}",
        (29.9, 99.9),
        ("Azeite de oliva extravirgem em garrafa de vidro escuro.",),
        {
            "product_type": ("Azeite",),
            "net_volume": (250, 500, 750),
            "shelf_life": ("18 meses", "24 meses"),
            "gluten_statement": ("Não contém glúten",),
            # ASSUMPTION: synthetic; R09 does not cover olive oil.
            "allergens_may_contain": ("Soja", "Amendoim"),
        },
        derived={"capacity": _BOTTLE},
    ),
    ProductKind(
        "alimentos_outros",
        "Granola tradicional {net_weight}",
        (12.9, 39.9),
        ("Granola com aveia, castanhas e uvas-passas.",),
        {
            "product_type": ("Granola",),
            "net_weight": (300, 800, 1000),
            "shelf_life": ("6 meses", "9 meses"),
            "gluten_statement": ("Contém glúten",),
            "allergens": ("Aveia, castanha-de-caju", "Aveia, trigo, castanha-do-pará"),
            "ingredients": ("Aveia em flocos, mel, castanhas e uvas-passas",),
        },
        derived={"weight": _GROSS},
    ),
    # --- Suplementos alimentares (no health claims: config/blocked_terms.yaml) ---
    ProductKind(
        "suplementos",
        "Whey protein concentrado {net_weight}",
        (89.9, 289.9),
        ("Suplemento alimentar em pó à base de proteína do soro do leite.",),
        {"net_weight": (450, 900, 1800)},
        derived={"weight": _GROSS},
    ),
    ProductKind(
        "suplementos",
        "Creatina monoidratada {net_weight}",
        (49.9, 189.9),
        ("Suplemento alimentar de creatina monoidratada em pó.",),
        {"net_weight": (150, 300, 500)},
        derived={"weight": _GROSS},
    ),
    ProductKind(
        "suplementos",
        "Colágeno hidrolisado em pó {net_weight}",
        (49.9, 129.9),
        ("Suplemento alimentar de colágeno hidrolisado em pó, sabor neutro.",),
        {"net_weight": (250, 300)},
        derived={"weight": _GROSS},
    ),
    ProductKind(
        "suplementos",
        "Albumina em pó {net_weight}",
        (39.9, 99.9),
        ("Suplemento alimentar de albumina em pó.",),
        {"net_weight": (500, 1000)},
        derived={"weight": _GROSS},
    ),
    # --- Infantil ---------------------------------------------------------
    ProductKind(
        "infantil",
        "Mochila infantil de {material} {height}",
        (79.9, 199.9),
        ("Mochila infantil com alças acolchoadas e bolso frontal.",),
        {
            "material": ("Poliéster", "Nylon"),
            "height": (30, 35, 40),
            "age_range": ("A partir de 3 anos", "A partir de 5 anos"),
            "color": ("Azul", "Rosa", "Verde", "Amarelo"),
        },
    ),
    ProductKind(
        "infantil",
        "Toalha de banho infantil com capuz {length} x {width}",
        (39.9, 99.9),
        ("Toalha de banho infantil de {material}, com capuz.",),
        {
            "material": ("Algodão",),
            "length": (100, 120),
            "width": (70, 80),
            "age_range": ("0 a 3 anos", "0 a 6 anos"),
        },
    ),
    ProductKind(
        "infantil",
        "Lancheira térmica infantil {capacity}",
        (49.9, 129.9),
        ("Lancheira térmica com alça de mão e compartimento interno.",),
        {
            "material": ("Poliéster", "Nylon"),
            "capacity": (2500, 3000, 4000),
            "age_range": ("A partir de 3 anos", "A partir de 6 anos"),
        },
    ),
    # --- Alimentação infantil e acessórios de amamentação -------------------
    ProductKind(
        "infantil_nbcal",
        "Mamadeira de {material} {capacity}",
        (29.9, 89.9),
        ("Mamadeira de {material} com bico de silicone.",),
        {"material": ("Polipropileno", "Vidro"), "capacity": (150, 240, 300)},
    ),
    ProductKind(
        "infantil_nbcal",
        "Chupeta de {material} {age_range}",
        (14.9, 39.9),
        ("Chupeta de {material} com escudo arejado.",),
        {"material": ("Silicone", "Látex"), "age_range": ("0 a 6 meses", "6 a 18 meses")},
    ),
    ProductKind(
        "infantil_nbcal",
        "Bico de mamadeira de {material} {age_range}",
        (12.9, 34.9),
        ("Bico de mamadeira de {material}, embalagem com 2 unidades.",),
        {"material": ("Silicone", "Látex"), "age_range": ("0 a 6 meses", "6 a 18 meses")},
    ),
    ProductKind(
        "infantil_nbcal",
        "Extrator de leite manual {capacity}",
        (79.9, 199.9),
        ("Extrator de leite materno manual, com frasco coletor.",),
        {"material": ("Polipropileno",), "capacity": (150, 180)},
    ),
    # --- Brinquedos ---------------------------------------------------------
    ProductKind(
        "brinquedos",
        "Blocos de montar de {material}",
        (59.9, 249.9),
        ("Blocos de montar de {material} para criar construções.",),
        {
            "material": ("Plástico", "Madeira"),
            "age_range": ("A partir de 3 anos", "A partir de 6 anos"),
            "weight": (500, 800, 1200),
        },
    ),
    ProductKind(
        "brinquedos",
        "Quebra-cabeça {width} x {height}",
        (39.9, 119.9),
        ("Quebra-cabeça de papelão com peças encaixáveis.",),
        {
            "material": ("Papelão",),
            "width": (50, 60, 70),
            "height": (35, 40, 50),
            "age_range": ("A partir de 8 anos", "A partir de 12 anos"),
        },
    ),
    ProductKind(
        "brinquedos",
        "Boneca de {material} {height}",
        (59.9, 229.9),
        ("Boneca de {material} com roupa removível.",),
        {
            "material": ("Vinil", "Pano"),
            "height": (30, 40, 45),
            "age_range": ("A partir de 3 anos",),
        },
    ),
    ProductKind(
        "brinquedos",
        "Pelúcia de urso {height}",
        (39.9, 159.9),
        ("Urso de pelúcia com olhos bordados.",),
        {
            "material": ("Poliéster",),
            "height": (20, 30, 40, 60),
            "age_range": ("A partir de 3 anos",),
        },
    ),
    ProductKind(
        "brinquedos",
        "Carrinho de fricção de {material} {length}",
        (24.9, 89.9),
        ("Carrinho de fricção: basta empurrar para trás e soltar.",),
        {
            "material": ("Plástico", "Metal"),
            "length": (12, 15, 20),
            "age_range": ("A partir de 3 anos",),
        },
    ),
)

# Invented brand names (no real brand intended).
BRANDS: Mapping[str, tuple[str, ...]] = {
    "cozinha": ("Casa Aurora", "Ferro & Brasa", "Utilità Casa", "Bom Preparo", "Panelaria Serrana"),
    "moda": ("Trama Urbana", "Linho & Prosa", "Brisa do Sul", "Passo Leve", "Algodoaria"),
    "cosmeticos": ("Bela Íris", "Pele Viva", "Jardim de Mirra", "Cor & Lume"),
    "higiene_pessoal": ("Banho Fresco", "Sorriso Claro", "Erva-Doce Brasil", "Espuma Leve"),
    "perfumaria": ("Essenza Paulista", "Âmbar & Musgo", "Maré Alta Perfumes"),
    "alimentos_outros": ("Oliveira do Sul", "Grão Dourado", "Sítio Boa Vista"),
    "suplementos": ("Vigor Lab", "Nutri Cerrado", "Atleta Nativo"),
    "infantil": ("Pequeno Passo", "Ciranda Kids", "Arco-Íris Baby"),
    "infantil_nbcal": ("Colo Bom", "Ninar Baby", "Mamãe Coruja"),
    "brinquedos": ("Pião Mágico", "Bloco a Bloco", "Turma do Quintal"),
}

# Share of the catalog per category (project choice; sums to 1).
CATEGORY_WEIGHTS: Mapping[str, float] = {
    "cozinha": 0.15,
    "moda": 0.18,
    "cosmeticos": 0.10,
    "higiene_pessoal": 0.09,
    "perfumaria": 0.07,
    "alimentos": 0.08,
    "alimentos_outros": 0.03,
    "suplementos": 0.07,
    "infantil": 0.07,
    "infantil_nbcal": 0.05,
    "brinquedos": 0.11,
}

SKU_PREFIX: Mapping[str, str] = {
    "cozinha": "COZ",
    "moda": "MOD",
    "cosmeticos": "COS",
    "higiene_pessoal": "HIG",
    "perfumaria": "PER",
    "alimentos": "ALI",
    "alimentos_outros": "ALO",
    "suplementos": "SUP",
    "infantil": "INF",
    "infantil_nbcal": "NBC",
    "brinquedos": "BRI",
}

# Attributes that create variants in Odoo (create_variant='always', R04-A9).
# Every other attribute is descriptive (no_variant).
VARIANT_KEYS = frozenset({"color", "size"})

# Attributes the generator invents per product instead of picking from options.
GENERATED_KEYS = frozenset(
    {"brand", "model", "gtin", "anvisa_registration", "anvisa_notification", "inmetro_registration"}
)

# Every product gets a GTIN/EAN (common in retail ERPs), not only where required.
ALWAYS_PRESENT = ("brand", "gtin")
