# Diagramas de classes

Gerados a partir de `src/erp_product_content_ai/`, organizado em camadas e contextos pelo ADR 0009. São três visões:

1. **Modelo de domínio por contexto**: os tipos de `domain/`, separados nos contextos `shared`, `catalog`, `content` e `publishing`, com o agregado `ContentItem` e seus estados.
2. **Camadas e componentes**: `domain`, `application`, `infrastructure`, `interfaces` e `bootstrap.py`, os componentes de cada uma, as portas e o que já está implementado.
3. **Configuração e regras**: as regras de negócio do domínio que vêm dos arquivos YAML de `config/` (lidos por `infrastructure/config/`).

O GitHub desenha os blocos `mermaid` automaticamente. Os arquivos `classes-*.png` são cópias em imagem para usar fora do GitHub (apresentações, LinkedIn). Os nomes seguem o [glossário](../../glossario.md).

## 1. Modelo de domínio por contexto (`domain/`)

O produto atravessa o pipeline mudando de forma: `RawProduct` (como veio do ERP) → `Product` (normalizado) → `ContentDraft` (texto por canal) → `ValidationReport` → `ContentItem` (o conteúdo com todo o ciclo: validação, reparo, revisão e publicação).

```mermaid
classDiagram
    direction LR

    namespace shared {
        class Sku {
            <<value object>>
            str
        }
        class Channel {
            <<enumeration>>
            SITE
            MARKETPLACE
            EMAIL
        }
        class DomainError {
            <<exception>>
        }
    }

    namespace catalog {
        class RawProduct {
            +int source_id
            +str sku
            +str name
            +str category
            +float price
            +bool active
            +dict attributes
            +Optional~str~ existing_description
        }
        class Product {
            <<frozen>>
            +int source_id
            +Sku sku
            +str name
            +str category
            +float price
            +list~Attribute~ attributes
            +list~DataIssue~ issues
            +ready_for_generation() bool
            +attribute(key) Optional~Attribute~
        }
        class Attribute {
            +str key
            +AttributeValue value
            +Optional~str~ unit
            +as_text() str
        }
        class Measure {
            <<value object>>
            +int|float value
            +str unit
        }
        class DataIssue {
            +str code
            +Optional~str~ field
            +str message
            +IssueSeverity severity
        }
        class IssueSeverity {
            <<enumeration>>
            BLOCKING
            WARNING
        }
    }

    namespace content {
        class ContentDraft {
            <<frozen>>
            +Sku sku
            +Channel channel
            +str title
            +str short_description
            +str long_description
            +list~str~ bullets
            +str meta_title
            +str meta_description
            +list~str~ cited_attributes
            +str model
            +str prompt_version
            +all_text() str
        }
        class ValidationReport {
            <<frozen>>
            +Sku sku
            +Channel channel
            +list~ValidationFinding~ findings
            +errors() list
            +warnings() list
            +passed() bool
        }
        class ValidationFinding {
            <<frozen>>
            +str rule
            +str check
            +FindingSeverity severity
            +str message
            +Optional~str~ evidence
        }
        class ContentItem {
            <<aggregate · frozen>>
            +Product product
            +ContentDraft draft
            +ContentState state
            +Optional~ValidationReport~ report
            +int repairs
            +tuple routing_reasons
            +Optional~ContentDraft~ edited_draft
            +Optional~RejectionReason~ rejection_reason
            +generated(product, draft)$ ContentItem
            +validated(report) ContentItem
            +repaired(draft) ContentItem
            +routed(review_policy) ContentItem
            +approval_blockers() tuple~ValidationFinding~
            +approved() ContentItem
            +edited(draft, policies) ContentItem
            +rejected(reason) ContentItem
            +published(result) ContentItem
            +publishable() Optional~ContentDraft~
        }
        class ContentState {
            <<enumeration>>
            GENERATED
            VALIDATED
            AUTO_APPROVED
            PENDING_REVIEW
            APPROVED
            EDITED
            REJECTED
            PUBLISHED
        }
        class RejectionReason {
            <<enumeration>>
            INVENTED_FACT
            WRONG_TONE
            GENERIC_TEXT
            BAD_SOURCE_DATA
            POLICY_VIOLATION
            OTHER
        }
        class PolicySet {
            <<fluent · frozen>>
            +for_channel(channel, channel_rules)$ PolicySet
            +standard_for(channel, channel_rules, blocked_terms)$ PolicySet
            +with_lengths() PolicySet
            +with_title_format() PolicySet
            +with_blocked_terms(blocked_terms) PolicySet
            +with_number_fidelity() PolicySet
            +with_material_fidelity() PolicySet
            +with_cited_attributes() PolicySet
            +with_nbcal() PolicySet
            +check(product, draft) ValidationReport
        }
    }

    namespace publishing {
        class PublishResult {
            <<frozen>>
            +Sku sku
            +Channel channel
            +bool dry_run
            +bool success
            +dict before
            +dict after
        }
        class ecommerce_fields {
            <<ADR 0004>>
            ECOMMERCE_FIELDS
            NEVER_WRITTEN
        }
    }

    RawProduct ..> Product : normalize()
    Product "1" *-- "0..*" Attribute
    Product "1" *-- "0..*" DataIssue
    DataIssue --> IssueSeverity
    Attribute ..> Measure : to_canonical()
    ContentDraft --> Channel
    ValidationReport "1" *-- "0..*" ValidationFinding
    PolicySet ..> ValidationReport : check()
    ContentItem "1" o-- "1" Product
    ContentItem "1" o-- "1..2" ContentDraft : draft, edited_draft
    ContentItem "1" o-- "0..1" ValidationReport
    ContentItem --> ContentState
    ContentItem --> RejectionReason
    ContentItem ..> PolicySet : edited() revalida
    ContentItem ..> DomainError : transição inválida
    PublishResult ..> ContentItem : published(result)
    ecommerce_fields ..> ContentDraft
```

Estados do `ContentItem` (cada transição devolve um novo item; fora desta tabela, `DomainError`):

```
 ContentItem.generated(product, draft)          RN-01: produto sem problema bloqueante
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

- **Contextos sem ciclo:** `catalog` não conhece `content` nem `publishing`; `content` não conhece `publishing`. Por isso `published()` recebe qualquer resultado com `sku`, `channel`, `dry_run` e `success` (protocolo `PublicationOutcome`), e o `PublishResult` atende o protocolo.
- **RN-01:** `ready_for_generation()` é falso com algum `DataIssue` `BLOCKING`; `ContentItem.generated()` recusa esse produto.
- **RN-09:** `repaired()` só de `VALIDATED` com erros e no máximo uma vez; volta para `GENERATED` e exige nova validação.
- **`PolicySet.standard_for(canal)`** (T06) junta todas as políticas determinísticas do canal: tamanhos, formato do título (só no marketplace), termos bloqueados (sem acento, com severidade e prova), números e materiais (RN-02), atributos citados e `infantil_nbcal`. A meta description repetida entre produtos é verificada à parte, por `check_duplicate_meta_descriptions`, chamada pelo orquestrador.
- **RN-11 (T20):** `approved()` recusa conteúdo com achado `error` (`ApprovalBlockedError`, com os achados em `approval_blockers`); avisos não bloqueiam. A publicação revalida o texto com o `PolicySet` do canal antes de chamar o `Publisher` e lista os itens pela porta `ContentRepository.publishable(channel)`, sem ler o `ProductSource`.
- **Decisão 3 do ADR 0009:** `edited()` revalida o texto com o `PolicySet` (tamanhos, termos bloqueados, números). Com erro, `InvalidEditError` traz os achados e o item não muda. O juiz de IA não roda na edição.
- **RN-07:** `published()` só de `AUTO_APPROVED`, `APPROVED` ou `EDITED`, e só com escrita real (dry run não publica). `publishable()` devolve o texto que pode ir para o ERP: o rascunho, ou o texto editado.
- **RN-08:** `rejected()` exige `RejectionReason`; `edited()` mantém o rascunho gerado em `draft` e o texto do revisor em `edited_draft` (exemplo de estilo).

## 2. Camadas e componentes

Dependência sempre para dentro: `interfaces` → `application` → `domain`, e `infrastructure` implementa as portas de `application`. Só `bootstrap.py` conhece tudo e monta a aplicação. As regras são verificadas por `tests/architecture/test_dependencies.py`. Os que dizem `T0x` ainda são esqueleto (ver `docs/process/TASKS.md`).

```mermaid
classDiagram
    direction LR

    namespace interfaces {
        class cli_main {
            <<erp-content · seed pronto · run T11>>
            +main(argv) int
        }
        class web_app {
            <<FastAPI + HTMX · T08>>
            fila de revisão
        }
    }

    namespace bootstrap {
        class AppBuilder {
            <<fluent · frozen>>
            +from_env()$ AppBuilder
            +for_tests()$ AppBuilder
            +with_product_source(p) AppBuilder
            +with_generator(p) AppBuilder
            +with_judge(p) AppBuilder
            +with_repository(p) AppBuilder
            +build() App
            +build_devtools() DevTools
        }
        class App {
            +normalize_catalog() NormalizeCatalog
            +generate_content() GenerateContentRun
            +review_content() ReviewContent
            +publish_approved() PublishApproved
            +evaluate() EvaluateContent
        }
        class DevTools {
            +odoo_connection() OdooConnection
            +catalog_seeder() CatalogSeeder
        }
    }

    namespace application {
        class ProductQuery {
            <<fluent · frozen>>
            +all()$ ProductQuery
            +active() ProductQuery
            +only_missing_description() ProductQuery
            +in_categories(names) ProductQuery
            +limit(n) ProductQuery
        }
        class NormalizeCatalog {
            <<implementado>>
            +execute(query) list~Product~
        }
        class GenerateContentRun {
            <<fluent · execute T11>>
            +for_channels(channels) GenerateContentRun
            +from_products(query) GenerateContentRun
            +with_max_concurrency(n) GenerateContentRun
            +execute() list~ContentItem~
        }
        class ReviewContent {
            <<T08>>
            +approve(sku, channel)
            +edit(sku, channel, draft)
            +reject(sku, channel, reason)
        }
        class PublishApproved {
            <<T09, T20>>
            +ChannelRules channel_rules
            +BlockedTerms blocked_terms
            +execute(dry_run=True) list~PublishResult~
        }
        class EvaluateContent {
            <<T10>>
            +execute(reference_dir, results_dir) Path
        }
        class ProductSource {
            <<port>>
            +fetch(query) Iterable~RawProduct~
        }
        class ContentGenerator {
            <<port>>
            +generate(product, channel) ContentDraft
            +repair(product, channel, draft, errors) ContentDraft
        }
        class FidelityJudge {
            <<port>>
            +judge(product, draft) list~ValidationFinding~
        }
        class ContentRepository {
            <<port>>
            +save(item)
            +get(sku, channel) Optional~ContentItem~
            +pending() list~ContentItem~
        }
        class Publisher {
            <<port>>
            +publish(item, dry_run=True) PublishResult
        }
        class RunLog {
            <<port>>
            +record(call: ModelCall)
        }
        class Clock {
            <<port>>
            +now() datetime
        }
    }

    namespace infrastructure {
        class OdooProductSource {
            <<odoo · T03>>
        }
        class OdooPublisher {
            <<odoo · T09 · dry-run padrão>>
        }
        class OdooDomain {
            <<fluent · implementado>>
            +where(field, op, value) OdooDomain
            +and_where(field, op, value) OdooDomain
            +build() list
        }
        class catalog_writer {
            <<implementado · só Odoo local>>
            +write_catalog(conn, templates) CatalogWriteReport
        }
        class GroqContentGenerator {
            <<groq · T05>>
        }
        class GroqFidelityJudge {
            <<groq · T06>>
        }
        class SqliteContentRepository {
            <<persistence · T08>>
        }
        class JsonlRunLog {
            <<runlog · T11>>
        }
        class SystemClock {
            <<implementado>>
        }
        class config_loader {
            <<implementado · yaml>>
            +load_catalog_rules() CatalogRules
            +load_channel_rules() ChannelRules
            +load_blocked_terms() BlockedTerms
        }
        class CatalogSeeder {
            <<devtools/seed · implementado · Faker>>
            +generate(products, seed) SeedCatalog
            +write_manifest(catalog, path)
            +write_to_odoo(conn, catalog) CatalogWriteReport
        }
    }

    cli_main ..> AppBuilder : monta
    web_app ..> App : Depends
    AppBuilder ..> App : build()
    AppBuilder ..> DevTools : build_devtools()
    App ..> GenerateContentRun
    App ..> NormalizeCatalog
    App ..> ReviewContent
    App ..> PublishApproved
    DevTools ..> CatalogSeeder
    CatalogSeeder ..> catalog_writer
    AppBuilder ..> config_loader : regras
    NormalizeCatalog ..> ProductSource
    NormalizeCatalog ..> ProductQuery
    GenerateContentRun ..> ProductQuery
    GenerateContentRun ..> ContentGenerator
    GenerateContentRun ..> FidelityJudge
    GenerateContentRun ..> ContentRepository
    GenerateContentRun ..> RunLog
    ReviewContent ..> ContentRepository
    ReviewContent ..> Clock
    PublishApproved ..> Publisher

    ProductSource <|.. OdooProductSource
    OdooProductSource ..> OdooDomain
    Publisher <|.. OdooPublisher
    ContentGenerator <|.. GroqContentGenerator
    FidelityJudge <|.. GroqFidelityJudge
    ContentRepository <|.. SqliteContentRepository
    RunLog <|.. JsonlRunLog
    Clock <|.. SystemClock
```

- **Bibliotecas exclusivas:** `xmlrpc` só em `infrastructure/odoo/` (RN-07), `yaml` em `infrastructure/config/`, `groq` em `infrastructure/groq/`, `sqlite3` em `infrastructure/persistence/`, `faker` em `infrastructure/devtools/seed/`, `fastapi` em `interfaces/web/`, `python-dotenv` em `bootstrap.py`. O domínio usa só a biblioteca padrão e Pydantic; a aplicação, só a biblioteca padrão.
- **Injeção de dependência:** os casos de uso recebem as portas pelo construtor. `AppBuilder.from_env()` é o único ponto que lê `.env` e `config/`; `AppBuilder.for_tests()` carrega as regras reais e deixa cada porta com um substituto que falha ao ser usado, para o teste injetar o falso de `tests/fakes/`.
- **Falsos de teste** (`tests/fakes/`): `FakeGenerator`, `FakeJudge`, `InMemoryProductSource`, `InMemoryContentRepository`, `RecordingPublisher`, `InMemoryRunLog`, `FixedClock`.
- **Ordem do pipeline** (ADR 0006): fixa dentro de `GenerateContentRun.execute()` (T11) e protegida pelo `ContentItem`; a cadeia fluente configura só quais produtos, canais e concorrência.

## 3. Configuração e regras (`domain/*/rules.py`)

Os arquivos YAML de `config/` têm a forma destes modelos do domínio; `infrastructure/config/` só lê o arquivo e valida.

```mermaid
classDiagram
    direction LR

    namespace content_rules {
        class ChannelRules {
            +dict~Channel, ChannelLimits~ channels
            +ReviewPolicy review
        }
        class ChannelLimits {
            +int title_max
            +int short_description_max
            +int long_description_max
            +int bullets_max
            +Optional~MetaPolicy~ meta
        }
        class MetaPolicy {
            +int title_target
            +int description_target
            +int title_hard_max
            +int description_hard_max
            +int description_min_words
        }
        class ReviewPolicy {
            +float price_threshold
            +list~str~ sensitive_categories
        }
        class BlockedTerms {
            +list~BlockedTerm~ terms
        }
        class BlockedTerm {
            +str term
            +str reason
            +str source
            +Optional~list~ categories
            +FindingSeverity severity
            +Optional~str~ allowed_if_attribute
        }
    }

    namespace catalog_rules {
        class CatalogRules {
            +list~str~ default_required
            +dict~str, AttributeDef~ attributes
            +dict~str, CategoryDef~ categories
            +required_for(category) list~str~
            +recommended_for(category) list~str~
            +category_key(name) Optional~CategoryKey~
            +key_for_label(label) Optional~str~
        }
        class AttributeDef {
            +list~str~ labels
            +AttributeKind kind
            +Optional~str~ unit
        }
        class AttributeKind {
            <<enumeration>>
            TEXT
            LENGTH
            MASS
            VOLUME
        }
        class CategoryDef {
            +str label
            +list~str~ required
            +list~str~ recommended
        }
    }

    class channels_yaml {
        <<config/channels.yaml>>
    }
    class blocked_terms_yaml {
        <<config/blocked_terms.yaml>>
    }
    class catalog_yaml {
        <<config/catalog.yaml>>
    }

    channels_yaml ..> ChannelRules : load_channel_rules()
    blocked_terms_yaml ..> BlockedTerms : load_blocked_terms()
    catalog_yaml ..> CatalogRules : load_catalog_rules()
    ChannelRules "1" *-- "3" ChannelLimits : um por canal
    ChannelLimits "1" o-- "0..1" MetaPolicy : só no site
    ChannelRules "1" *-- "1" ReviewPolicy
    BlockedTerms "1" *-- "1..*" BlockedTerm
    CatalogRules "1" *-- "1..*" AttributeDef : attributes
    CatalogRules "1" *-- "1..*" CategoryDef : categories
    AttributeDef --> AttributeKind
```

- **`ChannelRules`** (antes `ChannelsConfig`) e **`BlockedTerms`** (antes `BlockedTermsConfig`) ficam em `domain/content/rules.py`; **`CatalogRules`** (antes `CatalogConfig`) em `domain/catalog/rules.py`. O formato dos arquivos não mudou.
- **`MetaPolicy`:** os tamanhos são alvos de geração, não limites do Google (R03-A1, A8; decisão de 2026-11-25). Existe só no canal site.
- **`ReviewPolicy`:** usada por `ContentItem.routed()` (RN-05, RN-06).
- **`CatalogRules`:** contrato entre seed, extração e normalização (atributos canônicos, nomes aceitos no ERP, unidades e obrigatórios por categoria, com fonte na R05).
- **`BlockedTerm.source`:** obrigatório, com o id do achado da pesquisa (ex.: `R02-A36`). Um teste falha se algum termo ficar sem fonte.
