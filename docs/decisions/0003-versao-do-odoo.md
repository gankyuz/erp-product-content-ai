# ADR 0003 — Versão do Odoo

- **Status:** aceito
- **Data:** 2026-11-24
- **Origem:** pesquisa R04

## Contexto
O esqueleto usa a imagem `odoo:17.0`. Segundo a R04, o suporte ao Odoo 17 terminou em setembro de 2026 e o último build da imagem é de 2026-09-09. A versão 18.0 é a recomendada, com suporte até setembro de 2027.

## Opções
1. **Manter o 17:** a pesquisa R04 já mapeou modelos, campos e API dessa versão.
2. **Migrar para o 18:** versão com suporte; exige refazer a parte da R04 que muda entre versões (campos de produto e de e-commerce, API externa).

## Decisão
Migrar para o **Odoo 18** (imagem `odoo:18.0`).

- Um projeto de portfólio sobre uma versão sem suporte passa a impressão errada, e o 18 tem suporte até setembro de 2027.
- A pesquisa R04 foi refeita para o 18 (`docs/research/R04-odoo18-produtos-api.md`); o relatório do 17 fica como histórico.

## Consequências
- T02, T03 e T09 usam o relatório da R04 para o Odoo 18.
- Revisar esta decisão quando o Odoo 19 for a versão recomendada.
