# ADR 0007 — Organização do repositório em pacotes por responsabilidade

- **Status:** aceito
- **Data:** 2026-11-25
- **Atualiza:** ADR 0001 (os contratos saem de `contracts.py` e vão para o pacote `domain/`)
- **Substituído em parte pelo ADR 0009 (2026-12-05):** a tabela de pacotes, as regras de importação e a estrutura de testes deram lugar às camadas (`domain`, `application`, `infrastructure`, `interfaces`, `bootstrap.py`) e aos contextos do ADR 0009. A organização de `docs/` e o mapa de caminhos antigos continuam valendo. O texto abaixo é o registro original.

## Contexto
O código estava em módulos soltos dentro de `src/erp_product_content_ai/`, e a pasta `docs/` misturava arquivos de processo, de arquitetura e de pesquisa. Com o projeto crescendo (fila web, orquestrador, integração com o Groq), módulos soltos não deixam claro quem pode depender de quem nem onde cada coisa nova deve entrar.

## Decisão

### Código (`src/erp_product_content_ai/`)

| Pacote | Responsabilidade | Pode importar |
|---|---|---|
| `domain/` | Contratos de dados, sem I/O: produtos, conteúdo, achados, revisões, publicação | nada do projeto |
| `config/` | Modelos e leitura de `config/*.yaml` | `domain` |
| `normalization/` | Etapa 2: limpar atributos, detectar problemas de cadastro | `domain`, `config` |
| `generation/` | Etapa 3: interface do gerador, gerador falso e gerador do Groq | `domain`, `config` |
| `validation/` | Etapa 4: motor de validação e uma regra por módulo | `domain`, `config` |
| `review/` | Etapas 5–6: roteamento e fila web (`review/web/`) | `domain`, `config` |
| `erp/` | Integração com o Odoo: conexão, extração e publicação | `domain` |
| `seed/` | Catálogo sintético e manifesto de sujeiras (desenvolvimento) | `domain`, `config`, `erp` |
| `pipeline/` | Orquestrador do ADR 0006 | os pacotes acima |
| `evaluation/` | Avaliação offline (SPEC §6) | `domain`, `config`, `normalization`, `generation`, `validation`, `review` |
| `cli/` | Comando `erp-content` | todos |

Regras:
- Cada pacote reexporta seus nomes públicos no `__init__.py`. Quem usa importa do pacote (`from erp_product_content_ai.domain import NormalizedProduct`), não do submódulo.
- Bibliotecas externas exclusivas: `xmlrpc` só em `erp/` (RN-07), `yaml` só em `config/`, `fastapi` só em `review/`.
- As regras acima são verificadas por `tests/architecture/test_dependencies.py`. Um pacote novo precisa ser declarado nesse teste.

### Testes
`tests/` espelha os pacotes (`tests/domain/`, `tests/validation/`...), mais `tests/architecture/` para as regras de dependência. O pytest roda com `--import-mode=importlib`, para permitir arquivos de teste com o mesmo nome em pastas diferentes.

### Documentação (`docs/`)

| Pasta | Conteúdo |
|---|---|
| `docs/architecture/` | `stack.md` e `diagrams/` |
| `docs/decisions/` | ADRs |
| `docs/process/` | `TASKS.md` e `orchestration-log.md` |
| `docs/research/` | Pesquisas de domínio |

Na raiz ficam só os arquivos que, por convenção, são procurados ali: `README.md`, `SPEC.md`, `CLAUDE.md`, `pyproject.toml`, `uv.lock`, `docker-compose.yml`, `.env.example`.

## Mapa de caminhos antigos

ADRs e pesquisas anteriores a este citam os caminhos antigos. Eles não foram reescritos, porque são registros históricos.

| Antes | Agora |
|---|---|
| `contracts.py` | `domain/` (`products.py`, `content.py`, `findings.py`, `reviews.py`, `publishing.py`) |
| `config.py` | `config/models.py` e `config/loader.py` |
| `extract.py` | `erp/extract.py` (`OdooConnection` em `erp/connection.py`) |
| `publish.py` | `erp/publish.py` |
| `normalize.py` | `normalization/normalize.py` |
| `generate.py` | `generation/base.py`, `generation/fake.py`, `generation/llm.py` |
| `validate.py` | `validation/base.py`, `lengths.py`, `blocked_terms.py`, `fidelity.py`, `defaults.py` |
| `review.py` | `review/routing.py` |
| `review_app.py` | `review/web/app.py` |
| `storage.py` (planejado) | `review/storage.py` |
| `pipeline.py` (planejado) | `pipeline/orchestrator.py` |
| `evaluate.py` | `evaluation/evaluate.py` |
| `cli.py` | `cli/main.py` |
| `docs/TASKS.md`, `docs/orchestration-log.md` | `docs/process/` |
| `docs/stack.md`, `docs/diagrams/` | `docs/architecture/` |

## Consequências
- O ponto de entrada do comando passa a ser `erp_product_content_ai.cli.main:main`; também funciona `python -m erp_product_content_ai.cli`.
- A comparação com LangGraph (T14) passa a ser registrada no ADR 0008.

## Atualização de 2026-11-25: catálogo compartilhado e pacote `seed`
- **`config/catalog.yaml`:** atributos canônicos (chave, nomes aceitos no ERP, unidade) e categorias (atributos obrigatórios e recomendados, com fonte na R05). É o contrato entre seed, extração e normalização, lido por `config.load_catalog()`.
- **Pacote `seed/`:** gera o catálogo sintético (Faker, sujeiras propositais e manifesto). Pode importar `domain`, `config` e `erp`. A escrita no Odoo continua só em `erp/`: o seed chama `erp/catalog_writer.py`, que só pode ser usado contra um Odoo de desenvolvimento.
- **Faker:** exclusivo do pacote `seed/`.
- **`scripts/` sai do repositório:** utilitários de desenvolvimento viram subcomandos do `cli` (ex.: `erp-content seed`).

