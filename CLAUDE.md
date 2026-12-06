# CLAUDE.md — regras para agentes neste repositório

## Antes de começar qualquer tarefa
1. Leia `SPEC.md` (o quê), o pacote `src/erp_product_content_ai/domain/` (o modelo de negócio), o ADR 0009 (onde cada coisa fica) e o [glossário](docs/glossario.md) (os nomes).
2. Leia o cartão da sua tarefa em `docs/process/TASKS.md`. Trabalhe **apenas** no escopo dele.
3. Se a tarefa exigir mudar um contrato, **pare** e proponha um ADR em `docs/decisions/` em vez de alterar.

## Conhecimento de domínio
- O projeto não tem especialista da área. **Não invente** regras de mercado, limites de plataforma, normas legais ou detalhes da API do Odoo.
- Antes de usar uma dessas informações, procure em `docs/research/`. Se não estiver lá, abra um cartão em `docs/research/QUESTIONS.md` e peça ao agente `pesquisador`, ou registre a suposição no código com `# ASSUMPTION:` e avise no log.
- Valores de `config/` vindos de pesquisa citam o relatório em comentário (ex.: `# R01-A3`).

## Contratos
- O pacote `domain/` e as portas de `application/ports.py` são compartilhados por todas as tarefas paralelas. Não altere sem ADR aprovado.
- As camadas se comunicam apenas pelos tipos do domínio e pelas portas. Nada de dicts soltos entre camadas.

## Organização do código (ADR 0009)
- Quatro camadas em `src/erp_product_content_ai/`, com dependência sempre para dentro:
  - `domain/`: regras e modelo de negócio, sem I/O; contextos `shared`, `catalog`, `content` (com o agregado `ContentItem` e as políticas) e `publishing`;
  - `application/`: casos de uso (`use_cases/`), portas (`ports.py`) e `ProductQuery`; só biblioteca padrão;
  - `infrastructure/`: adaptadores (`odoo/`, `groq/`, `persistence/`, `runlog/`, `config/`, `devtools/seed/`);
  - `interfaces/`: `cli/` (comando `erp-content`) e `web/` (fila de revisão);
  - `bootstrap.py`: único lugar que lê o ambiente e monta a aplicação (`AppBuilder`).
- Contextos sem ciclo: `catalog` não importa `content` nem `publishing`; `content` não importa `publishing`.
- Bibliotecas exclusivas: `xmlrpc` em `infrastructure/odoo/`, `yaml` em `infrastructure/config/`, `groq` em `infrastructure/groq/`, `sqlite3` em `infrastructure/persistence/`, `faker` em `infrastructure/devtools/seed/`, `fastapi` em `interfaces/web/`, `python-dotenv` em `bootstrap.py`. O domínio usa só a biblioteca padrão e Pydantic.
- Importe do pacote do contexto ou da camada, não do submódulo: `from erp_product_content_ai.domain.catalog import Product`. Dentro do próprio contexto, importe pelo submódulo.
- Casos de uso recebem as portas pelo construtor; ninguém instancia adaptador fora do `bootstrap.py`.
- `tests/architecture/test_dependencies.py` verifica camadas, contextos e bibliotecas. Camada, contexto ou biblioteca nova precisa ser declarada nesse teste.
- Testes: `tests/unit/domain/` (regras puras, sem falsos), `tests/unit/application/` (casos de uso com falsos), `tests/integration/` (adaptadores contra falsos de protocolo, seed × normalização, bootstrap), `tests/e2e/` (Odoo e Groq de verdade, marcadores `odoo` e `groq`, fora da execução padrão), `tests/architecture/`, `tests/builders/` (construtores de dados) e `tests/fakes/` (falsos das portas).

## Fluent interface (ADR 0009, seção 7)
Usada só onde há configuração em várias partes ou sequência de passos de negócio: `AppBuilder`, transições do `ContentItem`, `PolicySet`, `ProductQuery` (e `OdooDomain`), a execução de caso de uso (`app.generate_content()...execute()`) e os construtores de teste. Funções puras de uma etapa (`normalize`, `to_canonical`, cada política) continuam funções; a ordem do pipeline não é configurável.
1. **Imutável por padrão:** cada chamada devolve um objeto novo (`dataclasses.replace`, `model_copy`); nada é alterado por baixo.
2. **Operação final explícita:** `build()`, `execute()`, `check()`. Até ali, nada é chamado, gravado ou enviado.
3. **Falha cedo e com mensagem clara:** argumento inválido falha na própria chamada; o que falta, no `build()`/`execute()`, dizendo o que chamar.
4. **Uma cadeia, um tipo:** cada método devolve o mesmo tipo ou o próximo estado do mesmo conceito; nada de navegar por objetos alheios.
5. **Tipagem estrita:** métodos devolvem `Self` (ou o tipo do próximo estado), verificados pelo `mypy --strict`.
6. **Nomes de negócio:** a linguagem do [glossário](docs/glossario.md) (`only_missing_description()`, `for_channels()`), não nomes técnicos.
Cada objeto fluente tem testes de imutabilidade (a chamada não altera o original) e de falha cedo.

## Gates (obrigatórios antes de dizer que terminou)
Depois de `git pull` ou merge, rode `uv sync --all-extras` antes dos gates: dependências opcionais novas (ex.: `groq`) não são instaladas pelo `uv run`.
```bash
ruff check . && ruff format --check .
mypy src
pytest
```
Se algum falhar, a tarefa não está pronta. Relate a falha com a saída, não esconda.

## Docker na nuvem
O daemon não inicia sozinho nas sessões na nuvem. Ligue com `sudo setsid nohup dockerd > /tmp/dockerd.log 2>&1 < /dev/null &` (o `setsid` desliga o serviço do terminal; sem ele, o Docker morre quando o comando que o iniciou termina ou é interrompido) e espere `docker info` responder; depois `docker compose up -d`. O Odoo leva cerca de 1 minuto para instalar os módulos na primeira subida (procure "Modules loaded" em `docker compose logs odoo`).

## Testes
- Toda regra de negócio (`RN-xx` da SPEC) tem pelo menos um teste com o id no nome: `test_rn02_...`.
- Testes não chamam LLM real nem Odoo real (exceto `tests/e2e/`, pulados por padrão). Use os falsos de `tests/fakes/`, os construtores de `tests/builders/` (`a_raw_product()`, `a_product()`, `a_draft()`, `a_content_item()`) e, para montar a aplicação, `AppBuilder.for_tests()`.
- Não escreva testes que só confirmam o que o código já faz; escreva o comportamento esperado pela SPEC.

## Segurança
- Nunca escreva conteúdo no Odoo fora de `infrastructure/odoo/publisher.py`, e nunca sem `dry_run=False` explícito. O seed escreve só por `infrastructure/odoo/catalog_writer.py`, e só em Odoo local. Só `infrastructure/odoo/` pode usar `xmlrpc`.
- Nunca coloque chaves de API em código ou commits. Use `.env` (não versionado).
- Nenhum dado pessoal real. Dados de demonstração são sintéticos.

## Estilo
- Código, nomes e docstrings em inglês. Documentação (`docs/`, README, SPEC) em português.
- Python 3.11+, tipagem completa, Pydantic v2.
- Funções pequenas e puras onde possível; I/O só em `infrastructure/`, `interfaces/` e `bootstrap.py`.

## Commits (Conventional Commits 1.0.0)
Todo commit segue o padrão. O hook `.githooks/commit-msg` recusa mensagens fora dele; ative uma vez por clone com `git config core.hooksPath .githooks`.

- **Formato da primeira linha:** `<tipo>(<escopo>): <descrição>`, com até 72 caracteres.
- **Tipos:**
  - `feat`: funcionalidade nova;
  - `fix`: correção de bug;
  - `docs`: só documentação (SPEC, ADRs, pesquisas, diagramas);
  - `refactor`: muda o código sem mudar o comportamento;
  - `test`: só testes;
  - `build`: dependências e empacotamento (`pyproject.toml`, `uv.lock`, Docker);
  - `chore`: manutenção que não se encaixa nos outros;
  - `ci`, `perf`, `style`, `revert`.
- **Escopo:** a camada ou a área afetada, em minúsculas: `domain`, `application`, `infrastructure`, `interfaces`, `bootstrap`; para mudança só num ponto, o contexto ou adaptador (`catalog`, `content`, `publishing`, `odoo`, `groq`, `persistence`, `seed`, `cli`, `web`, `config`); fora do código, `architecture`, `research`, `adr`, `diagrams`, `process`, `deps`. Omita se a mudança for transversal.
- **Descrição:** em português, no imperativo, começando com letra minúscula e sem ponto final. Ex.: `feat(validation): detecta termos bloqueados sem acento`.
- **Corpo (opcional):** explica o porquê, não o como.
- **Rodapé:** cite tarefas e pesquisas com `Refs: T04, R05`. Mudança que quebra contrato (`domain/`, portas de `application/ports.py`, formato de `config/`) leva `!` depois do escopo e o rodapé `BREAKING CHANGE: <o que muda>`.
- **Um commit por mudança lógica.** Não misture refatoração com funcionalidade nova.

## Ao terminar
- Atualize o status do cartão em `docs/process/TASKS.md`.
- Se mudou `domain/`, as portas, as camadas ou o formato de `config/`, atualize `docs/architecture/diagrams/classes.md` (e as imagens) e, se for o caso, o [glossário](docs/glossario.md).
- Acrescente uma entrada em `docs/process/orchestration-log.md`: o que foi feito, o que deu errado, o que o humano precisa revisar.
