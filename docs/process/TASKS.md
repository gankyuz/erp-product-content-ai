# Quadro de tarefas

Cada cartão é pequeno o bastante para um agente em uma sessão limpa, numa worktree própria. Os caminhos de código são relativos a `src/erp_product_content_ai/` (organização no ADR 0009). Comece só quando as dependências estiverem `pronto`.

Status: `aberto` · `em andamento` · `revisão humana` · `pronto`

Perguntas de pesquisa (R01–R07) ficam em `docs/research/QUESTIONS.md` e são feitas pelo agente `pesquisador`. Uma tarefa que depende de um `Rxx` só começa depois que o relatório estiver `aprovado`.

## Ondas de paralelismo

```
Onda 0 (humano)    T01
Onda P (pesquisa)  R01  R02  R03  R04  R05  R06   ← agente `pesquisador`, em paralelo
Onda 1 (paralelo)  T02  T04  T05  T06  T08  T13
Onda 2 (paralelo)  T03  T07✓ T09  T10
Onda 3             T11
Onda 4 (paralelo)  T12 (humano)  T14
```

---

### T01 — Contratos, SPEC e esqueleto · `pronto`
Base para todo o resto. Mudanças a partir daqui exigem ADR.

### T02 — Seed do Odoo com catálogo sintético · `revisão humana` (rodar com Docker)
- **Arquivos:** `seed/` (novo pacote), `erp/catalog_writer.py`, subcomando `erp-content seed` em `cli/`, `docker-compose.yml`, `tests/seed/`, `tests/erp/test_catalog_writer.py`, `tests/architecture/test_dependencies.py` (declarar `seed`). Remover `scripts/seed_odoo.py` e a pasta `scripts/`.
- **Depende de:** T01, R04, R05, `config/catalog.yaml`, ADR 0007 (atualização do seed)
- **Contrato:** categorias e atributos vêm de `config/catalog.yaml`. Nomes de atributo no Odoo = um dos `labels` do catálogo. Nomes de categoria no Odoo = `label` da categoria.
- **Catálogo:** 200 a 500 produtos, cobrindo todas as categorias do catálogo, determinístico (semente fixa), idempotente (não duplica produto já existente). Variantes por cor e tamanho em moda, seguindo a R04 (Odoo 18): `type='consu'`, linhas de atributo no template, SKU (`default_code`) em cada variante, buscar valor de atributo antes de criar.
- **Sujeiras propositais, rotuladas por SKU em `data/seed_manifest.json`:**
  - cerca de 15% sem descrição;
  - cerca de 10% com texto copiado de fornecedor;
  - unidades misturadas (`"50mm"`, `"5 cm"`, `"0,05m"`, `"1,2 kg"`, `"350ml"`);
  - cerca de 5% com atributos contraditórios;
  - cerca de 5% quase duplicados;
  - cerca de 5% sem atributo obrigatório da categoria.
- **Banco:** o `docker-compose.yml` cria o banco `catalogo` com `website_sale` instalado e sem dados de demonstração (R04). Credenciais de desenvolvimento só no `.env`.
- **Segurança:** `catalog_writer` recusa rodar se `ODOO_URL` não apontar para `localhost` ou `127.0.0.1`, salvo flag explícita.
- **Testes:** geração determinística; manifesto cobre cada tipo de sujeira na proporção pedida; escrita testada com um falso servidor XML-RPC (sem Odoo real); idempotência.
- **Revisão humana:** rodar `docker compose up -d` e `erp-content seed` na sua máquina (este ambiente não tem Docker) e conferir 20 produtos ao acaso no Odoo.
- **Entregue:** pacote `seed/` (`generator`, `kinds`, `units`, `manifest`, `models`), `erp/catalog_spec.py` e `erp/catalog_writer.py`, comando `erp-content seed`, `docker-compose.yml` criando o banco `catalogo` com `website_sale` e sem demonstração. `scripts/` removido.
- **Sujeiras:** as do cartão, mais `ambiguous_unit` (3%, ex.: `1.200 g`) e `mixed_units` (20%, `ASSUMPTION`). Contradições só dos três tipos que a T04 detecta, com o subtipo no manifesto.
- **Integração com a T04:** `tests/integration/test_seed_normalization.py` normaliza o catálogo inteiro e confere que toda sujeira plantada é encontrada e que produto limpo não é acusado. Resultado em 300 produtos: 100% das sujeiras detectadas, 0 falsos problemas.
- **Verificado com Docker (2026-11-25, na nuvem):** o compose criou o banco `catalogo` com 63 módulos em cerca de 1 minuto; `erp-content seed` criou 300 produtos e 752 variantes em cerca de 4 minutos; a segunda execução criou 0. No Odoo: nenhuma variante sem SKU, nenhum valor de atributo duplicado, categorias com o `label` do catálogo. O Odoo cria sozinho 1 produto padrão, que aparece nas contagens.
- **Falta (humano):** abrir uns 20 produtos e julgar se parecem de uma loja real. O texto foi gravado sem o idioma pt_BR carregado.

### T03 — Extração do Odoo · `pronto` (2026-12-05)
- **Arquivos:** `infrastructure/odoo/product_source.py` (`OdooProductSource`, com `OdooDomain`), `tests/integration/odoo/test_product_source.py`, `tests/fixtures/odoo_*.json`
- **Depende de:** T02 (para teste manual); testes usam fixtures gravadas
- **Da T02 e T04:** produtos com variantes (moda) não têm SKU no modelo: cada variante tem `<sku>-<cor>-<tamanho>`. Atributos devem ser lidos das linhas do modelo (R04). Medidas vindas de campos numéricos do Odoo precisam vir com a unidade. O adaptador mínimo em `tests/integration/test_seed_normalization.py` mostra o formato que a normalização espera.
- **Aceite:** `OdooProductSource.fetch(query)` (porta `ProductSource`) retorna `RawProduct` para todos os produtos do seed; os filtros da `ProductQuery` são traduzidos por `OdooDomain`; sem escrita no Odoo.
- **Entregue:** `OdooProductSource.fetch(query)` lê os 752 SKUs em cerca de 1 s (lotes de 200), só leitura (um invólucro recusa qualquer outro método). Cliente XML-RPC separado em `infrastructure/odoo/rpc.py`. Testes com respostas gravadas do Odoo real (`tests/fixtures/odoo/`, regravar com `uv run python -m tests.e2e.record_odoo_fixtures`) e e2e (`-m odoo`).
- **E2E com a normalização, lendo do Odoo de verdade:** os 752 SKUs do manifesto, sem faltar nem sobrar; 130 sujeiras de atributo, todas detectadas; 0 falsos positivos em 693 variantes limpas.
- **Decisões:**
  - `existing_description` vem de `description_ecommerce` (o que a loja mostra e onde a publicação grava, ADR 0004); `description_sale` não entra, porque vai para pedido e nota;
  - preço = `lst_price` (inclui acréscimo da variante); filtro fixo `sale_ok = True` (exclui o produto de entrega que o Odoo cria);
  - vários valores numa linha sem variante viram texto unido por ", " (medida assim vira `unit_unknown`, sem perda silenciosa);
  - variante sem SKU é pulada com aviso; `image_urls` fica vazio (imagens fora do escopo).
- **Para decidir (humano):** como `description_sale` não é lido, o texto copiado de fornecedor que o seed plantou ali não aparece para o pipeline: hoje todos os produtos contam como "sem descrição".

### T04 — Normalização · `pronto` (2026-11-25)
- **Arquivos:** `normalization/` (dividir por responsabilidade: unidades, atributos, problemas de cadastro), `tests/normalization/`
- **Depende de:** T01, R05, `config/catalog.yaml`
- **Contrato:** reconhece atributos pelos `labels` de `config/catalog.yaml` (`CatalogConfig.key_for_label`); converte medidas para a unidade canônica do catálogo (cm, g, ml); obrigatórios e recomendados por categoria vêm de `CatalogConfig.required_for` e de `recommended`. `REQUIRED_ATTRIBUTES` em código deixa de existir.
- **Aceite:**
  - conversão de unidades com, no mínimo, `"50mm"`, `"5 cm"`, `"0,05m"`, `"1,2 kg"`, `"350ml"`, `"1 L"`, vírgula e ponto decimais;
  - atributo com nome desconhecido vira `DataIssue` `warning` (`unknown_attribute`), sem derrubar o produto;
  - valor de medida que não dá para interpretar vira `DataIssue` (`unit_unknown`);
  - obrigatório ausente vira `BLOCKING` (`missing_attribute`), recomendado ausente vira `warning`;
  - contradições (ex.: tamanho P com medida incompatível) viram `DataIssue`; documentar no código quais contradições são detectadas;
  - testes `test_rn01_*` para os casos bloqueantes;
  - nenhum teste depende do seed: casos construídos à mão a partir de `config/catalog.yaml`.
- **Entregue:** pacote dividido em `units`, `attributes`, `categories`, `contradictions`, `completeness`, `issues` e `normalize`; `normalize(product, catalog)`; métodos `CatalogConfig.category_key()` e `recommended_for()`. 142 testes no total.
- **Contradições detectadas:** mesmo atributo com valores diferentes (medidas comparadas já convertidas); `net_weight > weight`; `net_volume > capacity` (`ASSUMPTION`). Não detecta tamanho contra medidas do corpo nem nome contra atributos (sem dados no catálogo).
- **Decisões a revisar (humano):**
  - contradição hoje é `warning` e descarta os valores conflitantes; se o atributo for obrigatório, o produto acaba bloqueado por ausência;
  - atributo desconhecido é descartado com `warning`;
  - `True` em atributo de texto (ex.: "Selo Inmetro") vira `invalid_value`;
  - `1.000 ml` e `1.200 g` são recusados como ambíguos (`unit_unknown`), embora sejam formatos comuns no Brasil;
  - categoria desconhecida é só `warning`: uma categoria sensível escrita errado escapa da RN-05.
- **Para a T03:** peso e medidas vindos de campos numéricos do Odoo precisam vir com a unidade, senão viram `unit_unknown`.

### T05 — Geração com LLM · `revisão humana` (ler as saídas)
- **Arquivos:** `infrastructure/groq/generator.py` (`GroqContentGenerator`), `infrastructure/groq/prompts/`, `tests/integration/groq/`, `tests/e2e/` (marcador `groq`), `docs/decisions/0002-*.md`
- **Depende de:** T01, R07, decisão do modelo no ADR 0002
- **Aceite:** `GroqContentGenerator` (porta `ContentGenerator`; Groq, API compatível com a OpenAI) devolve `ContentDraft` válido para os 3 canais; implementa `generate()` e `repair()` (ADR 0006); prompt versionado; tokens registrados; teste de integração marcado para rodar só com chave presente.
- **Revisão humana:** ler 20 saídas. Tom da marca? Inventou algo?
- **Entregue:** `GroqContentGenerator` (`generate` e `repair`) com o SDK `groq` (extra `llm`), prompt versionado em `infrastructure/groq/prompts/v1/`, JSON Schema estrito, parâmetros do ADR 0002 (temperatura 0,4, seed fixo, `max_retries=0`), erros tipados em `infrastructure/groq/errors.py`.
- **Teste real (`-m groq`, `gpt-oss-120b`):** 3 produtos, 3 de 3 passaram nas políticas determinísticas sem reparo; 5.862 tokens de entrada e 1.280 de saída no total; 1,2 a 1,6 s por chamada. A mamadeira (`infantil_nbcal`) saiu só técnica.
- **Revisão humana:** mesmo com o prompt proibindo, o modelo ainda atribui qualidades sem base ("material resistente", "conforto ao vestir"). As políticas só conferem números, então isso passa: é o trabalho do juiz de fidelidade (T06).
- **Não confirmado:** o cache de prompt (a API devolveu `cached_tokens` vazio).

### T06 — Validações completas · `pronto` (2026-12-06)
- **Arquivos:** `domain/content/policies/` (um módulo por regra, compostos no `PolicySet`), `infrastructure/groq/judge.py` (`GroqFidelityJudge`), `tests/unit/domain/content/`, `tests/integration/groq/`
- **Depende de:** T01, T13
- **Da pesquisa (aprovada, não aplicada na T13):**
  - R02-P15/P16: campos `allowed_if_attribute` e `severity` em `blocked_terms.yaml`; busca de termos ignorando acentos e flexões.
  - R02-S2: produtos `infantil_nbcal` sem texto promocional e com a frase obrigatória do Ministério da Saúde.
  - R01: `bullets_total_max: 1000` no marketplace; formato do título (sem caixa alta, sem `! $ ? _ { } ^ ¬ ¦`, palavra repetida no máximo 2 vezes); termos promocionais só no título do marketplace ("frete grátis", "oferta"...).
  - R03: meta description duplicada entre produtos (`error` ou `warning`, decidir).
- **Aceite:** completar RN-02 (materiais, unidades convertidas, `cited_attributes` coerente com o texto), detecção de duplicidade entre SKUs, avaliador de fidelidade por LLM em nível `warning` (atrás de interface, com fake nos testes).
- **Casos escritos à mão (antes da implementação):** `tests/fixtures/fidelity/hidden_hallucinations.yaml`, 10 casos (7 alucinações, 3 guardas contra falso positivo). O código precisa cumprir os casos; não muda um caso para passar.
- **Da T05:** o juiz precisa pegar qualidades atribuídas sem base no atributo (ex.: "resistente", "confortável"), que as políticas numéricas não detectam. Tokens de raciocínio e `system_fingerprint` do Groq ainda não cabem no `ContentDraft` nem no `ModelCall` (ficaram em `GroqContentGenerator.calls`): levar ao registro de chamadas pede ADR. Falta também a frase obrigatória do Ministério da Saúde em `infantil_nbcal` (R02-A28).
- **Entregue:** RN-02 completa (números em qualquer unidade equivalente, materiais, atributos citados), termos bloqueados sem acento com `severity` e `allowed_if_attribute`, política `infantil_nbcal`, formato do título e `bullets_total_max` no marketplace, `check_duplicate_meta_descriptions`, `GroqFidelityJudge` (prompt `judge-v1`), `ModelCall` com tokens de raciocínio, de cache e `system_fingerprint`. 523 testes, mais 9 reais no Groq.
- **Casos escritos à mão:** os 10 bateram (alucinações pegas pela camada esperada; nenhum guarda acusado), sem alteração da fixture. Juiz real: 6 de 6, duas execuções seguidas; cerca de 1.050 tokens de entrada por chamada.
- **Falso positivo no catálogo inteiro (orquestrador):** 2.181 rascunhos fiéis aos atributos passados por `standard_for`; nenhum achado indevido das políticas novas (os achados restantes vieram de limitações do gerador falso, de nomes em maiúsculas plantados pelo seed e do aviso esperado de `infantil_nbcal`).
- **Pendências:**
  - os atributos que liberam termos com prova (ex.: `dermatologically_tested`) não existem em `config/catalog.yaml`; até existirem, esses termos são sempre acusados;
  - a frase do Ministério da Saúde vira aviso para todo `infantil_nbcal`; exigir a frase como erro pede um atributo de tipo no catálogo (ex.: `nbcal_type`).
  - **falso positivo do juiz (achado em 2026-12-06, rodando um produto de ponta a ponta):** o juiz acusa o nome da loja ("Casa Aurora"), que o guia de estilo manda pôr no fim do `meta_title`. O prompt do juiz precisa saber que o nome da loja é permitido nas meta tags (nova versão do prompt, com um caso guarda na fixture).
  - **ponto cego com números do nome (achado em 2026-12-06, SUP-0003):** a checagem de números aceita qualquer número que esteja no nome do produto. Quando a normalização descarta um atributo por contradição (ex.: "Peso líquido 150 g" × "Conteúdo líquido (g) 90 g"), o "150 g" do nome continua liberado e volta ao texto como fato, sem aviso. Proposta: número do nome que corresponde a um atributo descartado por contradição vira achado (warning), e o caso entra na fixture de alucinações.

### T16 — Ajustes da T06 após testes de ponta a ponta · `pronto` (2026-12-08)
- **Origem:** execuções reais do pipeline para um produto (NBC-0014, COZ-0001, SUP-0003), em 2026-12-06. Decisão humana: aplicar os quatro ajustes abaixo.
- **Ajustes:**
  1. `nbcal_promotion` (texto promocional em `infantil_nbcal`) passa de `warning` a `error`, para acionar o reparo (RN-09) e impedir aprovação com o problema;
  2. alegações de segurança ("seguro", "normas de segurança"...) em categorias sensíveis entram em `blocked_terms.yaml` como `error`, com fonte na R02-P3;
  3. achados do juiz continuam `warning` (o juiz é IA e pode errar); `error` só para regras determinísticas;
  4. prompt v2 do gerador (proibição explícita de alegações de segurança e de uso) e do juiz (nome da loja permitido nas meta tags).
- **Casos novos escritos à mão:** H11 (segurança em `infantil_nbcal`), H12 (promoção em `infantil_nbcal` como erro) e H13 (guarda: nome da loja no `meta_title`).
- **Entregue:** `nbcal_promotion` como `error`; termos de segurança como `error` nas 8 categorias sensíveis ("seguro/segura/seguros/seguras", "normas de segurança", "atende às normas"...; "segurança" e "norma" sozinhas ficaram de fora porque nomeiam peças reais, como "trava de segurança"); juiz sempre `warning` (com teste); prompt v2 do gerador e `judge-v2` (nome da loja vem de `brand_style.yaml`). Os v1 ficam no repositório.
- **Casos à mão:** os 13 bateram, sem alteração da fixture (conferido no diff).
- **Falso positivo:** 2.256 rascunhos fiéis (752 SKUs × 3 canais), zero termo de segurança e zero `nbcal_promotion`; virou o teste `tests/integration/test_seed_policies.py`.
- **Geração real com o v2 (NBC-0014):** sem promoção nem segurança; o nome da loja no meta title não foi mais acusado. Ainda escreveu "material plástico resistente": o prompt sozinho não elimina qualidades sem base, e só o juiz pega.
- **Pendência:** o teste de falso positivo leva cerca de 30 s (a suíte foi de ~7 s para ~57 s); a causa é a normalização de texto (`fold`) refeita a cada busca da política de materiais. Otimizar com cache.

### T17 — Interfaces 100% em português · `pronto` (revisado pela pessoa responsável em 2026-12-11)
- **Origem:** pedido da pessoa responsável (2026-12-10); decisão no ADR 0010.
- **Arquivos:** `domain/content/findings.py`, `domain/catalog/issues.py`, `domain/content/item.py` e políticas/normalização que emitem achados e motivos; `interfaces/web/` (templates e `i18n/`); prompt do juiz.
- **Aceite:** nenhuma palavra em inglês nas telas (verificado por teste e por screenshot); catálogo de mensagens cobrindo todo código que o domínio pode emitir (teste); rótulos de atributo e categoria vindos do catálogo; números, preços e datas no formato brasileiro; erros HTTP em português; todos os testes passando.
- **Entregue:** `params`/`message_code` nos achados e problemas de cadastro; `RoutingReason` no lugar das strings de roteamento (`BREAKING CHANGE`); catálogo de mensagens em `interfaces/web/i18n/` com teste de cobertura; rótulos do catálogo, `R$ 14,90`, datas `dd/mm/aaaa hh:mm` (horário de Brasília, `ASSUMPTION`); erros 404/422/500 em português; `judge-v3` com justificativa em português; gerador offline da demonstração escrevendo em português natural e respeitando os limites do canal. 730 testes.
- **Fila antiga:** banco SQLite do esquema 1 com itens é recusado (`OutdatedQueueError`), com mensagem em português pedindo para apagar `data/review.db` e rodar `erp-content review demo-queue`.
- **Termos que ficaram em inglês, de propósito:** "Marketplace", "E-mail", "prompt", SKU, GTIN, teclas (Ctrl, Enter, Esc), identificadores dentro de `<code>` e valores vindos do ERP ou da IA.

### T18 — Dados do nicho: catálogo de alimentos, atributos sensoriais e base aprovada (ADR 0011, 0012) · `pronto` (2026-12-11)
- **Depende de:** R09 aprovada (2026-12-11).
- **Da R09 e da atualização do ADR 0012:**
  - atributos sensoriais e técnicos da R09 (tabela "Impacto no projeto") e os 5 campos sim/não de prova;
  - alegações da R09 em `config/blocked_terms.yaml` com severidade e prova, citando a fonte;
  - **prova por valor:** `allowed_if_attribute` passa a conferir o valor do atributo (ex.: `allowed_if: {attribute: gluten, equals: nao_contem}`), não só a presença; teste explícito de que "sem glúten" é acusado num produto que contém glúten;
  - categoria `alimentos_outros` (sensível) separada de `alimentos` (café, mel e chocolate, que sai das sensíveis);
  - Odoo de desenvolvimento: o catálogo muda, então recrie o banco de desenvolvimento (`docker compose -p catalogo-ia down -v` e `up -d`) e rode o seed de novo; atualize os testes e2e que dependem do catálogo antigo.
- **Arquivos:** `config/catalog.yaml` (`product_type`, atributos sensoriais e recomendados de café, mel e chocolate), `config/knowledge/alimentos.yaml` (entradas aprovadas no ADR 0012), `config/channels.yaml` (`alimentos` sai das categorias sensíveis, com fonte R09), `domain/catalog/` (regras e completude), `infrastructure/config/` (carregar a base; recusar entrada com termo bloqueado; só `aprovado` passa), `infrastructure/devtools/seed/` (catálogo focado), comando `erp-content knowledge check`, sinal de completude na fila (`interfaces/web/`).
- **Aceite:** seed só de café, mel e chocolate, com variedade dentro de cada tipo (torras, moagens, origens, notas; floradas; teores de cacau), cobertura parcial dos atributos novos (produtos ricos e pobres rotulados no manifesto) e as sujeiras de sempre; base carregada com só as entradas aprovadas; entrada com termo bloqueado recusada; completude por produto visível na fila; outras categorias continuam funcionando nos testes; `test_seed_normalization`, `test_seed_policies` e Odoo e2e passando com o catálogo novo.
- **Entregue:** 41 atributos novos (R08, R09 e a verificação da R09) com vocabulário controlado, `product_type`, prova por valor (`equals`, `contains`, `at_least`, várias condições), cerca de 120 alegações da R09, `alimentos` fora e `alimentos_outros` dentro das sensíveis, base com as 8 entradas aprovadas (`erp-content knowledge check`), completude na fila. Seed novo: 120 produtos (café 50, mel 38, chocolate 32), 78 ricos e 42 pobres (`thin_data`); o catálogo antigo continua com `erp-content seed --profile multicategoria`. 857 testes; Odoo recriado e e2e passando (o caso de moda da publicação só roda no perfil multicategoria).
- **Fora, de propósito:** "especial", "superior", "tradicional" e "natural" sozinhos (só em expressões); "amargo"/"meio amargo" até 05/05/2027.
- **Atenção:** ALI-0001 agora é um café, não o mel citado nos exemplos anteriores; os testes do Odoo comparam com `data/seed_manifest.json`, que é local: depois de trocar o catálogo, rode `erp-content seed` para regenerá-lo.
- **Pendente:** atualizar `docs/architecture/diagrams/classes.md` com `ProductTypeDef`, `ProofCondition`, `Completeness` e `Knowledge*` (junto com as mudanças da T19, que alteram o `ContentDraft`).

### T19 — Geração em seções e linguagem em três camadas (ADR 0012) · `aberto`
- **Depende de:** T18.
- **Arquivos:** `domain/content/draft.py` (seções estruturadas, `cited_knowledge`), renderização por canal (texto puro no marketplace, HTML no site, resumo no e-mail), políticas de fidelidade (aceitar fatos de entradas citadas), prompt do gerador v3 (apresentação evocativa e benefícios ancorados; `brand_style.yaml` com o tom), juiz v4 (classifica cada frase em fato, benefício derivado ou evocação), `infrastructure/odoo/publisher.py` (publicar as seções), `interfaces/web/` (mostrar as seções e a camada de cada achado).
- **Da R09:** seção "Informações obrigatórias" (glúten, alergênicos, lactose, "Contém X% de cacau") montada por código a partir dos atributos; o juiz trata descrição sensorial sem atributo como fato sem fonte.
- **Casos escritos à mão pelo orquestrador antes da implementação:** evocação que passa ("para as manhãs que pedem calma"); propriedade sensorial sem atributo acusada ("aroma intenso" sem notas cadastradas); nota sensorial cadastrada aceita ("notas de caramelo"); benefício derivado válido aceito ("moído para coado: vai direto para o filtro"); benefício que acrescenta propriedade acusado; superlativo bloqueado ("o café mais saboroso"); fato vindo da base aprovada aceito; entrada `proposto` ignorada.
- **Aceite:** todos os casos à mão passam; texto real gerado para 3 produtos (incluindo ALI-0001) comparado antes × depois e incluído no relatório da tarefa; nenhuma seção montada por código chama a IA.

### T20 — Ajustes da revisão da publicação · `pronto` (aguarda conferência da pessoa responsável no Odoo local)
- **Origem:** revisão humana da T09 (2026-12-11); regra RN-11 aprovada pela pessoa responsável.
- **Ajustes:**
  1. `ContentItem.approved()` recusa item com achado `error` (`DomainError`); a fila mostra em português por que não dá para aprovar e oferece editar ou rejeitar; avisos continuam aprováveis;
  2. o caso de uso de publicação revalida o texto publicável com `PolicySet.standard_for` antes de chamar o publicador e recusa (conta como falha, com motivo) o item com erro;
  3. o caso de uso de publicação lista os itens por `ContentRepository.publishable(channel)`, sem percorrer o Odoo;
  4. Odoo de desenvolvimento em português e em reais: idioma `pt_BR` instalado e padrão do site, moeda BRL na empresa e na lista de preços; a publicação grava em `pt_BR`; de forma idempotente, para quem já tem o Odoo com dados não precisar apagar tudo.
- **Aceite:** testes de cada ajuste (`test_rn11_*`); e2e contra o Odoo com a auditoria registrando `pt_BR`; página do produto no site em português e com preço em R$ (screenshot).
- **Entregue:** `ApprovalBlockedError` e `ContentItem.approval_blockers` (RN-11); botão Aprovar desabilitado e tecla A com a explicação em português, e a rota também recusa; `PublishApproved` lista pela fila (`publishable(channel)`, ou `get` com `--sku`), sem `ProductSource`, e revalida com `PolicySet.standard_for` antes de publicar (item com erro vira falha com motivo); o `erp-content seed` deixa o Odoo local em `pt_BR` (único idioma do site e padrão; admin em `pt_BR`) e em BRL (empresa e lista de preços), de forma idempotente. 876 testes; 12 do Odoo (auditoria com `"lang": "pt_BR"`).
- **Limites:** o Odoo não deixa trocar a moeda de empresa com lançamentos contábeis (o seed só avisa); o país da empresa continua EUA. Texto já gravado em `en_US` (ALI-0017) continua aparecendo no site em `pt_BR` (o Odoo cai para o `en_US` quando falta a tradução); a próxima publicação grava em `pt_BR`.
- **Pendente:** o `OdooProductSource` lê sem `lang` (em `en_US`); depois de republicar, a descrição existente lida fica a antiga. Item aprovado que a revalidação recusa não volta para a fila; hoje a saída é gerar de novo.

### T07 — Roteamento · `pronto` (no esqueleto)

### T08 — Fila de revisão (FastAPI + HTMX) · `pronto` (revisado pela pessoa responsável em 2026-12-11)
- **Arquivos:** `interfaces/web/app.py`, `interfaces/web/templates/`, `interfaces/web/static/htmx.min.js`, `application/use_cases/review_content.py`, `infrastructure/persistence/sqlite_repository.py`, `tests/unit/application/test_review_content.py`, `tests/integration/web/test_web.py`, `tests/integration/persistence/`
- **Depende de:** T01, ADR 0005
- **Aceite:** aprovar, editar e rejeitar com motivo obrigatório; atalhos de teclado; carrega só o próximo item; mede `review_seconds`; lê e grava `ContentItem` pelo `SqliteContentRepository` (porta `ContentRepository`); usa as transições `approved()`, `edited()` (com revalidação) e `rejected()`; grava em SQLite; testes com o `TestClient` do FastAPI.
- **Entregue:** `SqliteContentRepository` (item inteiro em JSON, versão de esquema no `PRAGMA user_version`, `data/review.db` no `.gitignore`), caso de uso `ReviewContent` (aprovar, editar com revalidação, rejeitar com motivo), metadados `ReviewStamp` (revisor, data, `review_seconds`) no `ContentItem`, método `publishable(channel)` na porta `ContentRepository`, interface FastAPI + HTMX 2.0.11 (arquivo no repositório) com atalhos A/E/R/J/K, e fila de demonstração offline.
- **Como testar:** `uv run erp-content review demo-queue` e `uv run erp-content review serve --port 8000 --reviewer <nome>`; abrir http://127.0.0.1:8000/.

### T09 — Publicação · `pronto` (revisado em 2026-12-11; ajustes na T20)
- **Arquivos:** `infrastructure/odoo/publisher.py` (`OdooPublisher`), `application/use_cases/publish_approved.py`, `domain/publishing/fields.py`, `tests/integration/odoo/test_publisher.py`, `tests/unit/application/test_publish_approved.py`
- **Depende de:** T03, R04
- **Aceite:** testes `test_rn07_*`: dry-run por padrão, recusa itens não aprovados, grava auditoria antes/depois; escreve só nos campos do ADR 0004 e nunca em `description_sale`.
- **Revisão humana:** obrigatória antes do primeiro `--no-dry-run`.
- **Entregue:** `OdooPublisher` (só os 4 campos do ADR 0004; recusa `description_sale` e qualquer outro campo; HTML escapado; lê antes e devolve o diff; dry-run por padrão; auditoria em `data/runs/audit.jsonl`), caso de uso `PublishApproved` e comando `erp-content publish` (`--no-dry-run`, `--sku`). E2E real em 2 produtos (um de moda), com leitura de volta e restauração dos valores originais.
- **Decisões:** um texto por modelo de produto (moda): publica pela variante de menor SKU e recusa texto que cite cor ou tamanho da variante, porque a página é compartilhada; marketplace e e-mail não têm campo no ERP e são ignorados com aviso.
- **Idioma (resolvido na T20):** o publisher grava no idioma padrão do site, que agora é `pt_BR`.
- **Revisão humana (2026-12-11):** dry-run de 8 itens conferido (só os 4 campos, nenhum `description_sale`, diff correto, marketplace e e-mail ignorados com aviso) e primeira publicação real (ALI-0017) com auditoria correta. Achados levados para a T20: itens com erro puderam ser aprovados e chegaram à publicação; texto gravado em `en_US`; site em dólar; listagem pela porta da fila.

### T10 — Dataset de referência e avaliação · `aberto` (escopo: café, mel e chocolate — ADR 0012)
- **Arquivos:** `evals/reference/*.jsonl`, `application/use_cases/evaluate.py`, `tests/unit/application/test_evaluate.py`
- **Depende de:** T04, T05, R06
- **Da pesquisa:** propostas da R06 para a SPEC §6 (completude de atributos e prontidão por canal).
- **Aceite:** 100+ itens revisados; relatório com as métricas da SPEC §6.
- **Majoritariamente humano.** O agente pré-preenche rascunhos; você revisa.

### T11 — CLI ponta a ponta · `aberto`
- **Arquivos:** `interfaces/cli/main.py`, `application/use_cases/generate_content.py`, `infrastructure/runlog/jsonl.py`, `bootstrap.py`, `tests/unit/application/test_generate_content.py`
- **Depende de:** T03–T10, ADR 0006
- **Aceite:** orquestrador do ADR 0006 (gerar, validar, julgar, no máximo 1 reparo, rotear) com paralelismo limitado, novas tentativas só para falhas temporárias, cache e registro por chamada em `data/runs/`; testes `test_rn09_*`; `erp-content run --limit 50 --fake` e `--channel` funcionam; `eval` gera relatório.
- **Da T05:** os erros tipados do Groq (limite com `retry_after`, modelo descontinuado, saída inválida, falha temporária) moram na infraestrutura, que a aplicação não pode importar. O orquestrador precisa de erros equivalentes nas portas (ADR antes de implementar).
- **Da T06:** usar `PolicySet.standard_for(canal)` na validação e chamar `check_duplicate_meta_descriptions` sobre o lote; registrar o `ModelCall` do gerador e do juiz no `RunLog`.

### T14 — Mesmo fluxo em LangGraph, para comparar · `aberto`
- **Arquivos:** branch `experimento/langgraph`, `docs/decisions/0008-*.md`
- **Depende de:** T11
- **Aceite:** o fluxo do ADR 0006 implementado em LangGraph, rodando sobre o mesmo lote de produtos; ADR 0008 comparando as duas versões em linhas de código, facilidade de teste, latência, custo e taxa de alucinação, com a recomendação final.

### T15 — Camadas, injeção de dependência, DDD e fluent interface · `pronto` (2026-12-05)
- **Arquivos:** todo `src/` e `tests/`, conforme a árvore do ADR 0009
- **Depende de:** aprovação final do ADR 0009 (questões 1 a 3 já decididas em 2026-12-05)
- **Aceite:** os 9 passos do plano de migração, um commit por passo, todos os testes passando em cada um; construtores fluentes de teste, `AppBuilder`, `PolicySet` e `ProductQuery` seguindo as regras da seção 7 do ADR; o passo 7 traz o agregado `ContentItem` imutável com testes de cada transição e da revalidação na edição; o teste de arquitetura verifica camadas, contextos e bibliotecas exclusivas.
- **Bloqueia:** T03, T05, T06, T08, T09, T11 (os caminhos dos cartões mudam).

### T13 — Aplicar pesquisa à configuração · `pronto`
- **Arquivos:** `config/channels.yaml`, `config/blocked_terms.yaml`, `config/brand_style.yaml`, testes afetados
- **Depende de:** R01, R02, R03 aprovados
- **Aceite:** cada valor alterado tem comentário citando o relatório (`# R01-A3`); os avisos de "não verificado" saem só dos valores com fonte; testes atualizados.

### T12 — Resultados e documentação · `aberto`
- README com métricas, exemplos lado a lado, limitações; vídeo de 1–2 min; análise do `orchestration-log.md`.
