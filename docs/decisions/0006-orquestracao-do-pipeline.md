# ADR 0006 — Orquestração do pipeline em Python, sem framework de agentes

- **Status:** aceito
- **Data:** 2026-11-25
- **Caminhos:** atualizados pelo ADR 0007 (orquestrador em `pipeline/orchestrator.py`)

## Contexto
O pipeline faz, para cada produto e canal, uma sequência **fixa** de passos que envolvem IA: gerar o texto, validar, julgar a fidelidade e, se preciso, reparar. O diferencial do projeto é medir a taxa de alucinação (SPEC §6), o que exige controle total sobre cada chamada: prompt exato, versão do prompt, modelo, tokens e resultado.

Frameworks de IA foram considerados:

| Framework | Feito para | Neste projeto |
|---|---|---|
| CrewAI, AutoGen | Vários agentes que se coordenam sozinhos | O fluxo é definido por nós; não há decisão autônoma de passos |
| LangChain | Encadear chamadas, trocar provedores, RAG, ferramentas | Um provedor, sem RAG, cadeias curtas |
| LangGraph | Fluxos com estado, desvios e pausas humanas com retomada | A pausa humana é uma fila assíncrona (SQLite), não estado de agente |
| LlamaIndex | Busca em documentos (RAG) | A entrada são atributos estruturados do ERP |

## Decisão
O orquestrador é **código Python explícito**, com bibliotecas pequenas em vez de framework.

### Fluxo por produto e canal
1. **Gerar:** `ContentGenerator.generate()` recebe só os atributos validados e devolve JSON validado pelo Pydantic (`GeneratedContent`).
2. **Validar:** checagens determinísticas de `validate.py` (RN-02, RN-03, RN-04).
3. **Julgar:** um `FidelityJudge` (segunda chamada de IA, com prompt próprio) aponta afirmações sem base nos atributos, em nível `warning`.
4. **Reparar:** se houver `error`, no máximo **uma** nova geração, recebendo a lista de erros. O resultado passa de novo pelos passos 2 e 3.
5. **Rotear:** `review.route()` decide entre aprovação automática e fila (RN-05, RN-06).

### Em volta do fluxo
- **Paralelismo:** `asyncio` com semáforo, limitado pelos limites de requisições e tokens do provedor (R07).
- **Novas tentativas:** só para falhas temporárias (limite de requisições, timeout, erro 5xx), com espera exponencial (`tenacity`). Falha de validação **não** é falha temporária: vai para o reparo, não para nova tentativa.
- **Cache:** chave = hash dos atributos normalizados + canal + modelo + versão do prompt. Reexecutar não paga duas vezes.
- **Registro por chamada:** etapa (gerar, julgar, reparar), modelo, versão do prompt, tokens, latência, custo estimado e resultado da validação, em `data/runs/`. É a base do relatório de avaliação (T10).
- **Provedor:** Groq, pela API compatível com a OpenAI (ADR 0002). O código depende só dos protocolos `ContentGenerator` e `FidelityJudge`; trocar de provedor é trocar a implementação.

## Por que não um framework
1. **Medição:** frameworks montam prompts internamente, acrescentam instruções e refazem chamadas automaticamente. Cada camada escondida é uma variável fora de controle na avaliação.
2. **Testes:** com protocolos e implementações falsas (`FakeGenerator`), o pipeline inteiro roda nos testes sem chamar IA.
3. **Tamanho:** o orquestrador cabe em cerca de 100 a 150 linhas; um framework traria dezenas de dependências.
4. **Estabilidade:** o catálogo do Groq muda com frequência; somar a isso as mudanças de API de um framework aumenta a manutenção.
5. **Depuração:** o erro aponta para o código do projeto, não para camadas internas.

## Quando rever
- Se o fluxo ficar dinâmico (ex.: o modelo decide consultar a API do marketplace ou buscar ficha técnica).
- Se o projeto passar a usar vários provedores ou RAG.
- Depois da T14, que implementa o mesmo fluxo em LangGraph e compara os dois (ADR 0008).

## Consequências
- `ContentGenerator` ganha `repair(product, channel, content, errors)`, e surge o protocolo `FidelityJudge`. Ambos ficam em `generation/base.py` e `validation/` (módulo próprio para o juiz), não em `domain/`.
- Nova regra de negócio RN-09 na SPEC (limite de reparo e revalidação).
- T11 implementa o orquestrador; T14 faz a comparação com LangGraph.
