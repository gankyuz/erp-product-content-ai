# Log de orquestração

Registro de como o projeto foi construído com agentes de IA. Uma entrada por tarefa ou sessão relevante. Este arquivo é material de portfólio: seja honesto sobre o que deu errado.

## Modelo de entrada

```
### AAAA-MM-DD — Txx — título
- Agente / modo: (ex.: sessão única, subagente em worktree, revisão por segundo agente)
- Contexto dado: (SPEC, contratos, cartão, arquivos)
- Resultado: (o que foi entregue; gates passaram?)
- O que a IA errou: (bugs, suposições erradas, testes que validavam o comportamento errado)
- Correção: (como foi detectado e corrigido; quem detectou: gate, humano, outro agente)
- Tempo humano: (minutos de revisão e ajuste)
- Lição: (o que mudar no próximo cartão ou no CLAUDE.md)
```

---

### 2026-11-24 — T01 — Esqueleto, SPEC e contratos
- Agente / modo: sessão única, conduzida por conversa.
- Contexto dado: discussão da ideia, escopo e cronograma.
- Resultado: SPEC, CLAUDE.md, contratos, validações de RN-02 (números), RN-03 e RN-04, roteamento RN-05/RN-06, testes, quadro de tarefas.
- O que a IA errou: _a preencher na revisão humana._
- Tempo humano: _a preencher._
- Lição: _a preencher._

### 2026-11-24 — Agente pesquisador de domínio
- Agente / modo: sessão única, conduzida por conversa.
- Motivo: o projeto não tem especialista da área. Os limites por canal, os termos bloqueados e a faixa de meta description do esqueleto eram suposições do agente, sem fonte.
- Resultado: agente `pesquisador` (`.claude/agents/pesquisador.md`), protocolo e modelo de relatório (`docs/research/README.md`), 6 perguntas (R01–R06), tarefa T13 para aplicar os achados, dependências ligadas em `docs/process/TASKS.md`, avisos de "não verificado" em `config/`.
- O que a IA errou: o esqueleto apresentou valores de configuração como "iniciais" sem deixar claro que não tinham fonte. Detectado pela pessoa responsável, não por gate.
- Lição: toda regra de domínio precisa de fonte ou de marcação explícita de suposição (regra adicionada ao CLAUDE.md).

### 2026-11-24 — R01–R06 — Pesquisas de domínio em paralelo
- Agente / modo: 6 subagentes em paralelo, um por pergunta, com as regras de `.claude/agents/pesquisador.md`. Cada um gravou só o próprio relatório; o orquestrador atualizou o quadro e fez os commits.
- Resultado: 6 relatórios com status `revisão humana`, cerca de 170 achados com fonte. Confiança alta: R04 (32 de 34) e R05 (12 de 33); R03 com 12 de 24; R01, R02 e R06 sem nenhum achado de confiança alta.
- O que deu errado:
  - A rede desta sessão bloqueou a leitura das fontes primárias (Google Search Central, portais de vendedor e desenvolvedor de Amazon e Mercado Livre, Planalto, gov.br/Anvisa, CONAR, odoo.com, Akeneo). Os agentes só leram trechos de busca, o que rebaixou a confiança. A R04 contornou lendo a documentação do Odoo direto no GitHub.
  - Conflito de instruções: o `pesquisador.md` mandava atualizar `QUESTIONS.md`, mas o orquestrador proibiu editar arquivos compartilhados para evitar escrita simultânea. Os seis agentes apontaram o conflito em vez de escolher um lado (bom comportamento).
- Correção: regra de exceção para execução em paralelo no `pesquisador.md`.
- Descobertas que mudam o projeto: Odoo 17 fora de suporte desde set/2026 (ADR 0003); limites de meta tags não são regra do Google (R03); RN-04 compara texto literal e não pega variações como "emagrecimento" (R02).
- Lição: antes de uma rodada de pesquisa, checar se a rede alcança as fontes primárias. Sem isso, o protocolo de confiança funciona, mas o resultado fica fraco.

### 2026-11-24 — Verificação de R01, R02, R03, R06 e R04 refeita para o Odoo 18
- Agente / modo: 5 subagentes em paralelo, depois de criar um ambiente próprio do projeto com 11 sites oficiais liberados na rede. Cada um editou só o próprio relatório; o orquestrador atualizou o quadro e fez os commits.
- Resultado (achados de confiança alta, antes → depois): R01 0 → 1; R02 0 → 17; R03 12 → 23; R06 0 → 4. R04 refeita para o Odoo 18 com 40 achados, quase todos de confiança alta.
- O que a primeira rodada errou e a verificação pegou: na R02, 15 de 35 achados foram corrigidos (voto da Anvisa errado, número de alegações sem fonte, norma revogada citada como vigente, termo atribuído a uma RDC que não o proíbe). Na R03, 6 de 24, incluindo um trecho tirado de um espelho em chinês. Trechos de busca parecem confiáveis, mas não são.
- Problemas de ambiente:
  - O WebFetch falhou por DNS mesmo nos sites liberados; os agentes leram as páginas com curl pelo proxy.
  - Alguns sites recusam acesso automatizado por conta própria (portal de desenvolvedores do Mercado Livre com 403, Planalto sem resposta) e outros dependem de JavaScript (central de ajuda da Amazon).
  - O modo automático negou a um agente baixar um JavaScript da Amazon para achar a origem do texto. O agente desistiu e registrou a lacuna, sem tentar contornar.
- Tempo humano: aprovação do ambiente novo e da decisão do Odoo 18.
- Lição: sempre fazer uma passada de verificação em pesquisas lidas só por trechos de busca. A taxa de correção da R02 (43%) mostra que confiança "média" sem leitura da fonte não basta para mudar configuração.

### 2026-11-25 — T13 — Aplicar pesquisa à configuração
- Agente / modo: sessão única (orquestrador), sem subagentes: tarefa pequena e dependente de decisões humanas.
- Contexto dado: relatórios R01–R06 aprovados por amostragem; duas decisões humanas (meta tags viram alvo de geração; publicar só em campos de e-commerce).
- Resultado:
  - `channels.yaml`: cada valor cita um achado ou está marcado como `ASSUMPTION`; marketplace com título 60 e destaques 125; meta tags só no site, como alvos.
  - `blocked_terms.yaml`: de 7 para cerca de 100 termos, cada um com campo `source`.
  - `brand_style.yaml`: regras de meta tags com fonte do Google.
  - SPEC (RN-03, RN-07) e ADR 0004 (campos de publicação).
  - 12 testes novos, incluindo um que exige fonte em todo termo bloqueado. 25 testes passando.
- O que a IA errou: no guia de estilo, citou números de achado da R03 de memória (A5–A7 para regras que estavam em A7, A10, A13, A29). Detectado pelo próprio orquestrador ao conferir os achados antes do commit.
- Fora do escopo, anotado nos cartões: severidade e "permitido se atributo cadastrado" (T06), busca sem acento (T06), regra NBCAL sem texto promocional (T05/T06), atributos obrigatórios por categoria (T04), métricas de mercado (T10).
- Lição: ao citar um achado, copiar o id da tabela, nunca de memória. Um teste que exige o formato do id não pega id errado, só id ausente.

### 2026-11-25 — Decisões de stack: Groq, FastAPI + HTMX e orquestração em Python
- Agente / modo: sessão única (orquestrador) para ADRs e documentação; 1 subagente pesquisador em paralelo para a R07 (Groq).
- Decisões humanas: Groq com modelos de pesos abertos; trocar Streamlit (lento) por outra interface; perguntar por que não usar framework de agentes.
- Resultado: ADR 0005 (FastAPI + HTMX), ADR 0006 (orquestração em Python puro, com reparo limitado, juiz de fidelidade, paralelismo, cache e registro por chamada), ADR 0002 atualizado (provedor Groq), RN-09 na SPEC, T14 (comparação com LangGraph), `docs/architecture/stack.md`, README com `uv`, `uv.lock` regenerado sem Streamlit.
- O que a IA errou: ao tirar as notas do diagrama de classes, as substituições de texto que acrescentariam as explicações não encontraram o trecho e falharam em silêncio. As explicações só entraram uma rodada depois, quando uma checagem com `assert` acusou o problema.
- Lição: toda substituição em lote deve falhar alto quando não acha o trecho (`assert`), nunca com `str.replace` solto.

### 2026-11-25 — Organização do repositório em pacotes (ADR 0007) e pesquisa R07
- Agente / modo: sessão única (orquestrador) para a reorganização; 1 subagente pesquisador em paralelo para a R07 (Groq).
- Pedido humano: organizar todo o repositório em pacotes, inclusive `src`, separado por responsabilidade.
- Resultado:
  - `src/erp_product_content_ai/` em 10 pacotes (`domain`, `config`, `normalization`, `generation`, `validation`, `review`, `erp`, `pipeline`, `evaluation`, `cli`), cada um reexportando seus nomes públicos; contratos divididos por assunto em `domain/`.
  - `tests/` espelhando os pacotes, mais `tests/architecture/test_dependencies.py`, que verifica quem pode importar quem e que `xmlrpc`, `yaml` e `fastapi` ficam nos seus pacotes.
  - `docs/` em `architecture/`, `decisions/`, `process/` e `research/`, com índice.
  - Arquivos movidos com `git mv`, preservando o histórico. 28 testes passando.
- O que a IA errou:
  - Ao dividir `validate.py`, um recorte de texto sem limite final copiou o arquivo inteiro para `validation/fidelity.py`. Detectado ao contar funções por módulo antes de rodar os testes.
  - O primeiro teste de sanidade da regra de arquitetura (injetar um import proibido) criou um import circular e falhou antes de o teste rodar, o que não provava nada. Refeito com uma violação sem ciclo: o teste acusou as duas violações.
- Lição: ao criar uma regra automática, provar que ela falha quando deveria. Um teste que nunca falhou não é evidência.
- R07: relatório em `docs/research/R07-groq-modelos.md`, aguardando revisão humana.

### 2026-11-25 — R07 aprovada e chave do Groq configurada
- Decisões humanas: aprovação da R07; chave da API do Groq salva pelo formulário seguro do ambiente (segredo de rede, nunca no chat nem no repositório).
- Verificação: `GET /openai/v1/models` respondeu 200 com a chave injetada pelo proxy; os três candidatos estão disponíveis na conta.
- Resultado: ADR 0002 com candidatos, parâmetros fixos por chamada, regras de limite e novas tentativas, e plano de descontinuação.

### 2026-11-25 — Contrato compartilhado e T04 (normalização)
- Agente / modo: orquestrador preparou o contrato (`config/catalog.yaml`) antes de paralelizar; T02 e T04 rodaram em subagentes, cada um numa worktree própria.
- Por que o contrato antes: a T02 cria atributos no Odoo e a T04 precisa reconhecê-los. Sem uma lista comum de nomes e unidades, cada agente inventaria a sua e o custo iria para a integração (lição do ADR 0001 aplicada a dados).
- Resultado da T04: 5 commits no padrão Conventional Commits, 142 testes, revisada pelo orquestrador (leitura do código de unidades e casos extras rodados à mão) antes do merge em `main`.
- Coordenação entre agentes: o orquestrador repassou ao agente da T02, ainda em execução, os tipos de contradição que a T04 detecta, para que o catálogo de teste gere sujeiras verificáveis e rotuladas no manifesto.
- O que deu errado: o ambiente do agente recusou ativar o hook de commit por `core.hooksPath`; o agente validou cada mensagem rodando o hook à mão.
- Para o humano revisar: decisões listadas no cartão T04 (contradição como warning, `1.000 ml` ambíguo, categoria desconhecida só como warning).

### 2026-11-25 — T02 (catálogo sintético) e integração com a T04
- Agente / modo: subagente em worktree própria, em paralelo com a T04. Durante a execução, recebeu do orquestrador os tipos de contradição que a T04 detecta e ajustou o catálogo.
- Resultado: 5 commits no padrão Conventional Commits; seed com sujeiras rotuladas; escritor do Odoo que recusa servidor não local; 194 testes depois do merge.
- Revisão do orquestrador antes do merge: proteções do escritor, diff e um teste de integração novo (`tests/integration/test_seed_normalization.py`), que passa o catálogo inteiro pela normalização. 100% das sujeiras plantadas foram encontradas e nenhum produto limpo foi acusado. O teste foi validado ao contrário: com a recusa de unidade ambígua desligada, ele falhou nos 9 casos.
- O que deu errado: o hook de commit não pôde ser ativado no ambiente do agente (validado à mão); o primeiro commit do agente incluiu sem querer a remoção de `scripts/`, e ele o refez.
- Lição: o contrato compartilhado (`config/catalog.yaml`) definido antes de paralelizar fez duas tarefas independentes encaixarem na primeira tentativa. Um teste de integração entre as duas transforma esse encaixe em garantia.
- Para o humano: rodar `docker compose up -d` e `uv run erp-content seed` (duas vezes: a segunda deve criar 0 produtos) e conferir 20 produtos no Odoo.

### 2026-11-25 — Docker na nuvem e seed contra o Odoo real
- Descoberta: o container da nuvem tem o Docker instalado e permissão para rodá-lo; só o daemon não estava ligado. As imagens `odoo:18.0` e `postgres:16` baixaram normalmente.
- Resultado: o seed da T02, escrito e testado só contra um falso servidor XML-RPC, funcionou de primeira no Odoo real: 300 produtos, 752 variantes, idempotente na segunda execução, sem SKU faltando nem atributo duplicado.
- Lição: "não há Docker" era uma suposição feita a partir de um erro de conexão. Valia ter tentado ligar o daemon antes de concluir que não dava.

### 2026-12-05 — T15: camadas, injeção de dependência, DDD e fluent interface (ADR 0009)
- Processo: ADR escrito como proposta, revisado em duas versões com a pessoa responsável (a segunda incorporou a fluent interface e as decisões sobre Pydantic no domínio, remoção do `ReviewRecord` e revalidação da edição humana), aprovado e só então executado.
- Agente / modo: um único subagente em worktree, em sequência (mudança transversal; paralelizar geraria conflito). 10 commits no padrão Conventional Commits, os 4 gates passando em cada um.
- Resultado: 4 camadas (`domain`, `application`, `infrastructure`, `interfaces`) e `bootstrap.py`; domínio em contextos (`shared`, `catalog`, `content`, `publishing`); agregado `ContentItem` imutável; 7 portas; fluent interface em `AppBuilder`, transições do `ContentItem`, `PolicySet`, `ProductQuery`, execução de casos de uso e construtores de teste. Testes: de 199 para 364, mais 1 e2e contra o Odoo real (pulado por padrão).
- Revisão do orquestrador antes do merge: gates refeitos; leitura do agregado; casos manuais — publicar pendente, publicar em dry-run, editar com termo proibido, rejeitar sem motivo válido e reparar sem erro foram todos bloqueados com a regra citada; o original ficou intacto após cada transição; `erp-content seed` montado pelo `AppBuilder` respondeu "0 created, 300 already there" contra o Odoo.
- O que o agente decidiu onde o ADR não era explícito (registrado nos commits): `PublicationOutcome` como protocolo para `content` não depender de `publishing`; dry-run ou falha não marcam como publicado; `AppBuilder.for_tests()` com substitutos que falham dizendo qual `with_*` chamar; `Sku` como `NewType`.
- O que ficou para o orquestrador: a SPEC §4 e nomes antigos de tipos em três cartões (corrigidos no commit seguinte ao merge); pastas antigas que sobraram só com cache do Python, apagadas.
- Lição: escrever a especificação (o ADR) com a pessoa antes de delegar permitiu uma refatoração de 10 commits sem perder nenhum teste.

### 2026-12-05 — T03 (extração do Odoo)
- Agente / modo: subagente em worktree, em paralelo com a T05. 4 commits; nenhum atrito com a T05 (não tocou em `bootstrap.py` nem em `groq/`).
- Resultado: leitura por variante, só leitura garantida por invólucro, 752 SKUs em cerca de 1 s. E2E contra o Odoo real: extração + normalização encontraram as 130 sujeiras do manifesto e nenhum falso positivo — a mesma garantia do teste de integração da T02/T04, agora com dados do ERP.
- Revisão do orquestrador: gates e os 10 testes `-m odoo` refeitos antes do merge.
- Para o humano: a escolha de `description_ecommerce` como descrição existente deixa de fora o texto de fornecedor em `description_sale`.

### 2026-12-05 — T05 (gerador no Groq)
- Agente / modo: subagente em worktree, em paralelo com a T03, sem conflito no merge.
- Resultado: gerador com prompt versionado (3 iterações do v1), JSON estrito e erros tipados; 3 gerações reais no `gpt-oss-120b` passaram nas políticas, com cerca de 2.400 tokens por produto.
- Achado sobre IA: mesmo instruído a não fazê-lo, o modelo atribui qualidades sem base ("resistente", "confortável"). Prompt sozinho não garante fidelidade; isso justifica o juiz (T06) e a métrica de alucinação medida contra referência humana (T10).
- Erro do orquestrador: o `config/brand_style.yaml` escrito na T13 não era YAML válido (`": "` fora de aspas). Nenhum teste pegou porque nenhum código o lia como YAML. O agente detectou e, sem permissão para mexer em `config/`, contornou lendo como texto e avisou. Corrigido com um teste que valida todos os arquivos de `config/` (provado: falha com o arquivo antigo).
- Tropeço de ambiente: depois do merge, os testes falharam porque a dependência opcional nova (`groq`) não estava instalada no ambiente principal. Regra acrescentada ao `CLAUDE.md`: `uv sync --all-extras` depois de `git pull` ou merge.
- Lição: arquivo de configuração que nenhum teste lê pode estar quebrado sem ninguém saber.

### 2026-12-06 — T06 (validações completas e juiz de fidelidade)
- Preparação do orquestrador: 10 casos de "alucinação disfarçada" escritos à mão antes da implementação (`tests/fixtures/fidelity/hidden_hallucinations.yaml`), a partir das saídas reais da T05 — 7 alucinações e 3 guardas contra falso positivo — com a regra de não alterar caso para fazer o código passar.
- Agente / modo: um subagente em worktree; 10 commits.
- Resultado: os 10 casos bateram na camada esperada; o juiz real (`gpt-oss-120b`, esforço medium) acertou os 6 casos que roda, em duas execuções, sem precisar de nova versão do prompt. A fixture não foi alterada (conferido no diff).
- Revisão do orquestrador: gates e os 6 testes reais do juiz refeitos; checagem de falso positivo no catálogo inteiro (2.181 rascunhos fiéis): nenhum achado indevido das políticas novas. Dois "achados" pareciam falso positivo e eram limitações do gerador falso (sem limite de tópicos; meta description cortada no meio de "20 cm", virando "2") — a política estava certa.
- Lição: casos escritos antes, por quem não implementa, mais os guardas contra falso positivo, dão confiança de que o juiz acusa o que deve e só isso.

### 2026-12-06 a 12-08 — T09 (publicação), e T08 e T16 interrompidas por limite de uso
- T09: subagente em worktree, 3 commits. Revisão do orquestrador: gates e os 11 testes `-m odoo` refeitos (o e2e publica de verdade em 2 produtos, lê de volta e restaura); teste explícito de que `description_sale` nunca é escrita. Merge em `main`.
- `main` ficou com 3 testes falhando de propósito: os casos H11 e H12, escritos à mão pelo orquestrador antes da implementação da T16 (e a contagem de casos). Passam quando a T16 entrar.
- T08 e T16: os dois subagentes pararam no meio pelo limite de 5 horas de uso da API. O trabalho ficou salvo nas worktrees; os agentes foram retomados de onde pararam quando o limite renovou, sem recomeçar.
- Coordenação: a T09 precisou de um método para listar itens publicáveis que a porta não tinha; o orquestrador repassou o pedido à T08 (dona do repositório) em vez de deixar a T09 mudar a porta.
- Bloqueio de ambiente: o proxy da sessão não permite alterar configurações do repositório no GitHub (descrição e tópicos do "About"); a pessoa responsável aplica pela interface.

### 2026-12-08 — T08 (fila de revisão)
- Agente / modo: subagente em worktree, retomado depois do limite de uso; rebase sobre `main` com a T09 já presente; 9 commits.
- Resultado: fila web funcionando com o servidor real (screenshots da página, da edição com erro de revalidação e da troca parcial após aprovar), SQLite, metadados de revisão e o método `publishable(channel)` pedido pelo orquestrador para a T09, com teste de contrato nos dois repositórios.
- Revisão do orquestrador: gates refeitos; leitura dos screenshots.

### 2026-12-08 — T16 (ajustes da T06) e integração das três tarefas paralelas
- Agente / modo: subagente em worktree, retomado depois do limite de uso; 4 commits. Os 13 casos à mão bateram sem alteração da fixture.
- Integração: T08, T09 e T16 foram feitas em paralelo. O merge da T16 não teve conflito no git, mas quebrou a coleta dos testes: a T08 tinha movido o adaptador `_to_raw` para `devtools/seed/raw.py`, e o teste novo da T16 importava do lugar antigo. Corrigido pelo orquestrador no commit seguinte. Lição: "merge sem conflito" não é "integração correta"; rodar a suíte inteira depois de cada merge é o que pega o conflito semântico.
- Resultado final: 677 testes e os 11 do Odoo passando; `main` sem falhas pela primeira vez desde que os casos H11–H13 foram escritos antes da implementação.
- Achado sobre IA: mesmo com o prompt v2 proibindo, o gerador ainda escreveu "plástico resistente". Reforça que fidelidade se garante com verificação (juiz e revisão humana), não só com instrução.
- Custo: a suíte foi de ~7 s para ~57 s por causa do teste de falso positivo; otimização anotada na T16.

### 2026-12-10 — T17 (telas em português) e pesquisa R08
- T17: ADR 0010 escrito pelo orquestrador antes de delegar (o inglês vinha do domínio, não da tela; a decisão foi códigos e parâmetros no domínio e tradução na interface). Subagente em worktree, 6 commits; durante a execução recebeu um pedido extra da pessoa responsável (texto da fila de demonstração em português natural). Revisão do orquestrador: gates, Odoo e2e e leitura dos screenshots. 730 testes.
- R08: atributos recomendados de alta confiança (API do Mercado Livre e normas). Das 31 entradas propostas para a base de conhecimento, o orquestrador recomendou aprovar cerca de 10: muitas eram fatos sobre rótulo e regulação, verdadeiros mas inúteis numa descrição de produto. Conclusão: a alavanca principal para textos ricos é o cadastro (atributos), não a base.

### 2026-12-11 — R09, verificação e T18 (dados do nicho)
- Pesquisa R09 (café, mel e chocolate) com as fontes oficiais liberadas na rede (Anvisa lida na íntegra); passada de verificação nos sites do setor (SCA, BSCA, ABIC) corrigiu a escala de torra e o critério de "café especial". As correções foram repassadas ao agente da T18 ainda em execução.
- T18: subagente em worktree, 7 commits. Revisão do orquestrador: fixture intacta, gates, Odoo e2e e `knowledge check` refeitos.
- Tropeço de ambiente: depois do merge, 9 testes do Odoo falharam no `main` porque o manifesto do seed (`data/seed_manifest.json`, local e fora do Git) era o do catálogo antigo. Não era defeito: rodar `erp-content seed` regenerou o manifesto. Fica a lição de que arquivo local gerado precisa ser regenerado quando o catálogo muda, e a instrução foi para o cartão.

### 2026-12-11 — Revisão humana da fila (T08 e T17)
- A pessoa responsável recriou o Odoo local, encheu a fila de demonstração e revisou os itens no navegador (Windows, Git Bash). T08 e T17 concluídas.
- Problemas encontrados no caminho e corrigidos: o Odoo subia antes de o PostgreSQL aceitar conexões depois de `down -v` (healthcheck no `docker-compose.yml`); comandos passados em formato de PowerShell para quem usa Git Bash.

### 2026-12-11 — T20 (ajustes da revisão da publicação)
- Origem: revisão humana da T09. A pessoa responsável aprovou a RN-11 ("avisos continuam podendo ser aprovados").
- Agente / modo: subagente em worktree, 6 commits; no meio da execução recebeu a troca da identidade dos commits (`Claude <noreply@anthropic.com>`, para o GitHub não marcar como não verificado), pedida por um hook do ambiente.
- Revisão do orquestrador: diff do domínio e do caso de uso lido; gates e Odoo e2e refeitos depois do merge (876 testes; 12 do Odoo com a auditoria em `pt_BR`); screenshots conferidos (produto no site em português e em R$ 27,90; item com 3 erros e Aprovar desabilitado). Backup do banco antes da mudança: `catalogo-before-t20.dump` no scratchpad da sessão.
- Decisão do agente: tirar o `en_US` dos idiomas do site (com ele, o login do backend deixava o site em inglês); o `en_US` continua ativo no Odoo.
- Tropeço: o hook de commit recusa `merge:` como tipo; merges ficam com a mensagem padrão do git.
- Em paralelo, o orquestrador escreveu à mão os 9 casos da T19 (`tests/fixtures/fidelity/selling_text_cases.yaml`) antes da implementação.
- Para a pessoa responsável: rodar o seed no Odoo local e conferir a loja em português e em reais; um dry-run mostra quais aprovados antigos a RN-11 agora recusa.
