# ADR 0009 — Camadas, injeção de dependência, DDD e fluent interface

- **Status:** aceito (2026-12-05), versão 2
- **Data:** 2026-12-05
- **Histórico:** versão 1 sem fluent interface; versão 2 incorpora a fluent interface e as decisões humanas sobre as questões 1 a 3
- **Substitui, se aprovado:** a tabela de pacotes do ADR 0007 e a regra "contratos num pacote só" do ADR 0001
- **Numeração:** o ADR 0008 está reservado para a comparação com LangGraph (T14)

## Decisões humanas já tomadas (2026-12-05)
1. **Pydantic no domínio:** permitido, como ferramenta de modelagem (validação e imutabilidade), não como I/O.
2. **`ReviewRecord`:** removido; vira o estado do agregado `ContentItem`.
3. **Edição humana:** o texto editado passa de novo pelas políticas determinísticas (tamanho, termos bloqueados, fidelidade de números). Havendo erro, a edição não é salva até ser corrigida. O juiz de IA não é chamado de novo numa edição: nesse momento, o revisor é o juiz.
4. **Fluent interface:** incorporar à refatoração (seção 7).

## Contexto
O código hoje está organizado por **etapa do pipeline** (`normalization`, `generation`, `validation`, `review`, `erp`...), com contratos em `domain/` e regras de dependência verificadas por teste (ADR 0007). Isso funcionou até aqui (T01, T02, T04, T13), mas tem limites que as próximas tarefas (T03, T05, T06, T08, T09, T11) vão encontrar:

1. **Regra de negócio espalhada.** A RN-09 (no máximo um reparo), a RN-07 (só publica o que foi aprovado) e o roteamento (RN-05, RN-06) vivem em funções soltas ou no orquestrador. Nada no código impede publicar um conteúdo rejeitado.
2. **Modelo anêmico.** `GeneratedContent`, `ValidationReport` e `ReviewRecord` são registros independentes; o ciclo de vida do conteúdo não existe como conceito.
3. **Dependências criadas em qualquer lugar.** O `cli` monta a conexão com o Odoo; o orquestrador vai precisar montar o Groq, o juiz, a fila e o log. Trocar uma peça exige mexer em vários arquivos.
4. **Regras de negócio tratadas como configuração.** `CatalogConfig`, `ChannelLimits` e `BlockedTerm` são regras do domínio, vindas das pesquisas, mas moram ao lado do código que lê YAML.
5. **Montagem verbosa e testes difíceis de ler.** Construtores com muitos parâmetros e dados de teste montados à mão em cada arquivo (`RawProduct(source_id=..., sku=..., attributes={...})`) escondem a intenção do teste.

## Decisão
Adotar, de forma pragmática:
- **arquitetura em 4 camadas** (domínio, aplicação, infraestrutura, interfaces);
- **injeção de dependência manual**, montada num único ponto (`bootstrap.py`);
- **DDD tático onde paga a conta agora:** contextos delimitados, value objects, um agregado com ciclo de vida, portas e repositórios;
- **fluent interface** em pontos escolhidos, onde ela deixa o código mais legível *e* mais seguro (seção 7).

Fica fora por enquanto: eventos de domínio, CQRS, event sourcing e biblioteca de contêiner de injeção.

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
| `infrastructure` | `domain`, `application` | cada adaptador a sua (abaixo) |
| `interfaces` | `application`, `domain`, `bootstrap` | `fastapi` (web) |
| `bootstrap.py` | tudo | `python-dotenv` |

| Biblioteca | Só em |
|---|---|
| `xmlrpc` | `infrastructure/odoo/` |
| `yaml` | `infrastructure/config/` |
| `groq` | `infrastructure/groq/` |
| `sqlite3` | `infrastructure/persistence/` |
| `faker` | `infrastructure/devtools/seed/` |
| `fastapi` | `interfaces/web/` |

### 2. Contextos delimitados (DDD)

| Contexto | Responsabilidade | Depende de |
|---|---|---|
| `shared` | value objects comuns: `Sku`, `Channel` | nada |
| `catalog` | produto, atributo, medida, categoria, problema de cadastro, normalização | `shared` |
| `content` | rascunho, achados, políticas, revisão, o agregado `ContentItem` | `catalog`, `shared` |
| `publishing` | o que vai para o ERP e o resultado da publicação | `content`, `shared` |

Sem ciclos: `catalog` não conhece `content`, e `content` não conhece `publishing`.

### 3. Árvore de pastas

```
src/erp_product_content_ai/
  domain/
    shared/
      sku.py                Sku (value object)
      channel.py            Channel
      errors.py             DomainError
    catalog/
      product.py            RawProduct (entrada), Product (normalizado)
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
      rules.py              ChannelRules, BlockedTerms, ReviewPolicy
      policies/             lengths, blocked_terms, fidelity, routing
                            e PolicySet (composição fluente, seção 7.3)
    publishing/
      result.py             PublishResult
      fields.py             conteúdo → campos de e-commerce (ADR 0004)
  application/
    ports.py                ProductSource, ContentGenerator, FidelityJudge,
                            ContentRepository, Publisher, RunLog, Clock
    queries.py              ProductQuery (consulta fluente, seção 7.4)
    use_cases/
      normalize_catalog.py
      generate_content.py   orquestrador do ADR 0006
      review_content.py     aprovar, editar (com revalidação), rejeitar
      publish_approved.py
      evaluate.py
  infrastructure/
    config/                 lê config/*.yaml e devolve as regras do domínio
    odoo/                   conexão, OdooProductSource, OdooPublisher,
                            OdooDomain (filtro fluente), catalog_spec, catalog_writer
    groq/                   GroqContentGenerator, GroqFidelityJudge
    persistence/            SqliteContentRepository
    runlog/                 JsonlRunLog
    devtools/seed/          catálogo sintético
  interfaces/
    cli/                    erp-content
    web/                    fila de revisão (FastAPI + HTMX)
  bootstrap.py              AppBuilder (montagem fluente, seção 7.1)
```

### 4. O agregado `ContentItem`
Junta rascunho, validação, revisão e publicação num objeto com estados e protege as transições. É **imutável**: cada transição devolve um novo `ContentItem` (ver seção 7.2).

```
 ContentItem.generated(product, draft)
            │
            ▼
       GENERATED ──validated(report)──► VALIDATED ──repaired(draft)──► GENERATED
                                            │          (1 vez, RN-09)
                                            │ routed(policy)  (RN-05, RN-06)
                         ┌──────────────────┴──────────────────┐
                         ▼                                     ▼
                  AUTO_APPROVED                         PENDING_REVIEW
                         │                    approved() │ edited(draft, policies) │ rejected(motivo)
                         │                               ▼            ▼                 ▼
                         │                           APPROVED       EDITED           REJECTED
                         │                               │            │
                         └───────────────┬───────────────┴────────────┘
                                         ▼ published(result)  (RN-07)
                                     PUBLISHED
```

Regras que passam a morar no agregado:
- `repaired()` só uma vez, só a partir de `VALIDATED` com erros, e volta para `GENERATED` (exige nova validação) (RN-09);
- `routed()` só depois de validado;
- `edited()` recebe o `PolicySet` e **revalida** o texto editado; havendo erro, levanta `DomainError` com os achados e o estado não muda (decisão 3);
- `rejected()` exige motivo (RN-08);
- `published()` só a partir de `AUTO_APPROVED`, `APPROVED` ou `EDITED` (RN-07);
- qualquer transição inválida levanta `DomainError`.
- `approved()`, `edited()` e `rejected()` aceitam um `ReviewStamp` opcional (revisor, data da decisão e `review_seconds`, ADR 0005), guardado no campo `review`; item ainda sem decisão humana não tem `review`. Acrescentado na T08 (2026-12-06).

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
- Os casos de uso recebem as portas pelo construtor.
- `bootstrap.py` é o **único** lugar que lê o ambiente, carrega as regras e instancia os adaptadores, por meio do `AppBuilder` (seção 7.1).
- O `cli` e a fila web pedem os casos de uso ao `App`; na web, pelo `Depends` do FastAPI.
- Sem biblioteca de contêiner: montagem manual é mais legível e mais fácil de depurar neste tamanho de projeto.

### 7. Fluent interface

A fluent interface entra onde há **configuração em várias partes** ou **sequência de passos com significado de negócio**. Não entra em funções simples (`normalize`, `to_canonical`), que continuam funções.

#### Regras de uso
1. **Imutável por padrão.** Cada chamada devolve um objeto novo; nada é alterado por baixo. Evita o erro clássico de dois trechos de código compartilharem e mexerem no mesmo construtor. Exceção: os construtores de dados de teste, que vivem só dentro de um teste.
2. **Operação final explícita.** A cadeia só produz efeito no fim: `build()`, `execute()`, `run()`. Até ali, nada é chamado, gravado ou enviado.
3. **Falha cedo e com mensagem clara.** `build()` e `execute()` verificam se tudo o que é obrigatório foi informado e levantam erro dizendo o que falta.
4. **Uma cadeia, um tipo.** A cadeia não atravessa objetos de tipos diferentes (`a.b().c().d()` navegando por objetos alheios fere a Lei de Deméter). Cada método devolve o mesmo tipo, ou o próximo estado do mesmo conceito.
5. **Tipagem estrita.** Métodos devolvem `Self` (ou o tipo do próximo estado), verificados pelo `mypy --strict`.
6. **Nomes de negócio.** Os métodos usam a linguagem ubíqua (`only_missing_description()`, `for_channels()`), não nomes técnicos.

#### 7.1 Montagem da aplicação: `AppBuilder` (bootstrap)

```python
app = (
    AppBuilder.from_env()  # lê .env e config/*.yaml
    .with_product_source(OdooProductSource.from_settings)
    .with_generator(GroqContentGenerator.from_settings)
    .with_judge(GroqFidelityJudge.from_settings)
    .with_repository(SqliteContentRepository.at("data/review.db"))
    .build()  # falha se faltar alguma porta
)
```

Nos testes, a mesma montagem com falsos:

```python
app = (
    AppBuilder.for_tests()  # regras reais, todas as portas falsas
    .with_generator(FakeGenerator(extra_text="Suporta 90 graus."))
    .build()
)
```

#### 7.2 Ciclo de vida do conteúdo: transições do `ContentItem`
Cada transição devolve um novo `ContentItem` imutável, e a sequência lê como o processo de negócio:

```python
item = (
    ContentItem.generated(product, draft)
    .validated(policies.check(product, draft))
    .routed(review_policy)
)

# na fila de revisão
item = item.edited(new_draft, policies)  # revalida; DomainError se houver erro
item = item.published(result)  # só se aprovado ou editado (RN-07)
```

Transições fora de ordem levantam `DomainError`, então a fluência não abre brecha para pular etapas.

#### 7.3 Composição de políticas: `PolicySet`

```python
policies = (
    PolicySet.for_channel(Channel.MARKETPLACE, channel_rules)
    .with_lengths()
    .with_blocked_terms(blocked_terms)
    .with_number_fidelity()
)
report = policies.check(product, draft)
```

Substitui a lista solta de funções de `validation/defaults.py`. Permite montar conjuntos diferentes por canal ou para avaliação sem duplicar código.

#### 7.4 Consulta de produtos: `ProductQuery`

```python
query = (
    ProductQuery.all()
    .active()
    .only_missing_description()
    .in_categories("moda", "cosmeticos")
    .limit(50)
)
products = product_source.fetch(query)
```

Objeto de valor da camada de aplicação, independente do Odoo. O `OdooProductSource` traduz a consulta para o filtro do Odoo com um `OdooDomain` também fluente (`OdooDomain().where("active", "=", True).and_where(...)`), que fica isolado na infraestrutura.

#### 7.5 Execução de um caso de uso

```python
result = (
    app.generate_content()
    .for_channels(Channel.SITE, Channel.MARKETPLACE)
    .from_products(query)
    .with_max_concurrency(2)  # plano Free do Groq (ADR 0002)
    .execute()
)
```

O fluxo em si (gerar, validar, julgar, um reparo, rotear) continua fixo, como no ADR 0006. A fluência configura **a execução** (quais produtos, canais, concorrência), não a ordem dos passos.

#### 7.6 Dados de teste: construtores fluentes

```python
product = (
    a_raw_product()
    .in_category("suplementos")
    .with_attribute("Marca", "Força Max")
    .with_attribute("Peso líquido", "900 g")
    .without("gtin")
    .build()
)
```

Ficam em `tests/builders/`. Começam com valores padrão válidos, então cada teste mostra só o que importa para ele. Substituem as fixtures montadas à mão em cada arquivo de teste.

#### Onde a fluent interface não entra
- **Funções puras de uma etapa** (`normalize`, `to_canonical`, cada política isolada): já são claras como funções.
- **A ordem do pipeline:** fixa e protegida pelo agregado; não é configurável por cadeia.
- **Modelos de dados simples** (`DataIssue`, `ValidationFinding`): construídos com argumentos nomeados.

### 8. Testes

```
tests/
  unit/
    domain/          regras puras e transições do ContentItem, sem falsos
    application/     casos de uso com portas falsas
  integration/       adaptadores contra falsos de protocolo e seed × normalização
  e2e/               Odoo e Groq de verdade; marcados (`odoo`, `groq`) e pulados por padrão
  architecture/      camadas, contextos e bibliotecas exclusivas
  builders/          construtores fluentes de dados de teste (seção 7.6)
  fakes/             implementações falsas das portas
```

### 9. Linguagem ubíqua
Glossário em `docs/glossario.md`, usado igualmente no código, na SPEC e nas tarefas. Proposta inicial:

| Termo | Código | Significado |
|---|---|---|
| Produto bruto | `RawProduct` | produto como veio do ERP, antes de qualquer limpeza |
| Produto | `Product` | produto normalizado, com atributos canônicos e problemas de cadastro |
| Atributo canônico | `Attribute` | atributo com chave e unidade definidas em `config/catalog.yaml` |
| Medida | `Measure` | valor com unidade canônica (cm, g, ml) |
| Problema de cadastro | `DataIssue` | defeito no dado do ERP; bloqueante impede a geração (RN-01) |
| Rascunho | `ContentDraft` | texto gerado para um canal, ainda sem decisão |
| Conteúdo | `ContentItem` | rascunho com todo o seu ciclo: validação, reparo, revisão e publicação |
| Achado | `ValidationFinding` | problema encontrado no rascunho por uma política |
| Política | `PolicySet` e `policies/*` | regra de negócio que verifica um rascunho |
| Reparo | `ContentItem.repaired` | nova geração com os erros encontrados; no máximo uma (RN-09) |
| Revisão por exceção | `ContentItem.routed` | só vai para humano o que tem problema, é sensível ou é caro |

## Plano de migração
Uma tarefa única (T15), **antes** da T03 e da T05, feita em sequência por um agente (a mudança é transversal). Cada passo é um commit com todos os testes passando:

1. `test`: construtores fluentes de dados de teste (`tests/builders/`) e migração dos testes atuais para usá-los. Vem primeiro para que os passos seguintes mexam menos nos testes.
2. `refactor(domain)`: regras saem de `config/` e vão para `domain/catalog/rules.py` e `domain/content/rules.py`; a leitura de YAML vai para `infrastructure/config/`.
3. `refactor(domain)`: `domain/` dividido em `shared`, `catalog`, `content` e `publishing`; normalização, políticas e roteamento entram no domínio; `PolicySet` substitui `default_checks`.
4. `refactor(infrastructure)`: `erp/`, `seed/` e o gerador do Groq vão para `infrastructure/`; o `FakeGenerator` vai para `tests/fakes/`.
5. `refactor(application)`: portas, `ProductQuery` e casos de uso (o orquestrador vira `generate_content.py`, ainda sem implementação completa, que é da T11).
6. `refactor(interfaces)`: `cli` e web passam para `interfaces/`, montados pelo `AppBuilder`.
7. `feat(domain)!`: agregado `ContentItem` imutável com as transições, a revalidação na edição e seus testes; `ReviewRecord` removido (`BREAKING CHANGE`).
8. `test(architecture)`: regras de camada, de contexto e de biblioteca exclusiva.
9. `docs`: glossário, diagramas, `CLAUDE.md` (incluindo as regras de fluent interface da seção 7), cartões das tarefas, `stack.md`, visão geral e notas de "substituído" nos ADRs 0001 e 0007.

Os passos 1 a 6 não mudam comportamento: os testes atuais continuam passando, só com imports e montagem atualizados. O passo 7 é o único com comportamento novo.

## Alternativas consideradas

| Alternativa | Por que não |
|---|---|
| Manter a organização por etapa (ADR 0007) | As regras de ciclo de vida e a montagem de dependências ficariam espalhadas pelas próximas tarefas |
| Hexagonal com biblioteca de contêiner de injeção | Mais cerimônia e menos legível neste tamanho; o `AppBuilder` faz o mesmo de forma explícita |
| DDD completa, com eventos de domínio e CQRS | Pipeline em lote, com um só consumidor; não paga a complexidade agora |
| Modelos "puros" no domínio e Pydantic só nas bordas | Duplicaria cada tipo (descartado na decisão 1) |
| Fluent interface em todo lugar, inclusive no pipeline | Uma cadeia configurável permitiria pular ou reordenar etapas; a ordem fica fixa e protegida pelo agregado |
| Construtores fluentes mutáveis em produção | Risco de dois trechos compartilharem o mesmo construtor; em produção, cada chamada devolve um objeto novo |

## Consequências
- **Positivas:** regras de negócio testáveis sem falsos; trocar Groq, Odoo ou banco da fila é mudar o `AppBuilder`; as próximas tarefas ganham portas prontas; código de montagem, de consulta e de teste lido como o processo de negócio; o teste de arquitetura prova as camadas.
- **Negativas:** mais arquivos e algum código de ligação; os objetos fluentes imutáveis exigem cuidado de implementação (cópias a cada chamada, tipagem com `Self`); a refatoração custa uma tarefa inteira antes de voltar às funcionalidades.

## Aprovação
Aprovado em 2026-12-05. A T15 executa o plano de migração a partir do passo 1.
