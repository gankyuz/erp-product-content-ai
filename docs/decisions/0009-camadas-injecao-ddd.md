# ADR 0009 — Arquitetura em camadas, injeção de dependência e DDD

- **Status:** proposto (aguarda aprovação humana; nada foi alterado no código)
- **Data:** 2026-12-05
- **Substitui, se aprovado:** a tabela de pacotes do ADR 0007 e a regra "contratos num pacote só" do ADR 0001
- **Numeração:** o ADR 0008 está reservado para a comparação com LangGraph (T14)

## Contexto
O código hoje está organizado por **etapa do pipeline** (`normalization`, `generation`, `validation`, `review`, `erp`...), com contratos de dados em `domain/` e regras de dependência verificadas por teste (ADR 0007). Isso funcionou para as tarefas feitas até agora (T01, T02, T04, T13), mas tem quatro limites que as próximas tarefas (T03, T05, T06, T08, T09, T11) vão esbarrar:

1. **Regra de negócio espalhada.** A RN-09 (no máximo um reparo), a RN-07 (só publica o que foi aprovado) e o roteamento (RN-05, RN-06) vivem em funções soltas ou no orquestrador, não no modelo. Nada impede, no código, que alguém publique um conteúdo rejeitado.
2. **Modelo anêmico.** `GeneratedContent`, `ValidationReport` e `ReviewRecord` são registros independentes; o ciclo de vida do conteúdo (gerado → validado → revisado → publicado) não existe como conceito.
3. **Dependências criadas em qualquer lugar.** O `cli` monta a conexão com o Odoo; o orquestrador vai precisar montar o cliente do Groq, o juiz, o repositório da fila e o log. Sem um ponto único de montagem, trocar uma peça (Groq por outro provedor, Odoo por um falso) exige mexer em vários arquivos.
4. **Regras de negócio tratadas como "configuração".** `CatalogConfig`, `ChannelLimits` e `BlockedTerm` são regras do domínio (vindas das pesquisas), mas moram no pacote `config/`, ao lado do código que lê YAML.

## Decisão

Adotar, de forma pragmática:
- **arquitetura em 4 camadas** (domínio, aplicação, infraestrutura, interfaces);
- **injeção de dependência manual**, com um único ponto de montagem (`bootstrap.py`);
- **DDD tático onde paga a conta agora:** contextos delimitados, value objects, um agregado com ciclo de vida, portas e repositórios.

Fica **fora** por enquanto: eventos de domínio, CQRS, event sourcing e biblioteca de contêiner de injeção.

### 1. Camadas

```
src/erp_product_content_ai/
  domain/            regras e modelo de negócio; sem I/O
  application/       casos de uso e as portas (interfaces) que eles usam
  infrastructure/    implementações concretas: Odoo, Groq, SQLite, YAML, log, seed
  interfaces/        pontos de entrada: cli e fila web
  bootstrap.py       ponto de montagem: lê o ambiente e injeta as dependências
```

**Regra de dependência:** sempre para dentro.

| Camada | Pode importar | Bibliotecas externas |
|---|---|---|
| `domain` | nada do projeto | biblioteca padrão e Pydantic |
| `application` | `domain` | biblioteca padrão |
| `infrastructure` | `domain`, `application` | cada adaptador a sua (ver abaixo) |
| `interfaces` | `application`, `domain`, `bootstrap` | `fastapi` (web) |
| `bootstrap.py` | tudo | `python-dotenv` |

Bibliotecas exclusivas, verificadas por teste:

| Biblioteca | Só em |
|---|---|
| `xmlrpc` | `infrastructure/odoo/` |
| `yaml` | `infrastructure/config/` |
| `groq` | `infrastructure/groq/` |
| `sqlite3` | `infrastructure/persistence/` |
| `faker` | `infrastructure/devtools/seed/` |
| `fastapi` | `interfaces/web/` |

**Pydantic no domínio:** permitido, como ferramenta de modelagem (validação e imutabilidade), não como I/O. Evita duplicar cada modelo em uma classe "pura" e outra de transporte.

### 2. Contextos delimitados (DDD)

Dentro de `domain/`, três contextos e um núcleo compartilhado:

| Contexto | Responsabilidade | Depende de |
|---|---|---|
| `shared` | value objects comuns: `Sku`, `Channel` | nada |
| `catalog` | produto, atributo, medida, categoria, problema de cadastro, normalização | `shared` |
| `content` | rascunho gerado, achados de validação, políticas de canal e de termos, revisão, o agregado `ContentItem` | `catalog`, `shared` |
| `publishing` | o que vai para o ERP e o resultado da publicação | `content`, `shared` |

Sem ciclos: `catalog` não conhece `content`, e `content` não conhece `publishing`.

### 3. Árvore de pastas proposta

```
src/erp_product_content_ai/
  domain/
    shared/
      sku.py                Sku (value object)
      channel.py            Channel
    catalog/
      product.py            RawProduct (entrada), Product (produto normalizado)
      attribute.py          Attribute, AttributeKind
      measure.py            Measure (value object, com a conversão de unidades)
      category.py           CategoryKey (value object)
      rules.py              CatalogRules (antes CatalogConfig)
      issues.py             DataIssue, IssueSeverity, IssueCode
      normalization/        serviço de domínio: attributes, categories,
                            contradictions, completeness, normalize
    content/
      draft.py              ContentDraft (antes GeneratedContent)
      item.py               ContentItem (agregado) e ContentState
      findings.py           ValidationFinding, ValidationReport
      review.py             ReviewDecision, RejectionReason
      rules.py              ChannelRules, BlockedTerms, ReviewPolicy (antes em config/)
      policies/             lengths, blocked_terms, fidelity, routing
    publishing/
      result.py             PublishResult
      fields.py             mapeamento conteúdo → campos de e-commerce (ADR 0004)
  application/
    ports.py                ProductSource, ContentGenerator, FidelityJudge,
                            ContentRepository, Publisher, RunLog, Clock
    use_cases/
      normalize_catalog.py
      generate_content.py   orquestrador do ADR 0006
      review_content.py     aprovar, editar, rejeitar
      publish_approved.py
      evaluate.py
  infrastructure/
    config/                 lê config/*.yaml e devolve as regras do domínio
    odoo/                   conexão, OdooProductSource, OdooPublisher,
                            catalog_spec, catalog_writer
    groq/                   GroqContentGenerator, GroqFidelityJudge
    persistence/            SqliteContentRepository
    runlog/                 JsonlRunLog
    devtools/seed/          catálogo sintético
  interfaces/
    cli/                    erp-content
    web/                    fila de revisão (FastAPI + HTMX)
  bootstrap.py
```

### 4. O agregado `ContentItem`

É o maior ganho da DDD neste projeto. Hoje, `GeneratedContent`, `ValidationReport` e `ReviewRecord` são registros soltos. O `ContentItem` junta tudo e protege as transições:

```
                 generate()
                     │
                     ▼
               ┌──────────┐  record_validation()
               │ GENERATED│──────────────────────┐
               └──────────┘                      ▼
                                          ┌───────────┐
                     repair() (1 vez)◄────│ VALIDATED │
                     RN-09                └───────────┘
                                                │ route() (RN-05, RN-06)
                                 ┌──────────────┴──────────────┐
                                 ▼                             ▼
                         ┌───────────────┐             ┌──────────────┐
                         │ AUTO_APPROVED │             │PENDING_REVIEW│
                         └───────────────┘             └──────────────┘
                                 │                approve() │ edit() │ reject(motivo)
                                 │                          ▼        ▼        ▼
                                 │                    APPROVED   EDITED   REJECTED
                                 │                          │        │
                                 └──────────┬───────────────┴────────┘
                                            ▼ mark_published() (RN-07)
                                       PUBLISHED
```

Regras que passam a morar no agregado (e não no orquestrador):
- `repair()` só uma vez e só com erros de validação (RN-09); o reparo exige nova validação;
- `route()` só depois de validado;
- `reject()` exige motivo (RN-08);
- `mark_published()` só a partir de `AUTO_APPROVED`, `APPROVED` ou `EDITED` (RN-07);
- transição inválida levanta `DomainError`.

`ReviewRecord` deixa de existir como tipo separado: vira o estado do `ContentItem`, persistido pelo `ContentRepository`.

### 5. Portas (em `application/ports.py`)

| Porta | Implementação real | Implementação de teste |
|---|---|---|
| `ProductSource` | `OdooProductSource` (T03) | lista em memória, ou o seed |
| `ContentGenerator` | `GroqContentGenerator` (T05) | `FakeGenerator` |
| `FidelityJudge` | `GroqFidelityJudge` (T06) | juiz falso configurável |
| `ContentRepository` | `SqliteContentRepository` (T08) | repositório em memória |
| `Publisher` | `OdooPublisher` (T09) | publicador que só registra |
| `RunLog` | `JsonlRunLog` (T11) | lista em memória |
| `Clock` | relógio do sistema | relógio fixo |

### 6. Injeção de dependência
- Os casos de uso recebem as portas pelo construtor. Exemplo: `GenerateContent(source, generator, judge, repository, run_log, clock, rules)`.
- `bootstrap.py` é o **único** lugar que lê o ambiente (`.env`), carrega as regras (`infrastructure/config`) e instancia os adaptadores. Ele devolve um objeto `App` com os casos de uso prontos.
- O `cli` e a fila web pedem os casos de uso ao `bootstrap`; na web, pelo `Depends` do FastAPI.
- **Sem biblioteca de contêiner.** Para o tamanho do projeto, montagem manual é mais legível e mais fácil de depurar.
- **Testes** montam os casos de uso diretamente com as implementações falsas, sem passar pelo `bootstrap`.

### 7. Testes

```
tests/
  unit/
    domain/          regras puras, sem nenhum falso (ex.: transições do ContentItem)
    application/     casos de uso com portas falsas
  integration/       adaptadores contra falsos de protocolo (XML-RPC falso) e
                     seed × normalização
  e2e/               Odoo e Groq de verdade; marcados (`odoo`, `groq`) e pulados por padrão
  architecture/      regras de camada, de contexto e de biblioteca exclusiva
  fakes/             implementações falsas das portas, reutilizadas pelos testes
```

### 8. Linguagem ubíqua
Um glossário em `docs/glossario.md`, com os termos usados igualmente no código, na SPEC e nas tarefas. Proposta inicial:

| Termo | Código | Significado |
|---|---|---|
| Produto bruto | `RawProduct` | produto como veio do ERP, antes de qualquer limpeza |
| Produto | `Product` | produto normalizado, com atributos canônicos e problemas de cadastro |
| Atributo canônico | `Attribute` | atributo com chave e unidade definidas em `config/catalog.yaml` |
| Medida | `Measure` | valor numérico com unidade canônica (cm, g, ml) |
| Problema de cadastro | `DataIssue` | defeito no dado do ERP; bloqueante impede a geração (RN-01) |
| Rascunho | `ContentDraft` | texto gerado para um canal, ainda sem decisão |
| Conteúdo | `ContentItem` | rascunho com todo o seu ciclo: validação, reparo, revisão e publicação |
| Achado | `ValidationFinding` | problema encontrado no rascunho por uma política |
| Política | `policies/*` | regra de negócio que verifica um rascunho (tamanho, termos, fidelidade) |
| Reparo | `ContentItem.repair` | nova geração com os erros encontrados; no máximo uma (RN-09) |
| Revisão por exceção | `route()` | só vai para humano o que tem problema, é sensível ou é caro |

## Plano de migração
Uma tarefa única (T15), **antes** da T03 e da T05, feita em sequência por um agente (a mudança é transversal; paralelizar geraria conflito). Cada passo é um commit com todos os testes passando:

1. `refactor(domain)`: regras saem de `config/` e vão para `domain/catalog/rules.py` e `domain/content/rules.py`; a leitura de YAML vai para `infrastructure/config/`.
2. `refactor(domain)`: `domain/` dividido em `shared`, `catalog`, `content` e `publishing`; normalização, políticas de validação e roteamento entram no domínio.
3. `refactor(infrastructure)`: `erp/`, `seed/` e o gerador do Groq vão para `infrastructure/`; o `FakeGenerator` vai para `tests/fakes/`.
4. `refactor(application)`: portas e casos de uso (o orquestrador vira `generate_content.py`, ainda sem implementação completa, que é da T11).
5. `refactor(interfaces)`: `cli` e web passam para `interfaces/`, usando o `bootstrap.py`.
6. `feat(domain)!`: agregado `ContentItem` com as transições e seus testes; `ReviewRecord` é removido (`BREAKING CHANGE`).
7. `test(architecture)`: regras de camada, de contexto e de biblioteca exclusiva.
8. `docs`: glossário, diagramas, `CLAUDE.md`, cartões das tarefas, `stack.md`, visão geral, e notas de "substituído" nos ADRs 0001 e 0007.

Os passos 1 a 5 não mudam comportamento: os 199 testes atuais continuam passando, só com imports atualizados. O passo 6 é o único com comportamento novo.

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| Manter a organização por etapa (ADR 0007) | Funciona hoje, mas as regras de ciclo de vida e a montagem de dependências ficariam espalhadas pelas próximas tarefas |
| Arquitetura hexagonal com biblioteca de contêiner de injeção | Mais cerimônia e menos legível para um projeto deste tamanho; a montagem manual faz o mesmo |
| DDD completa, com eventos de domínio e CQRS | O pipeline é em lote e tem um só consumidor; eventos e leitura separada não pagam a complexidade agora |
| Modelos "puros" no domínio e Pydantic só nas bordas | Duplicaria cada tipo e exigiria mapeamento em todas as fronteiras, sem ganho prático aqui |

## Consequências
- **Positivas:** regras de negócio testáveis sem nenhum falso; trocar Groq, Odoo ou banco da fila é mudar o `bootstrap.py`; as próximas tarefas ganham portas prontas; o teste de arquitetura passa a provar as camadas, não só os pacotes.
- **Negativas:** mais arquivos e algum código de ligação; a refatoração custa uma tarefa inteira antes de voltar às funcionalidades; documentação e cartões precisam ser atualizados.

## Questões para decisão humana
1. **Pydantic no domínio:** aceitar (recomendado), ou exigir modelos puros?
2. **`ReviewRecord` removido em favor do `ContentItem`:** de acordo (recomendado)?
3. **Edição humana:** o texto editado pelo revisor passa de novo pelas políticas determinísticas, e erros precisam ser corrigidos antes de salvar (recomendado), ou a edição humana tem a palavra final?
4. **Momento:** fazer a T15 agora, antes da T03 e da T05 (recomendado)?
