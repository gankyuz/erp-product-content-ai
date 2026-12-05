# ADR 0001 — Contratos antes da implementação

- **Status:** aceito; caminhos atualizados pelo ADR 0007 (`contracts.py` → pacote `domain/`)
- **Data:** 2026-11-24
- **Substituído em parte pelo ADR 0009 (2026-12-05):** a regra "contratos num pacote só" deu lugar aos contextos do domínio (`shared`, `catalog`, `content`, `publishing`) e às portas de `application/ports.py`. Contratos antes da implementação continuam valendo. O texto abaixo é o registro original.

## Contexto
O projeto será desenvolvido com vários agentes de IA trabalhando em paralelo, cada um numa worktree. Sem interfaces fixas, cada agente inventa seu próprio formato de dados e o custo vai para a integração.

## Decisão
- Todos os tipos trocados entre etapas ficam em `src/erp_product_content_ai/contracts.py` (Pydantic v2).
- Módulos dependem apenas de `contracts.py` e `config.py`, nunca uns dos outros, exceto `publish` → `extract.OdooConnection`.
- A geração fica atrás do protocolo `ContentGenerator`, com `FakeGenerator` determinístico para testes e avaliação offline.
- Alterar um contrato exige um novo ADR.

## Consequências
- Tarefas da onda 1 podem rodar em paralelo sem conflito.
- Mudanças de contrato ficam mais lentas de propósito.
- Risco: contratos errados no início. Mitigação: revisar após a onda 1 e registrar ajustes em ADR.
