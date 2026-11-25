# Quadro de tarefas

Cada cartão é pequeno o bastante para um agente em uma sessão limpa, numa worktree própria. Os caminhos de código são relativos a `src/erp_product_content_ai/` (organização no ADR 0007). Comece só quando as dependências estiverem `pronto`.

Status: `aberto` · `em andamento` · `revisão humana` · `pronto`

Perguntas de pesquisa (R01–R07) ficam em `docs/research/QUESTIONS.md` e são feitas pelo agente `pesquisador`. Uma tarefa que depende de um `Rxx` só começa depois que o relatório estiver `aprovado`.

## Ondas de paralelismo

```
Onda 0 (humano)    T01
Onda P (pesquisa)  R01  R02  R03  R04  R05  R06   ← agente `pesquisador`, em paralelo
Onda 1 (paralelo)  T02  T04  T05  T06  T08  T13
Onda 2 (paralelo)  T03  T07✓ T09  T10
Onda 3             T11
Onda 4 (paralelo)  T12 (humano)  T14
```

---

### T01 — Contratos, SPEC e esqueleto · `pronto`
Base para todo o resto. Mudanças a partir daqui exigem ADR.

### T02 — Seed do Odoo com catálogo sintético · `aberto`
- **Arquivos:** `scripts/seed_odoo.py`, `data/seed_manifest.json`
- **Depende de:** T01, R04, R05
- **Aceite:** requisitos no docstring de `seed_odoo.py`; manifesto lista cada "sujeira" inserida por SKU.
- **Revisão humana:** abrir o Odoo e conferir 20 produtos ao acaso. Os dados parecem de uma loja real?

### T03 — Extração do Odoo · `aberto`
- **Arquivos:** `erp/extract.py`, `tests/erp/test_extract.py`, `tests/fixtures/odoo_*.json`
- **Depende de:** T02 (para teste manual); testes usam fixtures gravadas
- **Aceite:** `fetch_products` retorna `RawProduct` para todos os produtos do seed; filtros funcionam; sem escrita no Odoo.

### T04 — Normalização · `aberto`
- **Arquivos:** `normalization/`, `tests/normalization/test_normalize.py`
- **Depende de:** T01, R05
- **Da pesquisa:** `REQUIRED_ATTRIBUTES` por categoria proposto na R05 (marca no lugar de material).
- **Aceite:** conversão de unidades com casos `"50mm"`, `"5 cm"`, `"0,05m"`; contradições viram `DataIssue`; testes `test_rn01_*` para atributos obrigatórios ausentes.

### T05 — Geração com LLM · `aberto`
- **Arquivos:** `generation/llm.py`, `generation/prompts/`, `tests/generation/`, `docs/decisions/0002-*.md`
- **Depende de:** T01, R07, decisão do modelo no ADR 0002
- **Aceite:** `LLMGenerator` (Groq, API compatível com a OpenAI) devolve `GeneratedContent` válido para os 3 canais; implementa `generate()` e `repair()` (ADR 0006); prompt versionado; tokens registrados; teste de integração marcado para rodar só com chave presente.
- **Revisão humana:** ler 20 saídas. Tom da marca? Inventou algo?

### T06 — Validações completas · `aberto`
- **Arquivos:** `validation/` (um módulo por regra), `tests/validation/`
- **Depende de:** T01, T13
- **Da pesquisa (aprovada, não aplicada na T13):**
  - R02-P15/P16: campos `allowed_if_attribute` e `severity` em `blocked_terms.yaml`; busca de termos ignorando acentos e flexões.
  - R02-S2: produtos `infantil_nbcal` sem texto promocional e com a frase obrigatória do Ministério da Saúde.
  - R01: `bullets_total_max: 1000` no marketplace; formato do título (sem caixa alta, sem `! $ ? _ { } ^ ¬ ¦`, palavra repetida no máximo 2 vezes); termos promocionais só no título do marketplace ("frete grátis", "oferta"...).
  - R03: meta description duplicada entre produtos (`error` ou `warning`, decidir).
- **Aceite:** completar RN-02 (materiais, unidades convertidas, `cited_attributes` coerente com o texto), detecção de duplicidade entre SKUs, avaliador de fidelidade por LLM em nível `warning` (atrás de interface, com fake nos testes).
- **Atenção:** escreva pelo menos 5 casos de "alucinação disfarçada" à mão antes de pedir ao agente.

### T07 — Roteamento · `pronto` (no esqueleto)

### T08 — Fila de revisão (FastAPI + HTMX) · `aberto`
- **Arquivos:** `review/web/app.py`, `review/web/templates/`, `review/web/static/htmx.min.js`, `review/storage.py`, `tests/review/test_web.py`
- **Depende de:** T01, ADR 0005
- **Aceite:** aprovar, editar e rejeitar com motivo obrigatório; atalhos de teclado; carrega só o próximo item; mede `review_seconds`; lê e grava `ReviewRecord` em SQLite; testes com o `TestClient` do FastAPI.

### T09 — Publicação · `aberto`
- **Arquivos:** `erp/publish.py`, `tests/erp/test_publish.py`
- **Depende de:** T03, R04
- **Aceite:** testes `test_rn07_*`: dry-run por padrão, recusa itens não aprovados, grava auditoria antes/depois; escreve só nos campos do ADR 0004 e nunca em `description_sale`.
- **Revisão humana:** obrigatória antes do primeiro `--no-dry-run`.

### T10 — Dataset de referência e avaliação · `aberto`
- **Arquivos:** `evals/reference/*.jsonl`, `evaluation/`, `tests/evaluation/`
- **Depende de:** T04, T05, R06
- **Da pesquisa:** propostas da R06 para a SPEC §6 (completude de atributos e prontidão por canal).
- **Aceite:** 100+ itens revisados; relatório com as métricas da SPEC §6.
- **Majoritariamente humano.** O agente pré-preenche rascunhos; você revisa.

### T11 — CLI ponta a ponta · `aberto`
- **Arquivos:** `cli/main.py`, `pipeline/orchestrator.py`, `tests/pipeline/`
- **Depende de:** T03–T10, ADR 0006
- **Aceite:** orquestrador do ADR 0006 (gerar, validar, julgar, no máximo 1 reparo, rotear) com paralelismo limitado, novas tentativas só para falhas temporárias, cache e registro por chamada em `data/runs/`; testes `test_rn09_*`; `erp-content run --limit 50 --fake` e `--channel` funcionam; `eval` gera relatório.

### T14 — Mesmo fluxo em LangGraph, para comparar · `aberto`
- **Arquivos:** branch `experimento/langgraph`, `docs/decisions/0008-*.md`
- **Depende de:** T11
- **Aceite:** o fluxo do ADR 0006 implementado em LangGraph, rodando sobre o mesmo lote de produtos; ADR 0008 comparando as duas versões em linhas de código, facilidade de teste, latência, custo e taxa de alucinação, com a recomendação final.

### T13 — Aplicar pesquisa à configuração · `pronto`
- **Arquivos:** `config/channels.yaml`, `config/blocked_terms.yaml`, `config/brand_style.yaml`, testes afetados
- **Depende de:** R01, R02, R03 aprovados
- **Aceite:** cada valor alterado tem comentário citando o relatório (`# R01-A3`); os avisos de "não verificado" saem só dos valores com fonte; testes atualizados.

### T12 — Resultados e documentação · `aberto`
- README com métricas, exemplos lado a lado, limitações; vídeo de 1–2 min; análise do `orchestration-log.md`.
