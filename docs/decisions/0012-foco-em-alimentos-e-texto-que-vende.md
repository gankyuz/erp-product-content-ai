# ADR 0012 — Foco em alimentos e texto que vende sem inventar

- **Status:** aceito (2026-12-11)
- **Origem:** conversa com a pessoa responsável depois da R08 e da fila de revisão em português. Três constatações: (1) os dados e as fontes são fortes em alimentos e fracos no resto; (2) a descrição fiel ficou curta e engessada; (3) descrições reais de marketplace vendem com emoção, mas misturam fato, benefício e evocação, e às vezes alegações sem prova.
- **Atualiza:** SPEC (escopo, RN-05 e regras de texto), ADR 0011 (a base de conhecimento passa a ser só de alimentos), a configuração de categorias sensíveis.

## Decisões

### 1. Foco do MVP: alimentos — café, mel e chocolate
- Dados, catálogo de teste, base de conhecimento, avaliação (T10) e comparação de modelos ficam nesse nicho.
- A arquitetura e as regras das outras categorias continuam no código e nos testes, como prova de que o sistema suporta mais categorias, mas ficam fora dos dados e das métricas do MVP.
- Narrativa: "pipeline de conteúdo para empórios e cafés especiais, sem inventar fatos".

### 2. Descrição longa em seções
A descrição longa deixa de ser um bloco único escrito pela IA e passa a ser montada em seções:

| Seção | Quem escreve | Fonte |
|---|---|---|
| Apresentação (1 parágrafo) | IA | atributos e base aprovada, com evocação permitida |
| Benefícios (2 a 4 itens) | IA | cada um ancorado num fato |
| Características | código | atributos |
| Especificações | código | atributos |
| Preparo e conservação | código | atributo ou entrada aprovada da base |
| Garantia | código | só se cadastrada |
| Sobre a marca | código | só se houver texto de marca aprovado |

- Seções montadas por código não passam pela IA e não têm como alucinar.
- Cada canal recebe o formato que aceita: texto puro no marketplace (R01-A4) e HTML com títulos e listas no site; o e-mail usa só apresentação e características.
- `ContentDraft` passa a guardar as seções estruturadas; o texto final por canal é renderizado a partir delas.

### 3. Linguagem em três camadas
| Camada | Definição | Regra |
|---|---|---|
| **Fato** | afirma uma propriedade do produto | precisa de atributo ou entrada aprovada da base |
| **Benefício derivado** | consequência direta de um fato ("moído para coado: vai direto do pacote para o filtro") | precisa citar o fato de origem; não pode acrescentar propriedade nova |
| **Evocação** | cena, momento ou sensação de uso que não afirma propriedade ("para as manhãs que pedem calma") | permitida; não pode conter superlativo, alegação de saúde, de segurança ou comparação |

- O gerador escreve apresentação e benefícios usando as três camadas; o guia de estilo (`config/brand_style.yaml`) passa a descrever o tom evocativo e sensorial, com variação por canal (mais narrativo no site, mais "fato → benefício" no marketplace).
- O juiz passa a classificar cada frase nas três camadas e acusa só: fato sem fonte, benefício que não decorre de um fato, e evocação que na verdade afirma propriedade.
- Os termos bloqueados e as políticas determinísticas continuam valendo para todo o texto.

### 4. Atributos sensoriais
Em alimentos, a emoção está no sensorial, e no nicho escolhido isso é dado formal. O catálogo ganha atributos como: notas sensoriais, corpo, acidez, torra, processo, altitude, região e moagem (café); florada e região (mel); teor de cacau e origem do cacau (chocolate). Lista final, vocabulário e fontes vêm da pesquisa R09.

### 5. Alimentos deixa de ser categoria de revisão obrigatória
- O risco em alimentos está em alegações específicas (saúde, nutrição, "puro", "orgânico" sem certificação, "sem açúcar"), que são termos bloqueados ou exigem prova (`allowed_if_attribute`). Um texto que só diz o que está no cadastro não precisa de revisão humana obrigatória.
- `alimentos` sai de `review.sensitive_categories`; as demais categorias sensíveis continuam.
- Condição: a R09 confirma e completa a lista de alegações de alimentos (inclusive a declaração obrigatória sobre glúten) antes de a mudança ser aplicada.
- Com isso, a aprovação automática (RN-06) volta a existir na demonstração.
- **Atualização de 2026-12-11 (R09 aprovada):** a categoria do catálogo se divide em `alimentos` (café, mel e chocolate, fora da revisão obrigatória) e `alimentos_outros` (granola, azeite e demais, que continuam sensíveis). As condições da R09 passam a valer: (a) as alegações da R09 aplicadas como termos bloqueados ou com prova; (b) a prova confere o **valor** do atributo, não só se ele está preenchido (ex.: "sem glúten" só com o atributo de glúten igual a "não contém"); (c) declarações obrigatórias (glúten, alergênicos, lactose, teor de cacau) montadas por código numa seção própria; (d) o juiz trata descrição sensorial sem atributo como fato sem fonte.

## Aprovações registradas com esta decisão
Base de conhecimento (R08), conforme a recomendação do orquestrador aceita pela pessoa responsável:
- **aprovadas:** `K-ALI-MEL-01` a `05`, `K-ALI-CAFE-01`, `K-ALI-CAFE-04`, `K-ALI-CHOC-01`;
- **fora do foco:** demais categorias (incluindo `K-SUP-GERAL-01`); azeite aguarda verificação e está fora do foco;
- **rejeitadas:** entradas sobre rótulo e regulação, e as de chupeta e bico (NBCAL).

## Consequências
- Mudanças no domínio: seções em `ContentDraft`; camadas nos achados do juiz; `cited_knowledge` (ADR 0011).
- O texto fica mais longo, organizado e persuasivo, mantendo a RN-02: toda afirmação sobre o produto tem fonte.
- O juiz fica mais exigente de construir (a fronteira entre evocação e afirmação é sutil); a avaliação da T10 passa a medir alucinação separadamente por camada.
- Trabalho em outras categorias fica congelado até depois do MVP.
