# ERP Product Content AI

Pipeline de geração de conteúdo de produtos a partir de dados de ERP (Odoo), com verificação de fidelidade e revisão humana por exceção.

> Projeto de portfólio. Todos os dados são sintéticos.

## Status

🚧 Esqueleto. Veja `docs/TASKS.md` para o andamento.

## Como funciona

```
Odoo ──► extract ──► normalize ──► generate ──► validate ──► review ──► publish ──► Odoo
                        │                           │            │
                        ▼                           ▼            ▼
               "faltam atributos"            relatório de     fila humana
                                              validação       (Streamlit)
```

Detalhes e regras de negócio: [`SPEC.md`](SPEC.md).

Diagramas UML (casos de uso e classes): [`docs/diagrams/`](docs/diagrams/README.md).

![Casos de uso](docs/diagrams/casos-de-uso.svg)

## Rodando localmente

```bash
cp .env.example .env
docker compose up -d          # Odoo em http://localhost:8069
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Estrutura

```
config/                       regras de canal, estilo de marca, termos bloqueados
.claude/agents/               agentes do projeto (ex.: pesquisador de domínio)
docs/                         tarefas, decisões (ADRs) e log de orquestração
docs/research/                pesquisas de domínio com fontes
evals/                        dataset de referência e resultados de avaliação
scripts/                      seed do Odoo com catálogo sintético
src/erp_product_content_ai/   pipeline
tests/                        testes por regra de negócio
```

## Resultados

_A preencher: métricas da SPEC §6, exemplos lado a lado, casos de falha._

## Limitações

_A preencher._

## Como este projeto foi construído

Desenvolvido com orquestração de agentes de IA. O processo — divisão de tarefas, contratos, gates e o que os agentes erraram — está em [`docs/orchestration-log.md`](docs/orchestration-log.md).
