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
- Resultado: agente `pesquisador` (`.claude/agents/pesquisador.md`), protocolo e modelo de relatório (`docs/research/README.md`), 6 perguntas (R01–R06), tarefa T13 para aplicar os achados, dependências ligadas em `docs/TASKS.md`, avisos de "não verificado" em `config/`.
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
