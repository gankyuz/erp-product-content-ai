# Diagramas de classes

Gerados a partir de `src/erp_product_content_ai/`. São três visões:

1. **Modelo de dados**: os contratos do pacote `domain/`, que todas as etapas usam para conversar (ADR 0001, ADR 0007).
2. **Pacotes e componentes**: os pacotes do código, os módulos de cada um, as dependências e o status de implementação.
3. **Configuração**: os modelos do pacote `config/`, que leem os arquivos YAML de `config/` na raiz.

O GitHub desenha os blocos `mermaid` automaticamente. Os arquivos `classes-*.png` são cópias em imagem para usar fora do GitHub (apresentações, LinkedIn).

## 1. Modelo de dados (`domain/`)

O produto atravessa o pipeline mudando de forma: `RawProduct` (como veio do ERP) → `NormalizedProduct` (limpo) → `GeneratedContent` (texto por canal) → `ValidationReport` → `ReviewRecord` (decisão) → `PublishResult`.

```mermaid
classDiagram
    direction LR

    class RawProduct {
        +int source_id
        +str sku
        +str name
        +str category
        +float price
        +bool active
        +dict attributes
        +Optional~str~ existing_description
        +list~str~ image_urls
    }

    class NormalizedProduct {
        +int source_id
        +str sku
        +str name
        +str category
        +float price
        +list~NormalizedAttribute~ attributes
        +list~DataIssue~ issues
        +ready_for_generation() bool
        +attribute(key) Optional~NormalizedAttribute~
    }

    class NormalizedAttribute {
        +str key
        +AttributeValue value
        +Optional~str~ unit
        +as_text() str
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

    class Channel {
        <<enumeration>>
        SITE
        MARKETPLACE
        EMAIL
    }

    class GeneratedContent {
        +str sku
        +Channel channel
        +str title
        +str short_description
        +str long_description
        +list~str~ bullets
        +str meta_title
        +str meta_description
        +list~str~ keywords
        +list~str~ cited_attributes
        +str model
        +str prompt_version
        +datetime generated_at
        +int input_tokens
        +int output_tokens
        +all_text() str
    }

    class ValidationFinding {
        +str rule
        +str check
        +FindingSeverity severity
        +Optional~str~ field
        +str message
        +Optional~str~ evidence
    }

    class FindingSeverity {
        <<enumeration>>
        ERROR
        WARNING
    }

    class ValidationReport {
        +str sku
        +Channel channel
        +list~ValidationFinding~ findings
        +errors() list~ValidationFinding~
        +warnings() list~ValidationFinding~
        +passed() bool
    }

    class ReviewDecision {
        <<enumeration>>
        AUTO_APPROVED
        PENDING
        APPROVED
        EDITED
        REJECTED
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

    class ReviewRecord {
        +str sku
        +Channel channel
        +ReviewDecision decision
        +list~str~ routing_reasons
        +GeneratedContent original
        +Optional~GeneratedContent~ edited
        +Optional~RejectionReason~ rejection_reason
        +Optional~str~ reviewer
        +Optional~float~ review_seconds
        +Optional~datetime~ decided_at
        +publishable() Optional~GeneratedContent~
    }

    class PublishResult {
        +str sku
        +Channel channel
        +bool dry_run
        +bool success
        +dict before
        +dict after
        +Optional~str~ error
    }

    RawProduct ..> NormalizedProduct : normalize()
    NormalizedProduct "1" *-- "0..*" NormalizedAttribute : attributes
    NormalizedProduct "1" *-- "0..*" DataIssue : issues
    DataIssue --> IssueSeverity
    NormalizedProduct ..> GeneratedContent : generate()
    GeneratedContent --> Channel
    ValidationReport "1" *-- "0..*" ValidationFinding : findings
    ValidationFinding --> FindingSeverity
    GeneratedContent ..> ValidationReport : validate()
    ReviewRecord "1" o-- "1" GeneratedContent : original
    ReviewRecord "1" o-- "0..1" GeneratedContent : edited
    ReviewRecord --> ReviewDecision
    ReviewRecord --> RejectionReason
    ReviewRecord ..> PublishResult : publish()
```

- **RN-01:** `ready_for_generation()` é falso quando o produto tem algum `DataIssue` com severidade `BLOCKING`. Esses produtos vão para a lista "faltam atributos" e não são gerados.
- **`publishable()`:** devolve o `original` se a decisão for `AUTO_APPROVED` ou `APPROVED`, o `edited` se for `EDITED`, e nada nos demais casos. Só o que ela devolve pode ser publicado.
- Setas tracejadas com nome de função (`normalize()`, `generate()`...) mostram qual etapa transforma um tipo no outro.

## 2. Pacotes e componentes

Cada caixa cinza é um pacote de `src/erp_product_content_ai/` (ADR 0007); dentro dela, os módulos. O pacote `domain/` não aparece aqui porque todos dependem dele (ver diagrama 1). Os que dizem `T0x` ainda são só a descrição do que fazer (ver `docs/process/TASKS.md`).

```mermaid
classDiagram
    direction LR

    namespace cli {
        class main {
            <<module · seed pronto · run T11>>
            +main(argv) int
        }
    }

    namespace pipeline {
        class orchestrator {
            <<module · T11>>
            +process(product, channel) ReviewRecord
        }
    }

    namespace erp {
        class OdooConnection {
            <<dataclass>>
            +str url
            +str db
            +str user
            +str password
        }
        class extract {
            <<module · T03>>
            +fetch_products(conn, only_active, only_missing_description, limit) Iterator~RawProduct~
        }
        class publish {
            <<module · T09>>
            +publish(record, conn, dry_run=True) PublishResult
        }
        class catalog_spec {
            <<implementado>>
            TemplateSpec, AttributeLine, VariantSpec
        }
        class catalog_writer {
            <<implementado · só Odoo local>>
            +write_catalog(conn, templates, allow_remote=False) CatalogWriteReport
        }
    }

    namespace seed {
        class generator {
            <<implementado · Faker>>
            +generate_catalog(catalog, products=300, seed) SeedCatalog
        }
        class seed_models {
            <<implementado>>
            SeedCatalog, SeedProduct, DirtLabel, DirtKind
        }
        class manifest {
            <<implementado>>
            +write_manifest(catalog, config, path)
        }
    }

    namespace normalization {
        class normalize {
            <<implementado>>
            +normalize(RawProduct, CatalogConfig) NormalizedProduct
        }
        class units {
            <<implementado>>
            +to_canonical(raw, kind, unit) Measure
        }
        class attributes {
            <<implementado>>
            +map_attributes(raw, catalog) readings, issues
        }
        class categories {
            <<implementado>>
            +resolve_category(name, catalog) key, issue
        }
        class contradictions {
            <<implementado>>
            +merge_readings(readings) attributes, issues
            +check_ordered_measures(attributes) attributes, issues
        }
        class completeness {
            <<implementado · RN-01>>
            +check_completeness(attributes, category, catalog, issues) issues
        }
    }

    namespace generation {
        class ContentGenerator {
            <<interface>>
            +generate(NormalizedProduct, Channel) GeneratedContent
        }
        class LLMGenerator {
            <<Groq · T05>>
            +str model
            +generate(NormalizedProduct, Channel) GeneratedContent
        }
        class FakeGenerator {
            <<implementado · testes>>
            +str extra_text
            +generate(NormalizedProduct, Channel) GeneratedContent
        }
    }

    namespace validation {
        class base {
            <<implementado>>
            +Check
            +validate(product, content, checks) ValidationReport
        }
        class defaults {
            <<implementado>>
            +default_checks(channels, blocked) list~Check~
        }
        class lengths {
            <<RN-03 · implementado>>
            +check_lengths(ChannelsConfig) Check
        }
        class blocked_terms {
            <<RN-04 · implementado>>
            +check_blocked_terms(BlockedTermsConfig) Check
        }
        class fidelity {
            <<RN-02 · em parte · T06>>
            +check_numbers_in_source(product, content) list~ValidationFinding~
        }
    }

    namespace review {
        class routing {
            <<implementado>>
            +route(product, content, report, policy) ReviewRecord
        }
        class web_app {
            <<FastAPI + HTMX · T08>>
            fila de revisão humana
        }
    }

    namespace evaluation {
        class evaluate {
            <<module · T10>>
            +run_eval(reference_dir, results_dir) Path
        }
    }

    namespace config {
        class loader {
            <<implementado>>
            +load_channels() ChannelsConfig
            +load_blocked_terms() BlockedTermsConfig
            +load_catalog() CatalogConfig
        }
        class models {
            <<implementado>>
            ChannelsConfig, BlockedTermsConfig, CatalogConfig
        }
    }

    main ..> orchestrator : run
    main ..> publish : publish
    main ..> evaluate : eval
    main ..> generator : seed
    main ..> manifest : seed
    main ..> catalog_writer : seed
    generator ..> catalog_spec
    generator ..> seed_models
    catalog_writer ..> catalog_spec
    catalog_writer ..> OdooConnection
    normalize ..> categories
    normalize ..> attributes
    normalize ..> contradictions
    normalize ..> completeness
    attributes ..> units
    normalize ..> models : CatalogConfig
    orchestrator ..> extract : 1 extrai
    orchestrator ..> normalize : 2 normaliza
    orchestrator ..> ContentGenerator : 3 gera
    orchestrator ..> base : 4 valida
    orchestrator ..> routing : 5 roteia
    web_app ..> routing : 6 revisão humana

    ContentGenerator <|.. LLMGenerator
    ContentGenerator <|.. FakeGenerator
    defaults ..> lengths
    defaults ..> blocked_terms
    defaults ..> fidelity
    extract ..> OdooConnection
    publish ..> OdooConnection
    loader ..> models
    defaults ..> models
    routing ..> models
```

- **Ordem do pipeline:** os números nas setas do `orchestrator` seguem as etapas. A etapa 6 (revisão humana) acontece fora do pipeline, na fila web (`review/web/`, ADR 0005).
- **`erp/`** é o único pacote que fala com o Odoo. `publish` roda em dry-run por padrão (RN-07) e escreve só nos campos de e-commerce, nunca em `description_sale` (ADR 0004).
- **`validation/`** tem um módulo por regra; `defaults` monta a lista usada pelo pipeline.
- **`normalization/`** (T04) tem um módulo por passo; `normalize` junta tudo, com obrigatórios e unidades vindos de `config/catalog.yaml`.
- **`seed/`** (T02) gera o catálogo sintético e o manifesto de sujeiras; quem escreve no Odoo é `erp/catalog_writer`, que recusa Odoo não local. O comando é `erp-content seed`.
- **`LLMGenerator`:** usará o Groq com modelo de pesos abertos (ADR 0002). Os testes usam o `FakeGenerator`, que não chama nenhuma IA.
- **Planejado (ADR 0006):** `ContentGenerator.repair()`, o protocolo `FidelityJudge` e o orquestrador completo (T11). Entram no diagrama quando forem implementados.

## 3. Configuração (`config/`)

```mermaid
classDiagram
    direction LR

    class ChannelsConfig {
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

    class BlockedTermsConfig {
        +list~BlockedTerm~ terms
    }

    class BlockedTerm {
        +str term
        +str reason
        +str source
        +Optional~list~ categories
    }

    class CatalogConfig {
        +list~str~ default_required
        +dict~str, AttributeDef~ attributes
        +dict~str, CategoryDef~ categories
        +required_for(category) list~str~
        +recommended_for(category) list~str~
        +category_key(name) Optional~str~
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

    ChannelsConfig "1" *-- "3" ChannelLimits : um por canal
    ChannelLimits "1" o-- "0..1" MetaPolicy : só no site
    ChannelsConfig "1" *-- "1" ReviewPolicy
    BlockedTermsConfig "1" *-- "1..*" BlockedTerm
    CatalogConfig "1" *-- "1..*" AttributeDef : attributes
    CatalogConfig "1" *-- "1..*" CategoryDef : categories
    AttributeDef --> AttributeKind
```

- **`MetaPolicy`:** os tamanhos são alvos de geração, não limites do Google (R03-A1, A8; decisão de 2026-11-25). Existe só no canal site.
- **`CatalogConfig`:** lê `config/catalog.yaml`, o contrato entre seed, extração e normalização (atributos canônicos, nomes aceitos no ERP, unidades e obrigatórios por categoria, com fonte na R05).
- **`BlockedTerm.source`:** obrigatório, com o id do achado da pesquisa (ex.: `R02-A36`). Um teste falha se algum termo ficar sem fonte.
