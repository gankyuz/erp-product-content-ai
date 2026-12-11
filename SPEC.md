# SPEC — ERP Product Content AI

Pipeline que transforma dados cadastrais de produtos do ERP em conteúdo pronto para canais de venda, com verificação automática e revisão humana por exceção.

Este documento é a fonte de verdade de **o quê** o sistema faz. Os contratos do pacote `src/erp_product_content_ai/domain/` são a fonte de verdade de **como os módulos conversam**. A organização do código (camadas, contextos e fluent interface) está no ADR 0009, e os termos no [glossário](docs/glossario.md).

## 1. Problema

Catálogos com milhares de SKUs têm descrições vazias, copiadas do fornecedor ou fora do padrão de busca. Escrever à mão é caro; gerar com IA sem controle produz texto genérico e, pior, especificações inventadas.

## 2. Objetivo

Aumentar a cobertura de conteúdo do catálogo **sem introduzir informação falsa**, reduzindo o tempo de revisão humana por produto.

## 3. Escopo

> **Foco do MVP (ADR 0012):** alimentos — café, mel e chocolate. As demais categorias continuam suportadas pelo código e pelas regras, mas ficam fora dos dados, da avaliação e das métricas do MVP.

### Dentro
- Extração de produtos do Odoo Community (API JSON-RPC/XML-RPC).
- Normalização de atributos e detecção de problemas de cadastro.
- Geração de conteúdo estruturado por canal (`site`, `marketplace`, `email`).
- Validação determinística + avaliador de fidelidade.
- Fila de revisão humana (FastAPI + HTMX, ADR 0005).
- Publicação do conteúdo aprovado de volta ao Odoo (com modo `dry-run` padrão).
- Métricas e relatório de avaliação.

### Fora (por enquanto)
- Geração ou edição de imagens.
- Tradução para outros idiomas.
- Integração direta com marketplaces reais.
- Qualquer dado pessoal de clientes.

## 4. Etapas do pipeline

| # | Etapa | Onde (ADR 0009) | Entrada | Saída |
|---|---|---|---|---|
| 1 | Extração | porta `ProductSource`; `infrastructure/odoo/product_source.py` | Odoo + `ProductQuery` | `RawProduct` |
| 2 | Normalização | `domain/catalog/normalization/` | `RawProduct` | `Product` |
| 3 | Geração | porta `ContentGenerator`; `infrastructure/groq/` | `Product` + `Channel` | `ContentDraft` → `ContentItem.generated()` |
| 4 | Validação | `domain/content/policies/` (`PolicySet`) + porta `FidelityJudge` | `Product` + `ContentDraft` | `ValidationReport` → `ContentItem.validated()` |
| 5 | Roteamento | `ContentItem.routed()` | `ValidationReport` + `ReviewPolicy` | `AUTO_APPROVED` ou `PENDING_REVIEW` |
| 6 | Revisão | `application/use_cases/review_content.py`; `interfaces/web/` | fila (`ContentRepository`) | `ContentItem` aprovado, editado ou rejeitado |
| 7 | Publicação | porta `Publisher`; `infrastructure/odoo/publisher.py` | `ContentItem` publicável | escrita no Odoo → `ContentItem.published()` |

O caso de uso `application/use_cases/generate_content.py` encadeia as etapas 1 a 5 (ADR 0006); `interfaces/cli/` expõe o comando `erp-content`, montado pelo `AppBuilder` (`bootstrap.py`).

## 5. Regras de negócio

**RN-01 — Dados insuficientes não geram texto.** Produto com qualquer `DataIssue` de severidade `blocking` não segue para geração; vai para a lista "faltam atributos".

**RN-02 — Proibido inventar.** Todo número, unidade e material citado no texto gerado deve existir nos atributos normalizados de entrada. Violação = `error`.

**RN-03 — Limites por canal.** Tamanhos máximos definidos em `config/channels.yaml`. Violação = `error`.
Meta tags (só no canal `site`) não têm limite de caracteres no Google (R03-A1, A8): os tamanhos são **alvos de geração**. São `error` apenas meta vazia, meta description com menos palavras que o mínimo e valores acima do teto técnico, todos marcados como `ASSUMPTION` na configuração. (Decisão de 2026-11-25.)

**RN-04 — Termos bloqueados.** Lista em `config/blocked_terms.yaml` (alegações de saúde, superlativos sem prova, etc.). Violação = `error`.

**RN-10 — Texto em três camadas (ADR 0012).** Toda frase da apresentação e dos benefícios é fato (com fonte em atributo ou entrada aprovada da base), benefício derivado (consequência direta de um fato citado) ou evocação (cena ou sensação de uso que não afirma propriedade). Características, especificações, preparo e conservação são montados por código, sem IA.

**RN-11 — Aprovação só sem erro (decisão de 2026-12-11).** Na fila, um item só pode ser aprovado sem edição quando não tem achado de severidade `error`; com erro, o revisor edita (o texto é revalidado) ou rejeita. Avisos (`warning`) continuam podendo ser aprovados. Antes de gravar no ERP, a publicação revalida o texto publicável com as políticas determinísticas e recusa o item que tiver erro.

**RN-05 — Revisão obrigatória.** Vão para a fila, mesmo sem erros:
- categorias sensíveis (`config/channels.yaml → sensitive_categories`);
- produtos acima de `review.price_threshold`;
- qualquer `warning` de fidelidade.

**RN-06 — Aprovação automática** só quando: zero `error`, zero `warning`, categoria não sensível, preço abaixo do limite.

**RN-07 — Publicação segura.** `publish` roda em `dry-run` por padrão. Escrita real exige flag explícita e grava log de auditoria (antes/depois).
O conteúdo vai só para campos de e-commerce do Odoo (`description_ecommerce`, `website_description`, `website_meta_title`, `website_meta_description`). **Nunca** para `description_sale`, que é copiada para pedidos e faturas (ADR 0004).

**RN-09 — Reparo limitado.** Conteúdo com `error` de validação tem no máximo **uma** nova geração, que recebe a lista de erros. O resultado do reparo passa de novo por todas as validações; se ainda tiver erro, vai para a fila. Falha temporária do provedor (limite, timeout) gera nova tentativa da chamada, não reparo (ADR 0006).

**RN-08 — Retroalimentação.** Toda edição humana é salva como exemplo de estilo; toda rejeição tem um `RejectionReason`.

## 6. Métricas

| Métrica | Definição | Meta inicial |
|---|---|---|
| Taxa de alucinação | % de conteúdos com ≥1 atributo inexistente na entrada (medido no dataset de referência) | < 2% |
| Aprovação sem edição | % aprovados sem alteração pelo revisor | > 60% |
| Aprovação automática | % que passam pela RN-06 | medir |
| Cobertura | % do catálogo ativo com conteúdo completo, antes × depois | medir |
| Tempo de revisão | segundos por produto na fila | medir |
| Custo | tokens e R$ por produto | medir |

## 7. Critérios de aceitação do MVP

- [ ] `docker compose up` sobe Odoo com catálogo sintético de 200–500 produtos, incluindo dados "sujos".
- [ ] `erp-content run --limit 50 --dry-run` executa o pipeline completo de ponta a ponta.
- [ ] Todas as RN acima têm teste automatizado.
- [ ] `erp-content eval` gera relatório com as métricas da seção 6 a partir de `evals/reference/`.
- [ ] Fila de revisão permite aprovar, editar e rejeitar com motivo.
- [ ] README com resultados, exemplos lado a lado e seção de limitações.
