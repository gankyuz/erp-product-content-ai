# ADR 0002 — Provedor e modelo de geração

- **Status:** provedor decidido (Groq, modelos de pesos abertos); candidatos definidos (R07); escolha final após a comparação (bloqueia T05)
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
Candidatos da pesquisa R07 (aprovada em 2026-11-25). Os três IDs foram confirmados na conta do projeto pela API (`GET /openai/v1/models`) em 2026-11-25.

| Papel | Modelo | Status no Groq | Observação | Base |
|---|---|---|---|---|
| Gerador A (principal) | `openai/gpt-oss-120b` | produção | Pesos abertos, JSON Schema estrito, cache de prompt, Batch com 50% de desconto | R07-A1, A3, A6, A11–A13 |
| Gerador B (barato e reserva) | `openai/gpt-oss-20b` | produção | Mesmas garantias de schema, metade do preço; português a conferir com atenção | R07-A1, A3, A6, A11 |
| Gerador C (controle) | `qwen/qwen3.8-27b` | **preview** | **Só para avaliação.** Outra família; 5 a 7 vezes mais caro; fora do DPA | R07-A2, A5, A6, A20 |
| Juiz principal | `openai/gpt-oss-120b` com `reasoning_effort: "medium"` | produção | Se o gerador escolhido for o 20B, o juiz fica com o modelo de outro tamanho | R07-A6, A10 |
| Juiz alternativo | `qwen/qwen3.8-27b` | **preview** | Família diferente do gerador, para medir se o juiz "concorda" com erros do próprio modelo | R07-A2, A6, A10 |

Descartados: Llama 3.x, Muse e MiniMax (só Enterprise e, em parte, sem JSON Schema estrito); `gpt-oss-safeguard-20b` (feito para moderação) (R07-A1, A2, A6, A15).

## Parâmetros fixos por chamada
- `response_format` com `json_schema` e `strict: true`, sem streaming e sem tools (R07-A6, A8).
- Resposta do modelo validada por um modelo Pydantic próprio (`extra="forbid"`, sem valores padrão), depois convertido em `GeneratedContent` (R07-A7).
- Limites de tamanho continuam na validação determinística (RN-03), sem depender de `maxLength` no schema (R07-A7).
- `reasoning_format: "hidden"`; `reasoning_effort` explícito: `low` no gerador GPT-OSS, `none` no gerador Qwen, `medium` no juiz; `max_completion_tokens` com folga para o raciocínio (ex.: 4.096) (R07-A10).
- `temperature` entre 0,2 e 0,7, nunca 0; `seed` fixo, sabendo que não garante determinismo (R07-A29, A32).
- Registrar `system_fingerprint`, `reasoning_tokens`, tokens de entrada e saída em cada chamada (ADR 0006).
- Instruções, exemplos e schema sempre no início do prompt, com texto fixo, para aproveitar o cache (R07-A13).

## Regras
- **Modelo em preview não vai para produção.** Só pode ser adotado se o Groq o promover a produção (R07-A2, A20, A26).
- **Plano da conta do projeto: Free** (confirmado no console do Groq em 2026-11-25: 30 RPM, 1.000 requisições/dia, 8.000 TPM e 200.000 tokens/dia por modelo, para os três candidatos).
- **Plano Free** serve para desenvolvimento e para esta comparação: cerca de 38 produtos por dia por modelo, com concorrência 1 a 2. Catálogo inteiro exige o plano Developer (R07-A15, A17).
- **Limite por tokens por minuto**, não por requisições: 80% do TPM e no máximo 8 chamadas simultâneas no plano Developer. Os cabeçalhos `x-ratelimit-*-requests` são por dia (R07-A16, A17, A18).
- **Uma só camada de novas tentativas:** cliente com `max_retries=0` e `tenacity` no orquestrador. 429 espera o `retry-after`; 5xx e timeout com espera exponencial; 404 ou modelo inexistente interrompe a execução com alerta de descontinuação (R07-A18, A19, A20, A31).
- **SDK recomendado:** `groq` (`AsyncGroq`), isolado pelos protocolos `ContentGenerator` e `FidelityJudge`. Decisão final na T05 (R07-A29, A30, A31).
- **Dados:** o Groq não treina com entradas e saídas e guarda logs por até 30 dias. O projeto não envia dados pessoais (SPEC §3). Ativar retenção zero (ZDR) se o Batch não for usado (R07-A24, A25, A26).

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
O Groq não garante prazo mínimo: em 2026 houve avisos de 8 a 60 dias antes do desligamento (R07-A20 a A23).

1. O ID exato do modelo fica em `.env` (`LLM_MODEL`, `LLM_JUDGE_MODEL`) e é registrado em cada chamada.
2. No início de cada execução, o pipeline consulta `GET /openai/v1/models` e aborta com mensagem clara se um dos modelos não estiver na lista.
3. Manter um **modelo reserva já avaliado** (hoje, o `gpt-oss-20b` para o 120B), com o resultado de `erp-content eval` registrado neste ADR.
4. Revisar mensalmente `console.groq.com/docs/deprecations` e assinar os avisos por e-mail do Groq.
5. Trocar de modelo só depois de rodar `erp-content eval` e comparar com o resultado registrado aqui.

Risco aceito: os dois candidatos de produção são da mesma família (GPT-OSS). Se o Groq retirar a família, os dois saem juntos; hoje a única reserva de outra família é o Qwen, que está em preview.

## Decisão
_A preencher após a comparação._
