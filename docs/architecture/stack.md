# Tecnologias

Onde cada tecnologia entra, por que foi escolhida e qual decisão sustenta a escolha. As versões são as mínimas declaradas no `pyproject.toml`; as versões exatas instaladas ficam no `uv.lock`.

## Visão geral

```
             ┌──────────── Docker ────────────┐
             │  Odoo 18 (Community)            │
             │  PostgreSQL 16                  │
             └──────────────┬──────────────────┘
                            │ API externa (XML-RPC/JSON-RPC)
┌───────────────────────────▼───────────────────────────────┐
│ Python 3.11+ · Pydantic v2 · camadas e DDD (ADR 0009)     │
│                                                           │
│  extract → normalize → generate ⇄ validate → review       │
│                          │  ▲                    │        │
│            orquestrador em Python puro (ADR 0006)│        │
│                          ▼  │                    ▼        │
│                Groq · modelos abertos    FastAPI + HTMX   │
│                (gerador e juiz)          fila de revisão  │
└───────────────────────────────────────────────────────────┘
```

## Por camada

| Camada | Tecnologia | Versão | Para quê | Por quê | Decisão |
|---|---|---|---|---|---|
| Linguagem | Python | 3.11+ | Todo o pipeline | Ecossistema de IA e dados; tipagem moderna | — |
| Modelo de domínio | Pydantic | v2 (≥ 2.6) | Tipos do domínio (imutáveis onde o ciclo de vida importa) e validação do JSON gerado pela IA | Valida e documenta os dados no mesmo lugar; permitido no domínio como ferramenta de modelagem, não de I/O | ADR 0001, ADR 0009 |
| Configuração | YAML (PyYAML) + python-dotenv | ≥ 6.0 / ≥ 1.0 | Regras em `config/` (lidas por `infrastructure/config/` e devolvidas como regras do domínio); `.env` lido só pelo `bootstrap.py` | Regras editáveis sem programar; segredos fora do Git | ADR 0009 |
| ERP | Odoo Community | 18.0 | Fonte dos produtos e destino do conteúdo | Open source, API externa completa; versão com suporte até set/2027 | ADR 0003, R04 |
| Banco do ERP | PostgreSQL | 16 | Banco do Odoo | Exigido pelo Odoo | — |
| Integração com o ERP | `xmlrpc.client` (biblioteca padrão) | — | Ler e escrever produtos, só em `infrastructure/odoo/` | Sem dependência extra; API oficial do Odoo | R04, ADR 0009 |
| Campos de publicação | `description_ecommerce`, `website_description`, `website_meta_*` | — | Onde o texto aprovado é gravado | Nunca em `description_sale`, que vai para pedidos e notas | ADR 0004 |
| IA (provedor) | Groq | — | Gerar texto e julgar fidelidade | Rápido e barato; modelos de pesos abertos; API compatível com a OpenAI | ADR 0002 |
| IA (modelos) | Candidatos da R07: `openai/gpt-oss-120b`, `openai/gpt-oss-20b` e `qwen/qwen3.8-27b` (preview, só para avaliação) | — | Gerador e juiz | Escolha após comparação com o mesmo lote | ADR 0002, R07 |
| Orquestração | Python puro: `asyncio` + `tenacity` | — | Gerar, validar, julgar, reparar, rotear | Fluxo fixo e medível; sem framework de agentes | ADR 0006 |
| Fila de revisão | FastAPI + Jinja2 + HTMX, servidos pelo uvicorn | ≥ 0.115 / ≥ 3.1 / — / ≥ 0.30 | Aprovar, editar e rejeitar | Rápida (troca só o trecho que mudou); reaproveita os contratos Pydantic | ADR 0005 |
| Armazenamento da fila e das execuções | SQLite + JSONL (`data/runs/`) | — | Registros de revisão; log de cada chamada de IA | Sem servidor extra; fácil de inspecionar | ADR 0005, ADR 0006 |
| Dados sintéticos | Faker | ≥ 24.0 | Catálogo fictício no Odoo | Nenhum dado real no portfólio | — |
| Testes | pytest | ≥ 8.0 | Testes por regra de negócio: `unit/`, `integration/`, `e2e/` (marcadores `odoo` e `groq`, fora da execução padrão), `architecture/`, com `builders/` e `fakes/` | Padrão em Python | ADR 0009 |
| Qualidade de código | ruff + mypy (modo estrito) | ≥ 0.4 / ≥ 1.9 | Lint, formatação e tipos | Checks obrigatórios antes de concluir tarefa | CLAUDE.md |
| Organização do código | 4 camadas (domínio, aplicação, infraestrutura, interfaces) + `bootstrap.py`; DDD tático (contextos `shared`, `catalog`, `content`, `publishing`; agregado `ContentItem`; portas) | — | Regras de negócio no domínio, sem I/O; integrações trocáveis atrás de portas | Dependência sempre para dentro, contextos sem ciclo e bibliotecas exclusivas verificados por teste | ADR 0009 (substitui a tabela do ADR 0007) |
| Injeção de dependência | Manual, no `AppBuilder` (`bootstrap.py`) | — | Montar a aplicação com Odoo e Groq, ou com falsos nos testes | Sem biblioteca de contêiner: explícito e fácil de depurar | ADR 0009 |
| Fluent interface | `AppBuilder`, `ContentItem`, `PolicySet`, `ProductQuery`, `OdooDomain`, execução de caso de uso, construtores de teste | — | Montagem, consultas e ciclo de vida lidos como o processo de negócio | Imutável, com operação final explícita e falha cedo; tipada com `Self` | ADR 0009 |
| Dependências | uv | — | Instalar e travar versões (`uv.lock`) | Rápido; lock reprodutível | — |
| Diagramas | Mermaid + SVG | Mermaid 11.4.1 (imagens) | Diagramas UML em `docs/architecture/diagrams/` | O GitHub renderiza Mermaid sem ferramenta extra | — |

## Desenvolvimento com agentes de IA

| Item | Tecnologia | Onde |
|---|---|---|
| Agentes | Claude Code com subagentes em paralelo | `CLAUDE.md`, `docs/process/TASKS.md` |
| Pesquisa de domínio | Agente `pesquisador` | `.claude/agents/pesquisador.md`, `docs/research/` |
| Registro do processo | Diário de orquestração | `docs/process/orchestration-log.md` |

## Experimentos planejados

| Experimento | Objetivo | Tarefa |
|---|---|---|
| Mesmo fluxo em LangGraph | Comparar com a versão em Python puro: código, testes, latência, custo e taxa de alucinação | T14, ADR 0008 |

## Pendências
- Modelos do Groq: candidatos aprovados (R07); a escolha final depende da comparação do ADR 0002.
- O SDK de IA (SDK oficial do Groq ou SDK da OpenAI apontando para o Groq) entra no `pyproject.toml` na T05.
