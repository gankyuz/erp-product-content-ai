# ERP Product Content AI

Pipeline de geração de conteúdo de produtos a partir de dados de ERP (Odoo), com verificação de fidelidade e revisão humana por exceção.

> Projeto de portfólio. Todos os dados são sintéticos.

## Status

Em construção. Prontos: contratos, regras com fonte (pesquisas R01–R07), catálogo de teste no Odoo e normalização. Próximos: extração do Odoo e gerador no Groq. Andamento em [`docs/process/TASKS.md`](docs/process/TASKS.md).

**Para entender o projeto, comece pela [visão geral](docs/visao-geral.md):** o problema, a solução e como estamos construindo.

## Como funciona

```
Odoo ──► extract ──► normalize ──► generate ──► validate ──► review ──► publish ──► Odoo
                        │                           │            │
                        ▼                           ▼            ▼
               "faltam atributos"            relatório de     fila humana
                                              validação     (FastAPI + HTMX)
```

Detalhes e regras de negócio: [`SPEC.md`](SPEC.md).

Diagramas UML (casos de uso e classes): [`docs/architecture/diagrams/`](docs/architecture/diagrams/README.md).

![Casos de uso](docs/architecture/diagrams/casos-de-uso.svg)

## Rodando localmente

Requer [uv](https://docs.astral.sh/uv/) e Docker.

```bash
cp .env.example .env
docker compose up -d          # Odoo 18 em http://localhost:8069, banco "catalogo"
uv sync --all-extras
git config core.hooksPath .githooks   # valida mensagens de commit
uv run pytest
```

Na primeira subida, o Odoo cria o banco `catalogo` e instala o `website_sale` (sem dados de demonstração), o que leva alguns minutos. Acompanhe com `docker compose logs -f odoo` e entre com `admin`/`admin`.

### Catálogo sintético

```bash
uv run erp-content seed                  # 300 produtos no Odoo local + data/seed_manifest.json
uv run erp-content seed --manifest-only  # só o manifesto, sem tocar no Odoo
```

O seed é determinístico (semente fixa) e idempotente: rodar de novo não duplica produtos. Ele planta problemas de propósito (descrição vazia, texto de fornecedor, unidades misturadas, atributos contraditórios, quase duplicados, obrigatório ausente) e registra em `data/seed_manifest.json` qual SKU tem qual problema. Só escreve num Odoo em `localhost` ou `127.0.0.1`; outro host exige `--allow-remote`. Precisa do extra `seed` (Faker), já incluído em `uv sync --all-extras`.

O seed também deixa o Odoo de desenvolvimento em português e em reais (T20): instala o `pt_BR` e o torna o único idioma e o padrão do site (e o idioma do usuário), ativa o BRL e o põe na empresa e na lista de preços. Também é idempotente, então num banco que já tem o catálogo basta rodar `uv run erp-content seed` de novo. Se a empresa já tiver lançamentos contábeis, o Odoo não deixa trocar a moeda e o seed avisa. Textos publicados antes em `en_US` continuam aparecendo no site em `pt_BR` (o Odoo mostra o valor `en_US` quando falta o `pt_BR`); a próxima publicação do item grava em `pt_BR`.

Os commits seguem o [Conventional Commits](https://www.conventionalcommits.org/pt-br/v1.0.0/); regras no [`CLAUDE.md`](CLAUDE.md#commits-conventional-commits-100).

Tecnologias e motivos de cada escolha: [`docs/architecture/stack.md`](docs/architecture/stack.md).

## Estrutura

```
.claude/agents/            agentes do projeto (ex.: pesquisador de domínio)
config/                    regras editáveis: limites por canal, termos bloqueados, estilo
data/                      saídas locais de execução (não versionado)
docs/
  architecture/            tecnologias (stack.md) e diagramas UML
  decisions/               ADRs
  process/                 quadro de tarefas e diário de orquestração
  research/                pesquisas de domínio com fontes
evals/                     dataset de referência e resultados de avaliação
src/erp_product_content_ai/
  domain/                  regras e modelo de negócio, sem I/O
    shared/                Sku, Channel, DomainError
    catalog/               produto, atributos, medidas, regras do catálogo, normalização
    content/               rascunho, achados, políticas, revisão e o agregado ContentItem
    publishing/            resultado da publicação e campos de e-commerce (ADR 0004)
  application/             casos de uso, portas e ProductQuery
  infrastructure/          adaptadores: odoo/, groq/, persistence/, runlog/, config/, devtools/seed/
  interfaces/              cli/ (comando erp-content) e web/ (fila de revisão)
  bootstrap.py             AppBuilder: lê o ambiente e monta a aplicação
tests/
  unit/                    domain/ (regras puras) e application/ (casos de uso com falsos)
  integration/             adaptadores, seed × normalização, bootstrap
  e2e/                     Odoo e Groq de verdade (pytest -m odoo / -m groq)
  architecture/            camadas, contextos e bibliotecas exclusivas
  builders/                construtores fluentes de dados de teste
  fakes/                   implementações falsas das portas
```

Camadas, contextos e regras de dependência estão no [ADR 0009](docs/decisions/0009-camadas-injecao-ddd.md) e são verificados por teste; os nomes seguem o [glossário](docs/glossario.md).

## Resultados

_A preencher: métricas da SPEC §6, exemplos lado a lado, casos de falha._

## Limitações

_A preencher._

## Como este projeto foi construído

Desenvolvido com orquestração de agentes de IA. O processo — divisão de tarefas, contratos, gates e o que os agentes erraram — está em [`docs/process/orchestration-log.md`](docs/process/orchestration-log.md).
