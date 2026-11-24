# Quadro de tarefas

Cada cartão é pequeno o bastante para um agente em uma sessão limpa, numa worktree própria. Comece só quando as dependências estiverem `pronto`.

Status: `aberto` · `em andamento` · `revisão humana` · `pronto`

Perguntas de pesquisa (R01–R06) ficam em `docs/research/QUESTIONS.md` e são feitas pelo agente `pesquisador`. Uma tarefa que depende de um `Rxx` só começa depois que o relatório estiver `aprovado`.

## Ondas de paralelismo

```
Onda 0 (humano)    T01
Onda P (pesquisa)  R01  R02  R03  R04  R05  R06   ← agente `pesquisador`, em paralelo
Onda 1 (paralelo)  T02  T04  T05  T06  T08  T13
Onda 2 (paralelo)  T03  T07✓ T09  T10
Onda 3             T11
Onda 4 (humano)    T12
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
- **Arquivos:** `extract.py`, `tests/test_extract.py`, `tests/fixtures/odoo_*.json`
- **Depende de:** T02 (para teste manual); testes usam fixtures gravadas
- **Aceite:** `fetch_products` retorna `RawProduct` para todos os produtos do seed; filtros funcionam; sem escrita no Odoo.

### T04 — Normalização · `aberto`
- **Arquivos:** `normalize.py`, `tests/test_normalize.py`
- **Depende de:** T01, R05
- **Aceite:** conversão de unidades com casos `"50mm"`, `"5 cm"`, `"0,05m"`; contradições viram `DataIssue`; testes `test_rn01_*` para atributos obrigatórios ausentes.

### T05 — Geração com LLM · `aberto`
- **Arquivos:** `generate.py`, `prompts/`, `docs/decisions/0002-*.md`
- **Depende de:** T01, decisão do ADR 0002
- **Aceite:** `LLMGenerator` devolve `GeneratedContent` válido para os 3 canais; prompt versionado; tokens registrados; teste de integração marcado para rodar só com chave presente.
- **Revisão humana:** ler 20 saídas. Tom da marca? Inventou algo?

### T06 — Validações completas · `aberto`
- **Arquivos:** `validate.py`, `tests/test_validate.py`
- **Depende de:** T01, T13
- **Aceite:** completar RN-02 (materiais, unidades convertidas, `cited_attributes` coerente com o texto), detecção de duplicidade entre SKUs, avaliador de fidelidade por LLM em nível `warning` (atrás de interface, com fake nos testes).
- **Atenção:** escreva pelo menos 5 casos de "alucinação disfarçada" à mão antes de pedir ao agente.

### T07 — Roteamento · `pronto` (no esqueleto)

### T08 — Fila de revisão (Streamlit) · `aberto`
- **Arquivos:** `review_app.py`, `storage.py` (novo, propor no PR)
- **Depende de:** T01
- **Aceite:** aprovar, editar e rejeitar com motivo; mede `review_seconds`; lê e grava `ReviewRecord` em JSONL ou SQLite.

### T09 — Publicação · `aberto`
- **Arquivos:** `publish.py`, `tests/test_publish.py`
- **Depende de:** T03, R04
- **Aceite:** testes `test_rn07_*`: dry-run por padrão, recusa itens não aprovados, grava auditoria antes/depois.
- **Revisão humana:** obrigatória antes do primeiro `--no-dry-run`.

### T10 — Dataset de referência e avaliação · `aberto`
- **Arquivos:** `evals/reference/*.jsonl`, `evaluate.py`
- **Depende de:** T04, T05, R06
- **Aceite:** 100+ itens revisados; relatório com as métricas da SPEC §6.
- **Majoritariamente humano.** O agente pré-preenche rascunhos; você revisa.

### T11 — CLI ponta a ponta · `aberto`
- **Arquivos:** `cli.py`
- **Depende de:** T03–T10
- **Aceite:** `erp-content run --limit 50 --fake` e `--channel` funcionam; `eval` gera relatório.

### T13 — Aplicar pesquisa à configuração · `aberto`
- **Arquivos:** `config/channels.yaml`, `config/blocked_terms.yaml`, `config/brand_style.yaml`, testes afetados
- **Depende de:** R01, R02, R03 aprovados
- **Aceite:** cada valor alterado tem comentário citando o relatório (`# R01-A3`); os avisos de "não verificado" saem só dos valores com fonte; testes atualizados.

### T12 — Resultados e documentação · `aberto`
- README com métricas, exemplos lado a lado, limitações; vídeo de 1–2 min; análise do `orchestration-log.md`.
