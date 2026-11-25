# CLAUDE.md — regras para agentes neste repositório

## Antes de começar qualquer tarefa
1. Leia `SPEC.md` (o quê) e `src/erp_product_content_ai/contracts.py` (como os módulos conversam).
2. Leia o cartão da sua tarefa em `docs/TASKS.md`. Trabalhe **apenas** no escopo dele.
3. Se a tarefa exigir mudar um contrato, **pare** e proponha um ADR em `docs/decisions/` em vez de alterar.

## Conhecimento de domínio
- O projeto não tem especialista da área. **Não invente** regras de mercado, limites de plataforma, normas legais ou detalhes da API do Odoo.
- Antes de usar uma dessas informações, procure em `docs/research/`. Se não estiver lá, abra um cartão em `docs/research/QUESTIONS.md` e peça ao agente `pesquisador`, ou registre a suposição no código com `# ASSUMPTION:` e avise no log.
- Valores de `config/` vindos de pesquisa citam o relatório em comentário (ex.: `# R01-A3`).

## Contratos
- `contracts.py` é compartilhado por todas as tarefas paralelas. Não altere sem ADR aprovado.
- Módulos se comunicam apenas pelos tipos de `contracts.py`. Nada de dicts soltos entre módulos.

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
- Nunca escreva no Odoo fora de `publish.py`, e nunca sem `dry_run=False` explícito.
- Nunca coloque chaves de API em código ou commits. Use `.env` (não versionado).
- Nenhum dado pessoal real. Dados de demonstração são sintéticos.

## Estilo
- Código, nomes e docstrings em inglês. Documentação (`docs/`, README, SPEC) em português.
- Python 3.11+, tipagem completa, Pydantic v2.
- Funções pequenas e puras onde possível; I/O nas bordas (`extract`, `publish`, `generate`).

## Ao terminar
- Atualize o status do cartão em `docs/TASKS.md`.
- Se mudou `contracts.py`, `config.py` ou a lista de módulos, atualize `docs/diagrams/classes.md`.
- Acrescente uma entrada em `docs/orchestration-log.md`: o que foi feito, o que deu errado, o que o humano precisa revisar.
