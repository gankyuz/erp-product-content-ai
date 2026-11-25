# Casos de uso

![Diagrama de casos de uso](casos-de-uso.svg)

## Atores

| Ator | Tipo | Papel |
|---|---|---|
| Operador(a) de marketing | humano | Mantém as regras, roda o pipeline, avalia a qualidade e publica no ERP. |
| Revisor(a) de conteúdo | humano | Aprova, edita ou rejeita o que foi para a fila de revisão. |
| Responsável pelo cadastro | humano | Corrige no ERP os produtos que não têm dados suficientes para gerar texto. |
| Odoo 18 (ERP) | sistema | Fonte dos produtos e destino do conteúdo aprovado. |
| Modelo de IA (LLM) | sistema | Gera o texto a partir dos atributos validados. |

Na prática, a mesma pessoa pode ter mais de um papel.

## Casos de uso

| # | Caso de uso | Ator principal | O que acontece | Regras | Tarefa |
|---|---|---|---|---|---|
| UC01 | Manter regras do catálogo | Operador(a) | Ajusta limites por canal, termos bloqueados e guia de estilo em `config/`. Cada valor cita uma pesquisa ou é marcado como `ASSUMPTION`. | RN-03, RN-04 | T13 ✓ |
| UC02 | Executar pipeline | Operador(a) | Roda `erp-content run`, que inclui UC03 a UC07 para cada produto e canal. | — | T11 |
| UC03 | Extrair produtos do ERP | (incluído em UC02) · Odoo | Lê produtos ativos, variantes e atributos pela API externa do Odoo 18. | — | T03 |
| UC04 | Normalizar atributos | (incluído em UC02) | Padroniza unidades e detecta problemas de cadastro. Produto com problema bloqueante não segue para geração. | RN-01 | T04 |
| UC05 | Gerar conteúdo por canal | (incluído em UC02) · Modelo de IA | Gera título, descrições, tópicos e meta tags para site, marketplace ou e-mail, usando só os atributos validados. | RN-02 | T05 |
| UC06 | Validar conteúdo | (incluído em UC02) | Confere fidelidade aos atributos, limites do canal e termos bloqueados. | RN-02, RN-03, RN-04 | T06 (em parte ✓) |
| UC07 | Rotear para aprovação | (incluído em UC02) | Aprova automaticamente o que é seguro; manda para a fila o que tem erro, aviso, categoria sensível ou preço alto. | RN-05, RN-06 | T07 ✓ |
| UC08 | Revisar conteúdo na fila | Revisor(a) | Vê atributos de origem ao lado do texto gerado e aprova. | RN-05 | T08 |
| UC09 | Editar conteúdo | (estende UC08) | O revisor corrige o texto; a edição vira exemplo de estilo. | RN-08 | T08 |
| UC10 | Rejeitar com motivo | (estende UC08) | O revisor rejeita e escolhe um motivo (fato inventado, tom errado, texto genérico...). | RN-08 | T08 |
| UC11 | Publicar no ERP | Operador(a) · Odoo | Envia o conteúdo aprovado ao Odoo, só nos campos de e-commerce. Dry-run por padrão. | RN-07, ADR 0004 | T09 |
| UC12 | Registrar auditoria | (incluído em UC11) | Grava o valor antes e depois de cada campo publicado. | RN-07 | T09 |
| UC13 | Avaliar qualidade do conteúdo | Operador(a) | Roda `erp-content eval` contra o dataset de referência e gera as métricas da SPEC §6. | — | T10 |
| UC14 | Consultar produtos sem atributos | Responsável pelo cadastro | Vê a lista "faltam atributos" gerada pela UC04 e corrige o cadastro no ERP. | RN-01 | T04 / T11 |

✓ = já implementado.

## Notação

- **Linha cheia:** associação entre ator e caso de uso.
- **«include»:** o caso de uso base sempre executa o incluído. Ex.: executar o pipeline sempre extrai, normaliza, gera, valida e roteia.
- **«extend»:** comportamento opcional que estende o caso base. Ex.: ao revisar, o revisor pode editar ou rejeitar.
- O retângulo é a fronteira do sistema; Odoo e o modelo de IA ficam fora dela.
