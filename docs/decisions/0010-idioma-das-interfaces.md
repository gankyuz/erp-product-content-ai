# ADR 0010 — Interfaces 100% em português

- **Status:** aceito
- **Data:** 2026-12-10
- **Origem:** pedido da pessoa responsável: as telas devem estar 100% em português
- **Numeração:** o ADR 0008 continua reservado para a comparação com LangGraph (T14)

## Contexto
A fila de revisão (T08) tem rótulos em português, mas boa parte do texto mostrado vem do domínio, em inglês:
- mensagens dos achados ("blocked term: …", "number or measure not present in source attributes, in any unit");
- motivos do roteamento ("2 validation error(s)", "sensitive category: brinquedos", "price >= 500");
- nomes técnicos de regras e atributos (`blocked_terms`, `brand`, `age_range`) e chaves de categoria e canal;
- o prefixo das mensagens do juiz ("claim without basis in the product data: …");
- respostas de erro padrão do FastAPI (422, 404, 500), em JSON e em inglês.

O `CLAUDE.md` define código, nomes e docstrings em inglês. Traduzir as strings dentro do domínio misturaria idiomas no código e espalharia o texto de interface pelas regras.

## Decisão
**Tudo o que a pessoa usuária lê nas telas é português do Brasil. O código continua em inglês.** A tradução acontece na camada de interface, a partir de códigos e parâmetros estruturados vindos do domínio.

1. **Achados e problemas de cadastro com parâmetros.** `ValidationFinding` e `DataIssue` ganham `params: dict[str, str | int | float]` (padrão vazio), com os valores que hoje são interpolados na mensagem (ex.: `{"field": "bullets", "size": 6, "max": 5, "channel": "marketplace"}`). O `message` em inglês continua existindo, como texto técnico para logs e testes, mas **não é mostrado nas telas**.
2. **Motivos de roteamento estruturados.** `ContentItem.routing_reasons` passa de `tuple[str, ...]` para uma tupla de `RoutingReason` (value object com `code` e `params`), ex.: `RoutingReason("validation_errors", {"count": 2})`, `RoutingReason("sensitive_category", {"category": "brinquedos"})`.
3. **Catálogo de mensagens em `interfaces/web/i18n/`**, com um modelo de texto em português por código (regra + verificação, código de problema de cadastro, código de motivo, estado, canal, severidade, motivo de rejeição) e funções que formatam os parâmetros: rótulos de atributo e categoria vêm de `config/catalog.yaml` (`labels[0]`, `label`); números e preços no formato brasileiro (`R$ 48,90`, `0,35`); datas em `dd/mm/aaaa`.
4. **Nunca inglês na tela.** Código sem tradução cai num texto genérico em português ("Achado da regra RN-02 sem descrição cadastrada") e é registrado no log; um teste falha se algum código que o domínio pode emitir não tiver tradução.
5. **Texto escrito pela IA.** O juiz já raciocina em português; o prompt do juiz passa a exigir explicitamente a justificativa em português do Brasil, e o prefixo em inglês sai (a tela mostra "Afirmação sem base nos dados do produto: …").
6. **Erros HTTP em português.** Respostas 404, 422 e 500 da interface viram páginas (ou trechos HTMX) em português, sem JSON técnico.
7. **Página declarada em português:** `<html lang="pt-BR">`.

## Fora do escopo
A linha de comando (`erp-content`) continua com saídas técnicas em inglês por enquanto; pode reutilizar o mesmo catálogo depois.

## Consequências
- Mudança no domínio (itens 1 e 2): `params` em `ValidationFinding` e `DataIssue` é aditiva; `routing_reasons` muda de tipo (`BREAKING CHANGE` no commit). Bancos SQLite da fila criados antes precisam de migração ou de serem recriados (a fila de demonstração é regenerável).
- Um único lugar concentra o texto de interface, o que facilita revisar a linguagem e, no futuro, oferecer outro idioma.
- Testes garantem a cobertura do catálogo e a ausência de inglês nas páginas renderizadas.
