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
