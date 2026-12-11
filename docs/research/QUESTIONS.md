# Perguntas de pesquisa

Status: `aberto` · `em andamento` · `aprovado` (2026-11-25, revisão por amostragem das fontes de confiança alta)

Cada cartão vira um relatório `Rxx-<tema>.md` neste diretório. As perguntas R01 a R06 podem rodar em paralelo.

---

### R01 — Limites de título e descrição nos marketplaces brasileiros · `aprovado` (2026-11-25, revisão por amostragem das fontes de confiança alta)
- **Pergunta:** quais os limites de caracteres e as regras de formato para título, descrição e destaques em Mercado Livre, Amazon Brasil, Shopee e Magalu? Há termos ou formatações proibidos no título (caixa alta, emojis, nome de outra marca)?
- **Alimenta:** `config/channels.yaml` (canal `marketplace`), validações RN-03 (T06).
- **Por quê:** os limites atuais do canal `marketplace` são estimativas não verificadas.

### R02 — Alegações proibidas ou restritas em textos de produto · `aprovado` (2026-11-25, revisão por amostragem das fontes de confiança alta)
- **Pergunta:** o que o Código de Defesa do Consumidor, o CONAR e a ANVISA restringem em textos de venda de cosméticos, alimentos, suplementos e produtos infantis? Quais expressões costumam gerar problemas (ex.: alegações terapêuticas, "100% natural", "sem contraindicações")?
- **Alimenta:** `config/blocked_terms.yaml`, `review.sensitive_categories` em `config/channels.yaml`, RN-04 e RN-05.
- **Por quê:** a lista atual de termos bloqueados foi montada sem pesquisa.
- **Atenção:** tema legal. O relatório descreve as normas, não substitui parecer jurídico.

### R03 — SEO de páginas de produto · `aprovado` (2026-11-25, revisão por amostragem das fontes de confiança alta)
- **Pergunta:** o que a documentação oficial do Google diz sobre title links, meta descriptions e dados estruturados de produto (`Product`)? Existe limite oficial de caracteres para meta description, ou só truncamento na exibição?
- **Alimenta:** `config/channels.yaml` (`meta_title_max`, `meta_description_min/max` do canal `site`), `config/brand_style.yaml`.
- **Por quê:** a faixa 120–160 caracteres foi tirada de prática comum, não de fonte oficial.

### R04 — Modelo de produtos e API externa do Odoo 18 · `aprovado` (2026-11-25, revisão por amostragem das fontes de confiança alta)
- **Pergunta:** como produtos, variantes, categorias e atributos são modelados no Odoo 18 (`product.template`, `product.product`, `product.attribute`, `product.attribute.value`)? Como ler e escrever esses dados pela API externa (XML-RPC/JSON-RPC) e onde fica o campo de descrição de venda e de e-commerce?
- **Alimenta:** T02 (seed), T03 (extração), T09 (publicação).
- **Fontes esperadas:** documentação oficial do Odoo 18 e código-fonte oficial no GitHub.

### R05 — Atributos mínimos por categoria · `aprovado` (2026-11-25, revisão por amostragem das fontes de confiança alta)
- **Pergunta:** quais atributos os marketplaces brasileiros exigem ou recomendam por categoria (ex.: casa e cozinha, moda, cosméticos, infantil)? Há uma ficha técnica obrigatória?
- **Alimenta:** `REQUIRED_ATTRIBUTES` em `normalize.py` (T04), regra RN-01.

### R06 — Como o mercado mede qualidade de conteúdo de produto · `aprovado` (2026-11-25, revisão por amostragem das fontes de confiança alta)
- **Pergunta:** que métricas ferramentas de PIM e gestão de conteúdo de produto (ex.: Akeneo, Salsify, plataformas de marketplace) usam para "completude" ou "qualidade" de anúncios? Existem índices públicos de qualidade de anúncio nos marketplaces?
- **Alimenta:** SPEC §6 (métricas), T10 (avaliação).

### R07 — Modelos open-source no Groq para geração e julgamento · `aprovado` (2026-11-25)
- **Pergunta:** quais modelos de pesos abertos o Groq oferece hoje, e quais servem para gerar texto de produto em português com saída estruturada (JSON validado contra um schema)? Quais os limites de requisições e tokens por plano, os preços por token, a política de descontinuação de modelos e as regras de uso e retenção de dados da API?
- **Alimenta:** ADR 0002 (escolha do modelo), T05 (gerador), T06 (juiz de fidelidade), ADR 0006 (paralelismo e novas tentativas).
- **Fontes esperadas:** documentação oficial em console.groq.com/docs e página de preços em groq.com.

### R08 — Atributos recomendados e fatos verificáveis por tipo de produto · `aprovado em parte` (2026-12-11; ver ADR 0012)
- **Pergunta:** para cada categoria e tipo de produto do catálogo, (1) quais atributos os marketplaces e as normas recomendam informar para um anúncio completo, e (2) quais fatos gerais e verificáveis sobre o tipo de produto podem entrar numa base de conhecimento, sem alegação de saúde, funcional, terapêutica, de segurança ou de desempenho?
- **Alimenta:** ADR 0011, T18 (`config/catalog.yaml` e `config/knowledge/`).
- **Fontes esperadas:** portais oficiais (gov.br: Anvisa, MAPA, Inmetro), documentação dos marketplaces, normas técnicas e órgãos de pesquisa; marketing de fabricantes só como indício.

### R09 — Café, mel e chocolate: atributos sensoriais e alegações · `aprovado` (2026-12-11)
- **Pergunta:** (1) quais atributos sensoriais e técnicos descrevem café, mel e chocolate de forma padronizada (vocabulário de notas sensoriais, escalas de torra, corpo, acidez, processo, altitude, florada, teor de cacau, origem), com fontes; (2) quais alegações comuns nesses produtos são restritas ou exigem prova ("puro", "100% arábica", "gourmet", "especial", "orgânico", "artesanal", "sem açúcar", "zero", "natural", "fonte de antioxidantes", "energia"...), inclusive declarações obrigatórias (glúten, alergênicos, teor de cacau); (3) se há base para tirar `alimentos` da revisão obrigatória desde que essas alegações estejam bloqueadas.
- **Alimenta:** ADR 0012, T18, T19.

