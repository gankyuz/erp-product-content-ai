# CLAUDE.md — regras para agentes neste repositório

## Antes de começar qualquer tarefa
1. Leia `SPEC.md` (o quê), o pacote `src/erp_product_content_ai/domain/` (como os módulos conversam) e o ADR 0007 (onde cada coisa fica).
2. Leia o cartão da sua tarefa em `docs/process/TASKS.md`. Trabalhe **apenas** no escopo dele.
3. Se a tarefa exigir mudar um contrato, **pare** e proponha um ADR em `docs/decisions/` em vez de alterar.

## Conhecimento de domínio
- O projeto não tem especialista da área. **Não invente** regras de mercado, limites de plataforma, normas legais ou detalhes da API do Odoo.
- Antes de usar uma dessas informações, procure em `docs/research/`. Se não estiver lá, abra um cartão em `docs/research/QUESTIONS.md` e peça ao agente `pesquisador`, ou registre a suposição no código com `# ASSUMPTION:` e avise no log.
- Valores de `config/` vindos de pesquisa citam o relatório em comentário (ex.: `# R01-A3`).

## Contratos
- O pacote `domain/` é compartilhado por todas as tarefas paralelas. Não altere sem ADR aprovado.
- Os pacotes se comunicam apenas pelos tipos de `domain/`. Nada de dicts soltos entre pacotes.

## Organização do código (ADR 0007)
- Cada responsabilidade tem seu pacote em `src/erp_product_content_ai/`: `domain`, `config`, `normalization`, `generation`, `validation`, `review`, `erp`, `pipeline`, `evaluation`, `cli`.
- Importe do pacote, não do submódulo: `from erp_product_content_ai.domain import NormalizedProduct`.
- Respeite quem pode importar quem (tabela no ADR 0007). `tests/architecture/test_dependencies.py` falha se a regra for quebrada. Pacote novo precisa ser declarado nesse teste.
- Testes espelham os pacotes: código em `src/.../validation/` tem teste em `tests/validation/`.

## Gates (obrigatórios antes de dizer que terminou)
```bash
ruff check . && ruff format --check .
mypy src
pytest
```
Se algum falhar, a tarefa não está pronta. Relate a falha com a saída, não esconda.

## Testes
- Toda regra de negócio (`RN-xx` da SPEC) tem pelo menos um teste com o id no nome: `test_rn02_...`.
- Testes não chamam LLM real nem Odoo real. Use `FakeGenerator` e fixtures em `tests/fixtures/`.
- Não escreva testes que só confirmam o que o código já faz; escreva o comportamento esperado pela SPEC.

## Segurança
- Nunca escreva no Odoo fora de `erp/publish.py`, e nunca sem `dry_run=False` explícito. Só o pacote `erp/` pode usar `xmlrpc`.
- Nunca coloque chaves de API em código ou commits. Use `.env` (não versionado).
- Nenhum dado pessoal real. Dados de demonstração são sintéticos.

## Estilo
- Código, nomes e docstrings em inglês. Documentação (`docs/`, README, SPEC) em português.
- Python 3.11+, tipagem completa, Pydantic v2.
- Funções pequenas e puras onde possível; I/O só nas bordas (`erp/`, `generation/llm.py`, `config/loader.py`, `review/web/`).

## Ao terminar
- Atualize o status do cartão em `docs/process/TASKS.md`.
- Se mudou `domain/`, `config/` ou a lista de pacotes, atualize `docs/architecture/diagrams/classes.md` e a tabela do ADR 0007.
- Acrescente uma entrada em `docs/process/orchestration-log.md`: o que foi feito, o que deu errado, o que o humano precisa revisar.
