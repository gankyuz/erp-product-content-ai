# ADR 0004 — Campos de publicação no Odoo

- **Status:** aceito
- **Data:** 2026-11-25
- **Origem:** pesquisa R04 (Odoo 18)

## Contexto
O texto gerado precisa ir para algum campo do produto no Odoo 18. Segundo a R04:
- `description_sale` é do módulo `product` e é copiada para a linha do pedido e da fatura (R04-A16, A17). No 18 ela não aparece mais na página da loja, mas continua sendo usada em documentos de venda (R04-A20).
- `description_ecommerce` e `website_description` vêm do `website_sale` e aparecem só na loja (R04-A18, A20, A21).
- `website_meta_title` e `website_meta_description` vêm de `website.seo.metadata`, herdado pelo produto com `website_sale` (R04-A22).

## Decisão
Publicar **somente** em campos de e-commerce:

| Conteúdo gerado | Campo do Odoo 18 |
|---|---|
| `short_description` + `bullets` | `description_ecommerce` |
| `long_description` | `website_description` |
| `meta_title` | `website_meta_title` |
| `meta_description` | `website_meta_description` |

`description_sale` **nunca** é escrita pelo pipeline: um texto de marketing gerado por IA não deve aparecer em pedidos e notas fiscais.

## Consequências
- `website_sale` precisa estar instalado (T02).
- T09 testa que `description_sale` não está na lista de campos escritos.
- Os campos são traduzíveis; a publicação grava no idioma `pt_BR` (ver R04).
