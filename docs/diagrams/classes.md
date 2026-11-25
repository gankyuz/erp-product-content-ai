# Diagramas de classes

Gerados a partir de `src/erp_product_content_ai/`. São três visões:

1. **Modelo de dados**: os contratos de `contracts.py`, que todas as etapas usam para conversar (ADR 0001).
2. **Componentes do pipeline**: os módulos, o que cada um recebe e devolve, e o status de implementação.
3. **Configuração**: os modelos de `config.py`, que leem os arquivos de `config/`.

O GitHub desenha os blocos `mermaid` automaticamente. Os arquivos `classes-*.png` são cópias em imagem para usar fora do GitHub (apresentações, LinkedIn).

## 1. Modelo de dados (`contracts.py`)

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

## 2. Componentes do pipeline

Cada módulo é uma etapa. Os que dizem `T0x` ainda são só a descrição do que fazer (ver `docs/TASKS.md`).

```mermaid
classDiagram
    direction LR

    class cli {
        <<module · T11>>
        +main(argv) int
    }

    class extract {
        <<module · T03>>
        +fetch_products(conn, only_active, only_missing_description, limit) Iterator~RawProduct~
    }

    class OdooConnection {
        <<dataclass>>
        +str url
        +str db
        +str user
        +str password
    }

    class normalize {
        <<module · T04>>
        +REQUIRED_ATTRIBUTES dict
        +normalize(RawProduct) NormalizedProduct
    }

    class ContentGenerator {
        <<interface>>
        +generate(NormalizedProduct, Channel) GeneratedContent
    }

    class LLMGenerator {
        <<T05>>
        +str model
        +generate(NormalizedProduct, Channel) GeneratedContent
    }

    class FakeGenerator {
        <<implementado · testes>>
        +str extra_text
        +generate(NormalizedProduct, Channel) GeneratedContent
    }

    class validate {
        <<module · implementado em parte · T06>>
        +check_lengths(ChannelsConfig) Check
        +check_blocked_terms(BlockedTermsConfig) Check
        +check_numbers_in_source(product, content) list~ValidationFinding~
        +default_checks(channels, blocked) list~Check~
        +validate(product, content, checks) ValidationReport
    }

    class review {
        <<module · implementado>>
        +route(product, content, report, policy) ReviewRecord
    }

    class review_app {
        <<FastAPI + HTMX · T08>>
        fila de revisão humana
    }

    class publish {
        <<module · T09>>
        +publish(record, conn, dry_run=True) PublishResult
    }

    class evaluate {
        <<module · T10>>
        +run_eval(reference_dir, results_dir) Path
    }

    class config {
        <<module · implementado>>
        +load_channels() ChannelsConfig
        +load_blocked_terms() BlockedTermsConfig
    }

    ContentGenerator <|.. LLMGenerator
    ContentGenerator <|.. FakeGenerator

    cli ..> extract : 1 extrai
    cli ..> normalize : 2 normaliza
    cli ..> ContentGenerator : 3 gera
    cli ..> validate : 4 valida
    cli ..> review : 5 roteia
    cli ..> publish : 7 publica
    cli ..> evaluate : eval
    review_app ..> review : 6 revisão humana

    extract ..> OdooConnection
    publish ..> OdooConnection
    validate ..> config
    review ..> config
```

- Os números nas setas do `cli` seguem a ordem do pipeline. A etapa 6 (revisão humana) acontece fora do `cli`, na fila web (FastAPI + HTMX, ADR 0005).
- **`publish`:** roda em dry-run por padrão (RN-07) e escreve só nos campos de e-commerce do Odoo, nunca em `description_sale` (ADR 0004).
- **`LLMGenerator`:** usará o Groq com modelo de pesos abertos (ADR 0002). Os testes usam o `FakeGenerator`, que não chama nenhuma IA.
- **Planejado (ADR 0006):** `ContentGenerator.repair()`, o protocolo `FidelityJudge` e o orquestrador em `pipeline.py` (T11). Entram no diagrama quando forem implementados.

## 3. Configuração (`config.py`)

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

    ChannelsConfig "1" *-- "3" ChannelLimits : um por canal
    ChannelLimits "1" o-- "0..1" MetaPolicy : só no site
    ChannelsConfig "1" *-- "1" ReviewPolicy
    BlockedTermsConfig "1" *-- "1..*" BlockedTerm
```

- **`MetaPolicy`:** os tamanhos são alvos de geração, não limites do Google (R03-A1, A8; decisão de 2026-11-25). Existe só no canal site.
- **`BlockedTerm.source`:** obrigatório, com o id do achado da pesquisa (ex.: `R02-A36`). Um teste falha se algum termo ficar sem fonte.
