# ERP Product Content AI

Pipeline de geração de conteúdo de produtos a partir de dados de ERP (Odoo), com verificação de fidelidade e revisão humana por exceção.

> Projeto de portfólio. Todos os dados são sintéticos.

## Status

🚧 Esqueleto. Veja `docs/process/TASKS.md` para o andamento.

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
docker compose up -d          # Odoo 18 em http://localhost:8069
uv sync --all-extras
git config core.hooksPath .githooks   # valida mensagens de commit
uv run pytest
```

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
scripts/                   utilitários de desenvolvimento (seed do Odoo)
src/erp_product_content_ai/
  domain/                  contratos de dados, sem I/O
  config/                  leitura de config/*.yaml
  normalization/           etapa 2: limpar atributos
  generation/              etapa 3: gerar texto (Groq e gerador falso)
  validation/              etapa 4: uma regra por módulo
  review/                  etapas 5–6: roteamento e fila web
  erp/                     integração com o Odoo (único que lê e escreve no ERP)
  pipeline/                orquestrador (ADR 0006)
  evaluation/              avaliação offline
  cli/                     comando erp-content
tests/                     espelha os pacotes, mais regras de arquitetura
```

Quem pode importar quem está no [ADR 0007](docs/decisions/0007-organizacao-em-pacotes.md) e é verificado por teste.

## Resultados

_A preencher: métricas da SPEC §6, exemplos lado a lado, casos de falha._

## Limitações

_A preencher._

## Como este projeto foi construído

Desenvolvido com orquestração de agentes de IA. O processo — divisão de tarefas, contratos, gates e o que os agentes erraram — está em [`docs/process/orchestration-log.md`](docs/process/orchestration-log.md).
