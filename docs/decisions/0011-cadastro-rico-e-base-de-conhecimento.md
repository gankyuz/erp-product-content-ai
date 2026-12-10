# ADR 0011 — Cadastro mais rico e base de conhecimento aprovada

- **Status:** aceito (2026-12-10); os textos da base só valem depois de aprovados um a um
- **Origem:** descrições longas fiéis, porém curtas e secas (ex.: ALI-0001, mel com 5 atributos). Decisão humana: seguir os caminhos A (enriquecer o cadastro) e B (base de conhecimento aprovada).

## Contexto
O gerador só pode afirmar o que está nos dados (RN-02), e o juiz acusa o que foge disso. Com poucos atributos, um texto honesto tem duas ou três frases. Pedir textos mais longos sem dados novos faz o modelo inventar (ver o "material resistente" das T05 e T16). A riqueza precisa vir dos dados, não da IA.

## Decisão

### A. Cadastro mais rico
1. **Tipo de produto.** Novo atributo `product_type` ("Tipo de produto"), com lista controlada por categoria em `config/catalog.yaml` (ex.: alimentos → mel, café, azeite...). É a chave que liga o produto à base de conhecimento.
2. **Atributos recomendados por categoria e tipo**, vindos da pesquisa R08 (com fonte) ou marcados `ASSUMPTION`. Entram como **recomendados**, não obrigatórios: produto sem eles continua sendo gerado (RN-01 não muda), mas recebe aviso de cadastro pobre.
3. **Seed realista:** o catálogo sintético passa a preencher os atributos novos com cobertura parcial (alguns produtos ricos, outros pobres de propósito), rotulando no manifesto os produtos com cadastro pobre.
4. **Sinal de cadastro pobre:** a completude (atributos recomendados e obrigatórios preenchidos ÷ esperados para a categoria e o tipo) aparece na fila de revisão e entra nas métricas (R06).

### B. Base de conhecimento aprovada
1. **Onde:** `config/knowledge/<categoria>.yaml`.
2. **Cada entrada tem:** `id` (ex.: `K-ALI-MEL-01`), `applies_to` (categoria e, opcionalmente, tipos de produto), `text` (uma ou duas frases em português), `source` (achado da pesquisa, ex.: `R08-A12`), `status` (`proposto`, `aprovado` ou `rejeitado`), `approved_by` e `approved_at`.
3. **Só `aprovado` chega ao gerador.** Os textos nascem `proposto` a partir da pesquisa R08 e são aprovados pela pessoa responsável, um a um.
4. **Conteúdo permitido:** fatos gerais e verificáveis sobre o tipo de produto (o que é, como se conserva, características comuns ao tipo). **Proibido na base:** alegação de saúde, funcional, terapêutica, de segurança ou de desempenho, comparação e superlativo — em qualquer categoria. Toda entrada passa pelas políticas de termos bloqueados ao ser carregada; entrada que falha é recusada com erro.
5. **Categorias reguladas** (as sensíveis de `config/channels.yaml`): só entram fatos com fonte primária oficial; em `suplementos`, nenhuma alegação, nem as da lista da IN 28/2018 (essas exigem texto exato e ficam fora da base).
6. **Uso no gerador:** o prompt passa a receber as entradas aprovadas que se aplicam ao produto, como "conhecimento aprovado"; o rascunho registra quais usou em `cited_knowledge` (campo novo em `ContentDraft`).
7. **Uso na verificação:** as checagens determinísticas de número e material e o juiz tratam o texto das entradas citadas como fonte válida, além dos atributos.
8. **Comando de apoio:** `erp-content knowledge check` valida a base (fonte presente, termos bloqueados, aprovação completa) e lista o que está pendente de aprovação.

## Fora do escopo
- Interface web para aprovar entradas (por enquanto, edição do YAML com o comando de verificação).
- Fontes externas em tempo real (APIs de marketplace): continuam como trabalho futuro (R05).

## Consequências
- Mudanças no domínio: atributo `product_type` e regras do catálogo; `cited_knowledge` em `ContentDraft`; fontes adicionais nas checagens de fidelidade.
- Texto mais rico sem abrir mão da RN-02: toda frase do texto continua tendo fonte (atributo ou entrada aprovada).
- Custo de curadoria: cada entrada precisa de aprovação humana; a pesquisa R08 reduz esse custo trazendo fonte e texto prontos para revisar.
