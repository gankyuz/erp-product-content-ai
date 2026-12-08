# Glossário (linguagem ubíqua)

Os mesmos termos valem no código, na SPEC, nas tarefas e nos ADRs (ADR 0009, seção 9). Quando um termo novo aparecer, ele entra aqui antes de virar nome de classe.

## Domínio

| Termo | Código | Contexto | Significado |
|---|---|---|---|
| SKU | `Sku` | `shared` | Código do produto no ERP (`default_code` no Odoo). |
| Canal | `Channel` | `shared` | Onde o texto vai ser usado: `site`, `marketplace` ou `email`. |
| Erro de domínio | `DomainError` | `shared` | Uma regra de negócio recusou a operação (transição inválida, dado incoerente). |
| Produto bruto | `RawProduct` | `catalog` | Produto como veio do ERP, antes de qualquer limpeza. |
| Produto | `Product` | `catalog` | Produto normalizado, com atributos canônicos e problemas de cadastro. Antes `NormalizedProduct`. |
| Atributo canônico | `Attribute` | `catalog` | Atributo com chave e unidade definidas em `config/catalog.yaml`. Antes `NormalizedAttribute`. |
| Medida | `Measure` | `catalog` | Valor com unidade canônica (cm, g, ml); `to_canonical()` converte sem adivinhar. |
| Chave de categoria | `CategoryKey` | `catalog` | Chave da categoria no catálogo (`cozinha`), diferente do rótulo no ERP (`Casa e cozinha`). |
| Problema de cadastro | `DataIssue` | `catalog` | Defeito no dado do ERP; bloqueante impede a geração (RN-01). |
| Regras do catálogo | `CatalogRules` | `catalog` | Atributos canônicos e obrigatórios por categoria (`config/catalog.yaml`). Antes `CatalogConfig`. |
| Normalização | `normalize()` | `catalog` | Serviço de domínio: produto bruto → produto, com os problemas de cadastro. |
| Rascunho | `ContentDraft` | `content` | Texto gerado para um canal, ainda sem decisão. Antes `GeneratedContent`. |
| Conteúdo | `ContentItem` | `content` | Rascunho com todo o seu ciclo: validação, reparo, revisão e publicação. Substitui o `ReviewRecord`. |
| Estado do conteúdo | `ContentState` | `content` | `GENERATED`, `VALIDATED`, `AUTO_APPROVED`, `PENDING_REVIEW`, `APPROVED`, `EDITED`, `REJECTED`, `PUBLISHED`. |
| Achado | `ValidationFinding` | `content` | Problema encontrado no rascunho por uma política. |
| Relatório de validação | `ValidationReport` | `content` | Todos os achados de um rascunho; `passed` quando não há erro. |
| Política | `PolicySet` e `policies/*` | `content` | Regra de negócio que verifica um rascunho (RN-02, RN-03, RN-04); o `PolicySet` junta as de um canal. |
| Conjunto padrão de políticas | `PolicySet.standard_for()` | `content` | Todas as políticas determinísticas de um canal; o formato do título só onde o canal tem um (marketplace). |
| Formato do título | `TitleFormat`, `with_title_format()` | `content` | Caracteres vedados, palavra repetida e caixa alta no título do marketplace (R01, RN-03). |
| Atributos citados | `cited_attributes`, `with_cited_attributes()` | `content` | Chaves que o modelo diz ter usado; citada e não usada vira `warning` (RN-02). |
| Infantil NBCAL | `with_nbcal()`, `NBCAL_CATEGORIES` | `content` | Fórmulas, mamadeiras, bicos e chupetas: sem promoção nem semelhança com a amamentação; a frase do Ministério da Saúde é conferida na revisão (R02-S2). |
| Meta description duplicada | `check_duplicate_meta_descriptions()` | `content` | A mesma meta description em SKUs diferentes; `warning`, chamada pelo orquestrador sobre vários rascunhos (R03). |
| Regras do canal | `ChannelRules`, `ChannelLimits` | `content` | Limites por canal e política de revisão (`config/channels.yaml`). Antes `ChannelsConfig`. |
| Termos bloqueados | `BlockedTerms` | `content` | Lista de `config/blocked_terms.yaml` (RN-04), buscada sem acentos nem maiúsculas; cada termo tem `severity` e pode ter `allowed_if_attribute` (a prova). Antes `BlockedTermsConfig`. |
| Reparo | `ContentItem.repaired` | `content` | Nova geração com os erros encontrados; no máximo uma (RN-09). |
| Revisão por exceção | `ContentItem.routed` | `content` | Só vai para humano o que tem problema, é sensível ou é caro (RN-05, RN-06). |
| Decisão de roteamento | `ReviewDecision`, `Routing` | `content` | Resultado do roteamento: `AUTO_APPROVED` ou `PENDING`, com os motivos. |
| Edição | `ContentItem.edited` | `content` | Texto do revisor; passa de novo pelas políticas determinísticas, sem o juiz de IA. |
| Motivo de rejeição | `RejectionReason` | `content` | Obrigatório em toda rejeição (RN-08). |
| Registro da revisão | `ReviewStamp`, `ContentItem.review` | `content` | Quem decidiu na fila, quando, e em quantos segundos desde que o item apareceu (`review_seconds`, ADR 0005). |
| Publicável | `ContentItem.publishable` | `content` | O texto que pode ir para o ERP: só de conteúdo aprovado automaticamente, aprovado ou editado (RN-07). |
| Resultado da publicação | `PublishResult` | `publishing` | O que foi (ou seria, em dry run) escrito no ERP, com antes e depois. |
| Campos de e-commerce | `ECOMMERCE_FIELDS` | `publishing` | Campos do Odoo que recebem o texto (ADR 0004); `description_sale` nunca. |

## Aplicação e montagem

| Termo | Código | Significado |
|---|---|---|
| Porta | `application/ports.py` | Interface que um caso de uso usa: `ProductSource`, `ContentGenerator`, `FidelityJudge`, `ContentRepository`, `Publisher`, `RunLog`, `Clock`. |
| Adaptador | `infrastructure/*` | Implementação concreta de uma porta (Odoo, Groq, SQLite, JSONL). |
| Falso | `tests/fakes/*` | Implementação de teste de uma porta; nunca chama Odoo nem IA. |
| Consulta de produtos | `ProductQuery` | Quais produtos um caso de uso processa (ativos, sem descrição, por categoria, limite). |
| Caso de uso | `application/use_cases/*` | Uma ação do sistema (normalizar, gerar, revisar, publicar, avaliar) com suas portas. |
| Juiz de fidelidade | `FidelityJudge` | Segunda chamada de IA que aponta afirmações sem base nos atributos, como `warning` (ADR 0006). |
| Registro de chamada | `ModelCall`, `RunLog` | Uma linha por chamada de IA: etapa, modelo, versão do prompt, tokens (inclusive de raciocínio e em cache), `system_fingerprint`, latência (ADR 0006). |
| Montagem | `AppBuilder`, `App` | O `bootstrap.py` lê o ambiente, carrega as regras e injeta os adaptadores; o `App` entrega os casos de uso. |
| Construtor de teste | `tests/builders/*` | `a_raw_product()`, `a_product()`, `a_draft()`, `a_content_item()`: dados de teste com valores padrão válidos. |
