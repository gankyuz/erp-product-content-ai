# Pesquisa de domínio

O projeto não tem especialista em e-commerce, marketing regulado ou Odoo. Este diretório guarda o que o agente `pesquisador` (`.claude/agents/pesquisador.md`) encontrou na internet, com fontes, para que regras e valores do projeto não sejam suposições.

## Fluxo

```
pergunta (QUESTIONS.md) ──► pesquisador ──► relatório Rxx ──► revisão humana ──► tarefa aplica em config/ ou código
```

1. Qualquer tarefa que dependa de uma regra de mercado abre uma pergunta em `QUESTIONS.md`.
2. O `pesquisador` escreve `Rxx-<tema>.md` com fontes e propostas.
3. Você revisa: abre as fontes de afirmações com confiança `alta` que mudam valores do projeto e confere ao menos uma por relatório.
4. Uma tarefa de implementação aplica as propostas aprovadas, citando o `Rxx` no comentário do YAML ou no código.

## Modelo de relatório

```markdown
# Rxx — <tema>

- **Pergunta:** <copiada do cartão>
- **Data da pesquisa:** AAAA-MM-DD
- **Status:** rascunho | revisão humana | aprovado

## Resumo
3 a 5 linhas com a resposta curta.

## Achados
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A1 | ... | ... | sim | "..." | ... | alta |

## Conflitos e lacunas
- Fontes que discordam entre si, e qual parece mais atual.
- O que não foi encontrado e o que foi tentado (termos de busca, sites).

## Impacto no projeto (interpretação)
| Proposta | Arquivo | Baseada em | Observação |
|---|---|---|---|
| `title_max: 60` para marketplace X | config/channels.yaml | A1, A3 | ... |

## Perguntas novas
Temas fora do escopo que merecem um cartão próprio.
```
