# ADR 0002 — Provedor e modelo de geração

- **Status:** provedor decidido (Groq, modelos de pesos abertos); modelo pendente (bloqueia T05)
- **Atualizado:** 2026-11-25

## Contexto
A geração precisa de saída estruturada confiável, bom português e custo previsível para catálogos de centenas a milhares de SKUs.

## Provedor
**Groq, com modelos de pesos abertos** (decisão de 2026-11-25).

- Custo e velocidade adequados para centenas a milhares de produtos por execução.
- API compatível com a OpenAI: o `LLMGenerator` fica simples e o provedor pode ser trocado depois.
- Narrativa de portfólio: modelos abertos com qualidade medida.
- Riscos a tratar: suporte a saída estruturada varia por modelo; qualidade em português varia; o Groq aposenta modelos com frequência; limites do plano gratuito afetam o paralelismo. Ver pesquisa R07.

## Modelos a comparar
Candidatos: os propostos na R07 (`docs/research/R07-groq-modelos.md`), separados entre **gerador** e **juiz de fidelidade** (ADR 0006).

Rodar o mesmo lote de 30 produtos do dataset de referência em 2–3 modelos e registrar:

| Critério | Modelo A | Modelo B | Modelo C |
|---|---|---|---|
| Taxa de alucinação | | | |
| Aprovação sem edição | | | |
| Saída estruturada válida (%) | | | |
| Custo por produto (R$) | | | |
| Latência média (s) | | | |
| Concordância do juiz com a revisão humana (%) | | | |

## Plano para descontinuação de modelo
- O ID exato do modelo fica em `.env` (`LLM_MODEL`, `LLM_JUDGE_MODEL`) e é registrado em cada chamada.
- Trocar de modelo exige rodar `erp-content eval` e comparar com o resultado registrado aqui antes de adotar.

## Decisão
_A preencher após a comparação._
