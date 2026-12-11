# R08 — Atributos recomendados e fatos verificáveis por tipo de produto

- **Pergunta:** para cada categoria e tipo de produto do catálogo, (1) quais atributos os marketplaces e as normas recomendam informar para um anúncio completo, e (2) quais fatos gerais e verificáveis sobre o tipo de produto podem entrar numa base de conhecimento, sem alegação de saúde, funcional, terapêutica, de segurança ou de desempenho?
- **Data da pesquisa:** 2026-12-10
- **Status:** aprovado em parte (2026-12-11; ver ADR 0012)

> **Aviso: não é parecer jurídico.** Os trechos de norma abaixo descrevem o que as fontes dizem. Antes de usar em produção, um profissional de assuntos regulatórios deve validar as entradas das categorias sensíveis (`alimentos`, `suplementos`, `infantil_nbcal`, `brinquedos`, `cosmeticos`, `higiene_pessoal`, `perfumaria`, `infantil`).

> **Método e limites.** O WebFetch não foi usado. As páginas foram baixadas com `curl` pelo proxy e lidas na íntegra (HTML convertido em texto, PDF com `pdftotext`). Os trechos marcados "(busca)" vêm só do resumo do WebSearch, sem leitura da página.
> - **Mercado Livre:** desta vez a API pública abriu (`api.mercadolibre.com`), o que a R05 não conseguiu. Para cada tipo do catálogo, achei a categoria MLB em `/sites/MLB/domain_discovery/search?q=<tipo>` e li `/categories/<id>/attributes`. Contei só os atributos visíveis ao vendedor (sem `hidden` nem `read_only`). As tags `required` e `catalog_required` foram lidas na resposta de 2026-12-10. A lista muda com o tempo.
> - **Amazon, Shopee e Magalu:** não foram consultadas de novo. Os schemas por categoria exigem credenciais (R05-A10, A25, A28). Ficam valendo os achados gerais da R05.
> - **Hosts bloqueados ou sem resposta:** ver "Sites bloqueados que fariam diferença" no fim.

## Resumo
1. **Atributos.** A API do Mercado Livre trouxe a lista real de atributos dos 44 tipos do catálogo, distribuídos em 38 categorias MLB. Fora a marca, os obrigatórios (`required`) aparecem sobretudo em moda (cor, gênero, tamanho, material principal), perfumaria (nome do perfume e volume), suplementos (sabor, formato e função) e cozinha (material da caneca, capacidade da garrafa e do pote, tipo de panela). As normas acrescentam o que o rótulo tem de trazer: espécie e torra no café (MAPA), lista de ingredientes, alergênicos e glúten em alimentos (Anvisa), INCI e modo de uso em cosméticos (Anvisa), e composição, cuidados, país de origem e tamanho em têxteis (Inmetro). Proponho de 6 a 8 atributos recomendados por categoria (somando os gerais aos do tipo), com 33 chaves novas.
2. **Base de conhecimento.** Proponho 31 entradas, todas aprovadas na checagem automática contra `config/blocked_terms.yaml`. Há boas fontes primárias para mel (MAPA), café (MAPA), chocolate (Anvisa), têxteis (Inmetro), brinquedos (Inmetro) e suplementos (Anvisa). Para cozinha, granola, a maior parte dos cosméticos, os tipos de brinquedo e os tipos de perfume **não achei fonte oficial** de fatos por tipo, e por isso não proponho entrada.
3. **Alertas para a revisão:** (a) em `infantil_nbcal`, a Lei 11.265/2006 proíbe a *promoção comercial* de mamadeiras, bicos e chupetas (R02-A27), então só proponho definições legais; (b) a albumina de ovo **não** está na lista de constituintes autorizados em suplementos (A27); (c) o regulamento do mel está em revisão (A13) e o do chocolate muda em 06/05/2027 (A16).

## Achados

Data de acesso de todas as fontes: 2026-12-10.

### Mercado Livre: atributos por categoria (API pública)

URL base: `https://api.mercadolibre.com/categories/<id>/attributes` (fonte primária: API oficial). Na coluna "Afirmação", os atributos marcados com **[obr.]** têm a tag `required` e os marcados com [cat.] têm `catalog_required`. Marca (`BRAND`) é obrigatória em todas as categorias e não aparece repetida.

| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A1 | O tipo de produto vira categoria MLB pelo `domain_discovery`. Body splash, deo colônia e eau de parfum caem todos em "Perfumes" (MLB6284), e os quatro suplementos em "Suplementos Alimentares" (MLB264201). | `https://api.mercadolibre.com/sites/MLB/domain_discovery/search?q=...` | sim | `"domain_id": "MLB-HONEY", "category_id": "MLB263840", "category_name": "Mel"` | resposta de 2026-12-10 | alta |
| A2 | **Alimentos.** Mel (MLB263840): `NET_WEIGHT` g, `NET_VOLUME` mL, `HONEY_FORMAT`, `FLAVOR`, `PACKAGING_TYPE`, `MAPA_PRODUCT_REGISTRATION_NUMBER`. Café (MLB247538): `COFFEE_TYPE`, `TOASTED_LEVEL`, `COFFEE_FORMAT`, `IS_DECAFFEINATED`, `UNIT_WEIGHT`. Azeite (MLB263841): `COOKING_OIL_TYPE`, `NET_VOLUME` (L). Chocolate (MLB194832): `CHOCOLATE_FORMAT`, `FLAVOR`, `NET_WEIGHT`. Granola (MLB270928): `MAJOR_INGREDIENT`, `GRANOLA_AGGREGATES`, `WITH_ADDED_SUGAR`, `IS_GLUTEN_FREE`, `NET_WEIGHT`. Fora a marca, nada é obrigatório. | `/categories/MLB263840/attributes` (e as demais) | sim | `"id": "TOASTED_LEVEL", "name": "Nível de torrado"` | 2026-12-10 | alta |
| A3 | **Brinquedos** (blocos MLB12443, bonecas MLB2968, carrinhos MLB433685, pelúcias MLB1166, piões MLB455518, quebra-cabeças MLB10589). Todas as seis categorias trazem `INMETRO_CERTIFICATION_REGISTRATION_NUMBER` e `INMETRO_CONFORMITY_SEAL` (foto do selo). A maioria traz `MIN_RECOMMENDED_AGE`/`MAX_RECOMMENDED_AGE`, `MATERIALS`/`TOY_MATERIALS` e altura, largura e comprimento. `PIECES_NUMBER` aparece em blocos e quebra-cabeças, `FILLING_MATERIAL` em pelúcias e `CHARACTER` em quase todas. | idem | sim | `"name": "Número de registro/certificação INMETRO"` | 2026-12-10 | alta |
| A4 | **Cosméticos** (base MLB29871, batom MLB29883, esmalte MLB196799, cuidado do corpo MLB1262, máscara para cílios MLB29901). Batom: `COLOR` **[obr.]**. Cuidado do corpo: `NAME` **[obr.]**. Em todas aparecem `ANVISA_PRIOR_NOTIFICATION_COMMUNICATION_DOCUMENT_NUMBER` e `UNIT_VOLUME` (mL). Também aparecem `FINISH`, `FOUNDATION_TONE`, `SKIN_TYPE` e vários booleanos que são **alegações que exigem prova** (`IS_HYPOALLERGENIC_PRODUCT`, `IS_DERMATOLOGICALLY_TESTED`, `IS_ANTI_AGING`, `IS_LONG_LASTING`, `IS_WATERPROOF`). | idem | sim | `"name": "Número do documento de Notificação/Comunicação prévia na Anvisa"` | 2026-12-10 | alta |
| A5 | **Cozinha.** Canecas (MLB9206): `MANUFACTURER` e `MATERIAL` **[obr.]**, `VOLUME_CAPACITY` mL, `DIAMETER`, `IS_DISHWASHER_SAFE`, `IS_MICROWAVE_SAFE`. Garrafas térmicas (MLB33388): `THERMO_CAPACITY` mL **[obr.]**, `INTERIOR_MATERIAL`, `EXTERIOR_MATERIALS`, tempos de conservação quente e frio (h). Panelas (MLB107501): `POT_TYPE` **[obr.]**, `POT_MATERIAL`, `DIAMETER`, `VOLUME_CAPACITY` (L), `COMPATIBLE_RANGE_TYPES`, `INTERNAL_COATING_TYPE`, `INCLUDES_LID`, número Inmetro. Potes (MLB244658): `VOLUME_CAPACITY` mL **[obr.]**, `MATERIAL`, `IS_AIRTIGHT`, `LID_TYPE`. | idem | sim | `"id": "THERMO_CAPACITY" ... "tags": {"required": true}` | 2026-12-10 | alta |
| A6 | **Higiene pessoal.** Creme dental (MLB204801): `FLAVOR`, `NET_WEIGHT`. Desodorante (MLB44379): `DEODORANT_FORMAT`, `NET_VOLUME`, `FRAGRANCE`, `IS_ANTIPERSPIRANT`. Sabonete em barra (MLB264813): `UNIT_WEIGHT`, `SKIN_TYPES`, `WITH_FRAGRANCE`. Shampoo (MLB1265): `HAIR_TYPES`, `TOTAL_CONTENT_VOLUME`, `NAME` [cat.]. Todos trazem o número de notificação da Anvisa. | idem | sim | `"name": "Formato do desodorante"` | 2026-12-10 | alta |
| A7 | **Infantil.** Lancheiras (MLB412348): `VOLUME_CAPACITY` (L), `EXTERIOR_MATERIAL`, `INTERIOR_MATERIAL`, `WITH_THERMAL_INSULATION` e dimensões. Mochilas (MLB3127): `BACKPACK_TYPE` **[obr.]**, `BACKPACK_CAPACITY` (L), `BACKPACK_MATERIALS`, `POCKETS_NUMBER` e dimensões. Toalhas de banho de bebê (MLB420379): `COMPOSITION`, `HEIGHT`, `WIDTH`, `WITH_HOOD`, `RECOMMENDED_AGE_GROUP`. | idem | sim | `"name": "Capacidade da mochila"` | 2026-12-10 | alta |
| A8 | **Infantil NBCAL.** Bicos (MLB264319): `MATERIAL`, `FLOW_RATE`, idade mínima e máxima (meses), `NIPPLE_HOLES_NUMBER`. Chupetas (MLB261059): `NIPPLE_MATERIAL`, `AGE_PERIOD`, número Inmetro. Mamadeiras (MLB224270): `BABY_BOTTLE_MATERIAL`, `VOLUME_CAPACITY` (cc), `NIPPLE_MATERIAL`, `FLOW_RATE`, idades. Extrator de leite (MLB264021): `EXTRACTION_TYPE`, `POWER_SUPPLY_TYPES`, número de registro e de notificação da Anvisa. Todas trazem `IS_BPA_FREE`. **Bicos e mamadeiras não têm atributo Inmetro**, embora a certificação seja compulsória (A25). | idem | sim | `"name": "Velocidade de fluxo"` | 2026-12-10 | alta |
| A9 | **Moda.** Calças (MLB188065): `COLOR`, `SIZE`, `GENDER`, `MAIN_MATERIAL`, `PANT_TYPE` **[obr.]**. Camisetas (MLB31447): `COLOR`, `GENDER`, `MAIN_MATERIAL`, `GARMENT_TYPE`, `SLEEVE_TYPE` **[obr.]**, e `COMPOSITION`. Moletons (MLB108807): os mesmos, mais `IS_SPORTIVE` **[obr.]**. Tênis (MLB23332): `COLOR`, `GENDER`, `SIZE` **[obr.]**, mais `EXTERIOR_MATERIALS`, `INTERIOR_MATERIALS` e `OUTSOLE_MATERIALS`. Vestidos (MLB108704): `DRESS_TYPE`, `MAIN_MATERIAL`, `COLOR`, `GENDER`, `SIZE` **[obr.]**. Todas trazem `SIZE_GRID_ID` (ver R05-A7). | idem | sim | `"id": "MAIN_MATERIAL" ... {"catalog_required": true, "required": true}` | 2026-12-10 | alta |
| A10 | **Perfumaria** (MLB6284): `PERFUME_NAME` e `UNIT_VOLUME` mL **[obr.]**, mais `PERFUME_TYPE`, `OLFACTORY_FAMILIES`, `OLFACTORY_NOTES`, `GENDER`, `ORIGIN_COUNTRY` e o número de notificação da Anvisa. | idem | sim | `"name": "Tipo de perfume"` | 2026-12-10 | alta |
| A11 | **Suplementos** (MLB264201): `FLAVOR`, `SUPPLEMENT_CLASS`, `SUPPLEMENT_FORMAT` e `SUPPLEMENT_TYPE` ("Função do suplemento") **[obr.]**. Também aparecem `INGREDIENTS`, `NET_WEIGHT`, `SERVING_WEIGHT`, `NUTRITIONAL_VALUES_PER_SERVING`, `CONTAINS_LACTOSE`, `IS_GLUTEN_FREE` e os números da Anvisa (não obrigatórios no ML; na Shopee, sim, R05-A22). | idem | sim | `"name": "Formato do suplemento"` | 2026-12-10 | alta |

### Normas: o que o rótulo e o anúncio precisam informar

| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A12 | **Mel (IN MAPA 11/2000, RTIQ).** O texto traz a definição (2.1), a apresentação "líquido, cristalizado ou parcialmente cristalizado" (2.2.3.1), a cristalização como "processo natural de solidificação" (2.2.3.4), a composição "solução concentrada de açúcares com predominância de glicose e frutose" (4.1), a cor "de quase incolor a pardo-escura" e o sabor e o aroma "característicos com a sua origem" (4.2.1). O mel floral "poderá designar-se Mel Flores de ......." com a florada predominante (9.2). O texto também proíbe aditivos (5) e adição de açúcares (4.1.1). | https://www.gov.br/agricultura/pt-br/assuntos/inspecao/produtos-animal/legislacao/IN112000RTmel.pdf | sim | "Mel cristalizado ou granulado: é o mel que sofreu um processo natural de solidificação, como conseqüência da cristalização dos açúcares." | D.O.U. 23/10/2000; em revisão (A13) | alta |
| A13 | O MAPA abriu a revisão do RTIQ do mel (parâmetros, métodos e definições), sem análise de impacto regulatório. | https://www.gov.br/agricultura/pt-br/acesso-a-informacao/bpr/analise-de-impacto-regulatorio/nota-tecnica-de-dispensa-de-analise-impacto-regulatorio/sda/2026/21000-0335432026-21.pdf | sim | "faz-se necessária a revisão dos parâmetros analíticos, métodos, especificações técnicas e definições atualmente exigidas para o mel" | Nota Técnica 25/2026; nova norma ainda não publicada (não confirmado) | alta |
| A14 | **Café torrado (Portaria SDA 570/2022, art. 41, segundo o FAQ do MAPA).** Informações obrigatórias: grupo ("Torrado em Grão" ou "Torrado e Moído"), espécie ("100% ..." ou "predominantemente ...", aceitando "robusta" ou "conilon" para canéfora), descafeinado quando for o caso, lote, responsável e **ponto ou classificação de torra**. A **moagem é opcional** e, quando declarada, segue o Anexo V (fina, média, grossa). Um blend é a combinação de duas espécies ou qualidades. | https://www.gov.br/agricultura/pt-br/assuntos/inspecao/produtos-vegetal/dipov-1/duvidas-da-inspecao-vegetal/perguntas-e-respostas-cafe-torrado.pdf | sim (FAQ oficial) | "A informação de torra do café será obrigatória na rotulagem [...] A exceção é a informação relativa a moagem do café que é opcional." | vigente desde 01/01/2023 | alta |
| A15 | **Azeite (IN MAPA 1/2012).** Azeite de oliva é "o produto obtido somente do fruto da oliveira (Olea europaea L.) excluído todo e qualquer óleo obtido pelo uso de solvente [...] ou pela mistura com outros óleos". Os tipos são extravirgem, virgem e lampante. A IN 24/2018 alterou o Anexo III. | https://www.legisweb.com.br/legislacao/?id=237204 ; https://www.normasbrasil.com.br/norma/instrucao-normativa-1-2012_236590.html (busca) | não (republicação; texto oficial não aberto) | "I - azeite de oliva: o produto obtido somente do fruto da oliveira (Olea europaea L.)..." (busca) | IN de 30/01/2012, alterada; texto consolidado não conferido | média |
| A16 | **Chocolate (Lei 15.404/2026, apresentação da Anvisa).** "Sólidos totais de cacau" são a soma da manteiga de cacau e dos sólidos secos desengordurados das amêndoas "limpas, fermentadas, secas e descascadas". O chocolate passa a ter **mínimo de 35%** de sólidos totais de cacau (o chocolate ao leite, 25% de cacau e 14% de sólidos de leite). O painel principal passa a declarar obrigatoriamente "Contém X% de cacau". A lei entra em vigor em **06/05/2027**, e a Anvisa ainda regulamenta a compatibilização com a RDC 723/2022 (hoje com mínimo de 25%, segundo a busca). | https://www.gov.br/anvisa/pt-br/assuntos/noticias-anvisa/ja-estao-disponiveis-materiais-do-dialogo-setorial-sobre-regulamentacao-da-lei-no-15-404-2026/apresentacao_regulamentacao-da-lei-no-15-404_2026.pdf/@@display-file/file | sim | "Torna obrigatória a declaração do percentual de cacau no painel principal. Entrada em vigor: 06/05/2027" | diálogo setorial de 11/08/2026 | alta (o mínimo da RDC 723: média, só busca) |
| A17 | **Alimentos embalados (RDC 727/2022, art. 21, segundo o P&R da Anvisa).** Entre os dizeres obrigatórios estão a lista de ingredientes, a tabela nutricional, a advertência sobre alergênicos, a presença de lactose e a presença ou ausência de glúten (Lei 10.674/2003). | https://www.gov.br/anvisa/pt-br/centraisdeconteudo/publicacoes/alimentos/perguntas-e-respostas-arquivos/rotulagem-sobre-nova-formula.pdf/@@download/file | sim | "c) advertência sobre os principais alimentos que causam alergias alimentares [...] d) presença de lactose [...] e) presença ou ausência de glúten, conforme Lei nº 10.674/2003." | RDC 727 vigente; em revisão (R02-A15) | alta |
| A18 | **Cosméticos, higiene e perfumes.** A nomenclatura INCI é obrigatória no rótulo. A composição em português pode vir "logo após a descrição em INCI ou em formato digital" (código no rótulo). | https://www.gov.br/anvisa/pt-br/acessoainformacao/perguntasfrequentes/cosmeticos/rdc-no-646-2022 | sim | "A Nomenclatura Internacional de Ingredientes Cosméticos (INCI) continua obrigatória na rotulagem dos produtos de higiene pessoal, cosméticos e perfumes" | o FAQ cita a RDC 752/2022, revogada pela RDC 907/2024 (R02-A7); a mesma regra na 907 não foi conferida | média |
| A19 | **Classificação Anvisa (Anexo I da RDC 752/2022, na página "Conceitos e definições").** No Grau 1 estão "Água de colônia, Água Perfumada, Perfume e Extrato Aromático" (um item só), base facial, batom, creme ou loção para o corpo com finalidade de hidratação, "Dentifrício" (sem flúor nem ação específica), "Desodorante axilar (exceto os com ação antitranspirante)", esmalte, máscara para cílios, sabonete e xampu. No Grau 2 estão "Desodorante antitranspirante axilar", os dentifrícios anticárie, antiplaca e outros, e os produtos infantis. | https://www.gov.br/anvisa/pt-br/assuntos/cosmeticos/conceitos-e-definicoes-1 | sim | "1. Água de colônia, Água Perfumada, Perfume e Extrato Aromático." | página de 26/10/2020; a fonte declarada é a RDC 752/2022 (revogada); a continuidade do anexo na RDC 907 não foi conferida | média |
| A20 | **Têxteis (Portaria Inmetro 118/2021).** São informações obrigatórias: nome ou marca e identificação fiscal; país de origem precedido de "Feito no(a)", "Fabricado no(a)" ou "Indústria"; fibras com percentual; cuidados de conservação (símbolos ou texto, NM ISO 3758, na ordem lavagem, alvejamento, secagem, passadoria e cuidado profissional); tamanho ou dimensão. É produto têxtil o que tem no mínimo 80% da massa em fibras têxteis. | https://www.gov.br/inmetro/pt-br/centrais-de-conteudo/publicacoes/cartilhas/cartilha-produtos-texteis-2021.pdf/@@download/file | sim | "Nome das fibras têxteis ou filamentos têxteis e seu conteúdo expresso em valor percentual [...] Cuidados para a conservação do produto. Indicação de tamanho ou dimensão" | cartilha de 2021; a Portaria 118/2021 está vigente segundo o FAQ do Inmetro | alta |
| A21 | **Calçados (Portaria Inmetro 459/2025, segundo a busca).** O regulamento de etiquetagem de calçados (ABNT NBR 16679) exige identificação do fornecedor, país de origem, composição dos materiais predominantes e tamanho. A consulta pública previa conformidade a partir de 31/07/2026. | https://www.normasbrasil.com.br/norma/portaria-459-2025_482498.html ; https://www.gov.br/participamaisbrasil/calcados (busca; a página não respondeu) | não | "o rascunho exigia informações sobre o fornecedor, país de origem, composição dos materiais predominantes e tamanho" (resumo da busca) | publicada em 19/08/2025; o prazo final não foi conferido | baixa |
| A22 | **Brinquedos (Inmetro, orientação ao consumidor).** O selo do Inmetro é obrigatório. A embalagem deve trazer, em português, "data de fabricação, descrição do conteúdo, instruções de uso e montagem, riscos, CNPJ e endereço do fornecedor". A **restrição** de idade está ligada a riscos. Já a **indicação** de faixa etária "se refere ao desenvolvimento cognitivo e ao aproveitamento do brinquedo". | https://www.gov.br/inmetro/pt-br/centrais-de-conteudo/noticias/2025/dia-das-criancas-inmetro-da-dicas-sobre-cuidados-ao-comprar-brinquedos-1 | sim | "Já a indicação de faixa etária se refere ao desenvolvimento cognitivo e ao aproveitamento do brinquedo." | out/2025 | alta |
| A23 | **Artigos escolares (Portaria Inmetro 423/2021).** A lista de 24 produtos abrangidos inclui "merendeira ou lancheira", mas não inclui mochila. | https://www.gov.br/inmetro/pt-br/acesso-a-informacao/perguntas-frequentes/avaliacao-da-conformidade/artigos-escolares/quais-os-produtos-abrangidos-pela-atual-medida-regulatoria-para-artigos-escolares | sim | "18. merendeira ou lancheira;" | página atualizada em 07/04/2026 | alta |
| A24 | **Panelas metálicas (Portaria Inmetro 499/2021).** O regulamento tem foco na segurança no uso. Desde 13/10/2020, as panelas abrangidas precisam de registro no Inmetro para venda no varejo. Usar a marca do Inmetro em publicidade exige autorização. | https://www.gov.br/inmetro/pt-br/acesso-a-informacao/perguntas-frequentes/avaliacao-da-conformidade/panelas-metalicas/o-que-a-medida-regulatoria-de-panelas-metalicas-estabelece (lida) ; demais perguntas do mesmo FAQ (busca; as páginas deram 502 ou não responderam) | sim | "com foco na segurança no uso do produto, objetivando a prevenção de acidentes de consumo" | página de 27/05/2024 | média |
| A25 | **Materiais em contato com alimentos (P&R da Anvisa, 6ª ed.).** A Anvisa não certifica panelas nem utensílios. O Inmetro certifica compulsoriamente, entre outros, chupetas, mamadeiras e bicos de mamadeira, panelas de pressão e panelas metálicas. | https://www.gov.br/anvisa/pt-br/centraisdeconteudo/publicacoes/alimentos/perguntas-e-respostas-arquivos/embalagens-materiais-em-contato-com-alimentos.pdf/@@download/file | sim | "destacam-se artigos para festas, chupetas, copos plásticos descartáveis, equipamentos para consumo de água, mamadeiras e bicos de mamadeiras, panelas de pressão e panelas metálicas." | 6ª edição (data não impressa no trecho) | alta |
| A26 | **NBCAL (Lei 11.265/2006).** Art. 3º, VI: bico é "objeto apresentado ou indicado para o processo de sucção nutritiva da criança com a finalidade de administrar ou veicular alimentos ou líquidos". Art. 3º, IX: chupeta é "bico artificial destinado à sucção sem a finalidade de administrar alimentos, medicamentos ou líquidos". O art. 16 veda, nos rótulos, sugerir semelhança com a mama, induzir uso por "falso conceito de vantagem ou segurança" etc., e exige a frase do Ministério da Saúde. O art. 4º veda a promoção comercial (R02-A27). O extrator de leite **não** consta da lista do art. 2º. | https://www.gov.br/anvisa/pt-br/assuntos/fiscalizacao-e-monitoramento/propaganda/legislacao/arquivos/8839json-file-1/@@download/file | secundária oficial (transcrição da Anvisa) | "IX - chupeta: bico artificial destinado à sucção sem a finalidade de administrar alimentos, medicamentos ou líquidos" | transcrição de 2010; alterações posteriores não conferidas (Planalto sem resposta) | média |
| A27 | **Suplementos (P&R da Anvisa, 9ª ed.).** Suplementos são "produtos para ingestão oral, apresentados em formas farmacêuticas" (cápsulas, comprimidos, pós, líquidos, barras etc.). A designação obrigatória é "Suplemento Alimentar" mais a forma farmacêutica (RDC 243/2018, art. 12). O produto deve manter suas características até o fim da validade, "considerando as instruções de conservação" (art. 10). A **albumina de ovo não foi incluída** na lista de constituintes autorizados por falta de especificação publicada (pergunta 61). | https://www.gov.br/anvisa/pt-br/centraisdeconteudo/publicacoes/alimentos/perguntas-e-respostas-arquivos/suplementos-alimentares.pdf/@@download/file | sim | "Os suplementos alimentares devem ser obrigatoriamente designados como 'Suplemento Alimentar' acrescido da sua forma farmacêutica" | P&R 9ª ed. (16/01/2025, R02-A20) | alta |

## Conflitos e lacunas

**Conflitos**
- **Chocolate (A16):** a RDC 723/2022, em vigor, exige 25% de sólidos de cacau (segundo a busca). A Lei 15.404/2026 exige 35% para "chocolate" a partir de 06/05/2027. Fatos com percentual mínimo ficaram fora da base de propósito. Não confirmei se a denominação "amargo" continua permitida pela lei: um resumo de busca diz que foi excluída, sem citar o dispositivo.
- **Unidades no ML:** a capacidade de mochila e de lancheira vem em L, a de mamadeira em "cc", o volume de azeite em L e a idade em pião em "s" (provável erro de cadastro da categoria). A normalização já converte volume para ml (`config/catalog.yaml`).
- **Cosméticos (A18, A19):** as páginas da Anvisa ainda citam a RDC 752/2022, revogada pela RDC 907/2024. O texto da 907 continua sem leitura (anvisalegis bloqueado, como na R02).
- **ML × Shopee em suplementos:** no ML, o número da Anvisa não é obrigatório (A11). Na Shopee é (R05-A22). Fica mantido o obrigatório atual do projeto.
- **Inmetro em mamadeira e bico (A8 × A25):** a certificação é compulsória, mas a categoria do ML não tem campo para o número. É uma lacuna da plataforma, não da norma.

**Lacunas (não encontrado em fonte confiável)**
- **Cozinha:** não achei fato oficial por tipo (caneca de ágata, porcelana, ferro fundido, pote hermético, garrafa térmica). O P&R da Anvisa (A25) trata de migração e certificação, não de uso ou conservação. Também não achei se garrafa térmica tem regulamento Inmetro. Buscas: "Anvisa materiais em contato com alimentos panelas orientações consumidor", "Inmetro panelas metálicas".
- **Granola, azeite (texto oficial), cuidados de conservação de mel, café e azeite:** as normas lidas não trazem instruções de conservação. Documentos da Embrapa e da Epamig sobre azeite apareceram na busca, mas os hosts estão bloqueados.
- **Tipos de brinquedo** (pião, quebra-cabeça, boneca de vinil): não achei definição oficial acessível. O texto da Portaria Inmetro 302/2021 não foi lido.
- **Tipos de cosmético e de perfume:** não há definição oficial de "deo colônia", "body splash" nem "eau de parfum", nem faixas de concentração. Só a lista de Grau 1 e Grau 2 (A19).
- **Extrator de leite:** não está na NBCAL (A26). Pelo ML tem registro ou notificação na Anvisa (A8), mas o enquadramento como produto para saúde não foi confirmado.
- **Mochila:** fora da Portaria 423/2021 (A23). Não confirmei se se enquadra como produto têxtil (Portaria 118/2021 exige no mínimo 80% da massa em fibras, A20).
- **Lactose:** é dizer obrigatório (A17), mas ficou fora da tabela para respeitar o limite de 8 atributos. Ver "Perguntas novas".

## Impacto no projeto (interpretação)

### Como ler as tabelas
- **Atributos:** "existente" = a chave já está em `config/catalog.yaml`, e a proposta é marcá-la como recomendada na categoria ou no tipo. "nova" = a chave precisa ser criada. A coluna "categoria/tipo" diz onde a chave é recomendada; sem tipo, vale para a categoria toda. Nenhum atributo novo é obrigatório (ADR 0011, A.2). `percent` é um `kind` novo (**ASSUMPTION**), necessário para o percentual de cacau.
- **Booleanos de alegação do ML** (`IS_HYPOALLERGENIC_*`, `IS_DERMATOLOGICALLY_TESTED`, `IS_BPA_FREE`, `IS_ANTI_AGING`, `WITH_ADDED_SUGAR`...) ficaram **fora** de propósito. São alegações que exigem prova (R02-A11) ou alegação nutricional regulada. Se um dia entrarem, devem ser os `allowed_if_attribute` de `blocked_terms.yaml`, não atributos de texto livre.
- **Tempos de conservação da garrafa térmica** (A5) são dado de desempenho. Não proponho como recomendado. Se o ERP tiver o dado, o texto pode citá-lo como atributo.

### Tabela 1 — atributos recomendados por categoria

| chave | rótulo | tipo | unidade | categoria / tipo | fonte |
|---|---|---|---|---|---|
| `net_weight` (existente) | Peso líquido | medida (mass) | g | alimentos (exceto azeite) | A2; A17 |
| `net_volume` (existente) | Volume líquido | medida (volume) | ml | alimentos / azeite | A2 |
| `ingredients` (nova) | Lista de ingredientes | texto | — | alimentos | A17; A2 (`MAJOR_INGREDIENT`) |
| `allergens` (nova) | Alergênicos | texto | — | alimentos | A17 |
| `gluten_statement` (nova) | Contém / não contém glúten | texto | — | alimentos | A17 (Lei 10.674/2003); A2 (`IS_GLUTEN_FREE`) |
| `shelf_life` (existente) | Prazo de validade | texto | — | alimentos | R05-A20 |
| `floral_origin` (nova) | Florada | texto | — | alimentos / mel | A12 (9.2) |
| `honey_presentation` (nova) | Apresentação do mel (líquido, cristalizado, cremoso, favo) | texto | — | alimentos / mel | A12 (2.2.3); A2 (`HONEY_FORMAT`) |
| `coffee_species` (nova) | Espécie do café (arábica, canéfora, blend) | texto | — | alimentos / café | A14 |
| `roast_level` (nova) | Ponto de torra | texto | — | alimentos / café | A14; A2 (`TOASTED_LEVEL`) |
| `grind` (nova) | Moagem | texto | — | alimentos / café | A14 (opcional); A2 (`COFFEE_FORMAT`) |
| `olive_oil_classification` (nova) | Classificação do azeite | texto | — | alimentos / azeite | A15 (média); A2 (`COOKING_OIL_TYPE`) |
| `cocoa_percentage` (nova) | Percentual de cacau | medida (percent, **ASSUMPTION**) | % | alimentos / chocolate | A16 |
| `inmetro_registration` (existente) | Registro Inmetro | texto | — | brinquedos | A3; A22; R05-A32 |
| `age_range` (existente) | Faixa etária | texto | — | brinquedos | A3; A22 |
| `material` (existente) | Material | texto | — | brinquedos | A3 (`MATERIALS`/`TOY_MATERIALS`) |
| `height` / `width` / `length` (existentes) | Dimensões | medida (length) | cm | brinquedos | A3 |
| `pieces_count` (nova) | Quantidade de peças | texto (número) | — | brinquedos / blocos de montar, quebra-cabeça | A3 (`PIECES_NUMBER`) |
| `filling_material` (nova) | Material do enchimento | texto | — | brinquedos / pelúcia, boneca de pano | A3 (`FILLING_MATERIAL`) |
| `character` (nova) | Personagem | texto | — | brinquedos | A3 (`CHARACTER`) |
| `anvisa_notification` (existente) | Notificação Anvisa | texto | — | cosmeticos | A4 |
| `net_volume` / `net_weight` (existentes) | Conteúdo líquido | medida | ml / g | cosmeticos | A4 (`UNIT_VOLUME`) |
| `ingredients_inci` (nova) | Composição (INCI) | texto | — | cosmeticos | A18 |
| `usage_instructions` (nova) | Modo de uso | texto | — | cosmeticos | R02-A8 (RDC 907, art. 13, III, "a", via Voto 210/2026) |
| `color` (existente) | Cor / tom | texto | — | cosmeticos / batom, base, esmalte, máscara para cílios | A4 (`COLOR` obr. em batom; `FOUNDATION_TONE`) |
| `finish` (nova) | Acabamento | texto | — | cosmeticos / base, batom, esmalte | A4 (`FINISH`) |
| `skin_type` (nova) | Tipo de pele | texto | — | cosmeticos / base, loção hidratante corporal | A4 (`SKIN_TYPE`) |
| `anvisa_notification` (existente) | Notificação Anvisa | texto | — | higiene_pessoal | A6 |
| `net_volume` / `net_weight` (existentes) | Conteúdo líquido | medida | ml / g | higiene_pessoal | A6 |
| `ingredients_inci` (nova) | Composição (INCI) | texto | — | higiene_pessoal | A18 |
| `usage_instructions` (nova) | Modo de uso | texto | — | higiene_pessoal | R02-A8 |
| `fragrance` (nova) | Fragrância | texto | — | higiene_pessoal / desodorante aerossol, shampoo, sabonete em barra | A6 (`FRAGRANCE`) |
| `hair_type` (nova) | Tipo de cabelo | texto | — | higiene_pessoal / shampoo | A6 (`HAIR_TYPES`) |
| `flavor` (nova) | Sabor | texto | — | higiene_pessoal / creme dental | A6 (`FLAVOR`) |
| `net_volume` (existente) | Volume | medida (volume) | ml | perfumaria | A10 (`UNIT_VOLUME` obr.) |
| `perfume_concentration` (nova) | Tipo de perfume (eau de parfum, deo colônia, body splash...) | texto | — | perfumaria | A10 (`PERFUME_TYPE`) |
| `olfactory_family` (nova) | Família olfativa | texto | — | perfumaria | A10 |
| `olfactory_notes` (nova) | Notas olfativas | texto | — | perfumaria | A10 |
| `gender` (existente) | Gênero | texto | — | perfumaria | A10 |
| `anvisa_notification` (existente) | Notificação Anvisa | texto | — | perfumaria | A10 |
| `ingredients_inci` (nova) | Composição (INCI) | texto | — | perfumaria | A18 |
| `country_of_origin` (nova) | País de origem | texto | — | perfumaria | A10 (`ORIGIN_COUNTRY`) |
| `material` (existente) | Material | texto | — | cozinha | A5 (obr. em canecas) |
| `capacity` (existente) | Capacidade | medida (volume) | ml | cozinha | A5 (obr. em garrafas térmicas e potes) |
| `color` (existente) | Cor | texto | — | cozinha | A5 |
| `diameter` (nova) | Diâmetro | medida (length) | cm | cozinha / panela, caneca | A5 (`DIAMETER`) |
| `dishwasher_safe` (nova) | Pode ir à lava-louças | texto (sim/não) | — | cozinha / caneca, pote hermético | A5 (`IS_DISHWASHER_SAFE`) |
| `microwave_safe` (nova) | Pode ir ao micro-ondas | texto (sim/não) | — | cozinha / caneca, pote hermético | A5 (`IS_MICROWAVE_SAFE`) |
| `compatible_stoves` (nova) | Fogões compatíveis | texto | — | cozinha / panela | A5 (`COMPATIBLE_RANGE_TYPES`) |
| `inmetro_registration` (existente) | Registro Inmetro | texto | — | cozinha / panela (metálica: alumínio, ferro fundido, inox) | A24; A25 |
| `age_range` (existente) | Faixa etária | texto | — | infantil | A7 (`RECOMMENDED_AGE_GROUP` em toalhas) |
| `material` / `composition` (existentes) | Material / composição | texto | — | infantil | A7; A20 (toalha) |
| `capacity` (existente) | Capacidade | medida (volume) | ml | infantil / lancheira térmica, mochila | A7 |
| `height` / `width` / `depth` (existentes) | Dimensões | medida (length) | cm | infantil | A7 |
| `care_instructions` (existente) | Cuidados | texto | — | infantil / toalha de banho | A20 |
| `country_of_origin` (nova) | País de origem | texto | — | infantil / toalha de banho | A20 |
| `inmetro_registration` (existente) | Registro Inmetro | texto | — | infantil / lancheira térmica | A23 |
| `material` (existente) | Material | texto | — | infantil_nbcal / bico, chupeta, mamadeira | A8; A26 |
| `capacity` (existente) | Capacidade | medida (volume) | ml | infantil_nbcal / mamadeira | A8 |
| `age_range` (existente) | Faixa etária | texto | — | infantil_nbcal / bico, chupeta, mamadeira | A8 |
| `flow_rate` (nova) | Fluxo do bico | texto | — | infantil_nbcal / bico, mamadeira | A8 (`FLOW_RATE`) |
| `inmetro_registration` (existente) | Registro Inmetro | texto | — | infantil_nbcal / bico, chupeta, mamadeira | A25 |
| `anvisa_registration` (existente) | Registro Anvisa | texto | — | infantil_nbcal / extrator de leite | A8 (fraco; enquadramento não confirmado) |
| `power_source` (nova) | Alimentação (manual, pilha, bivolt...) | texto | — | infantil_nbcal / extrator de leite | A8 (`POWER_SUPPLY_TYPES`) |
| `composition` (existente) | Composição (fibras, %) | texto | — | moda (exceto tênis) | A20; A9 |
| `care_instructions` (existente) | Cuidados | texto | — | moda | A20 |
| `size` (existente) | Tamanho | texto | — | moda | A20; A9 (obr.) |
| `color` (existente) | Cor | texto | — | moda | A9 (obr.) |
| `gender` (existente) | Gênero | texto | — | moda | A9 (obr.) |
| `material` (existente) | Material principal | texto | — | moda | A9 (`MAIN_MATERIAL` obr.; no tênis: materiais externo, interno e da sola) |
| `country_of_origin` (nova) | País de origem | texto | — | moda | A20; A21 |
| `sleeve_type` (nova) | Tipo de manga | texto | — | moda / camiseta, vestido, moletom | A9 (`SLEEVE_TYPE` obr. em camisetas) |
| `pharmaceutical_form` (nova) | Forma de apresentação (pó, cápsula...) | texto | — | suplementos | A27; A11 (`SUPPLEMENT_FORMAT` obr.) |
| `flavor` (nova) | Sabor | texto | — | suplementos | A11 (obr.) |
| `net_weight` (existente) | Peso líquido | medida (mass) | g | suplementos | A11 |
| `serving_size` (nova) | Porção | medida (mass) | g | suplementos | A11 (`SERVING_WEIGHT`) |
| `ingredients` (nova) | Lista de ingredientes | texto | — | suplementos | A11 (`INGREDIENTS`); A17 |
| `allergens` (nova) | Alergênicos | texto | — | suplementos | A17 (regra de alimentos; aplicação a suplementos é interpretação) |
| `gluten_statement` (nova) | Contém / não contém glúten | texto | — | suplementos | A17; A11 (`IS_GLUTEN_FREE`) |

Contagem por categoria, somando a categoria e um tipo: alimentos 6 a 8; brinquedos 6 a 8; cosméticos 7; higiene pessoal 5 a 6; perfumaria 8; cozinha 5 a 8; infantil 5 a 7; infantil_nbcal 4 a 5; moda 7 a 8; suplementos 7, além dos obrigatórios atuais (`gtin`, `anvisa_registration`).

### Tabela 2 — entradas propostas para a base de conhecimento

Todas nascem com `status: proposto`. A coluna "passa?" é o resultado de um script que aplica `config/blocked_terms.yaml` do mesmo jeito que o projeto: palavra inteira, sem acento e sem diferenciar maiúsculas, respeitando `categories`. O script foi conferido com frases negativas ("seguro", "reciclável", "cura" e "100% natural" foram acusados). **Atenção:** passar nos termos não substitui a revisão humana.

| id | categoria | tipos | texto | fonte | passa? |
|---|---|---|---|---|---|
| K-ALI-MEL-01 | alimentos | mel | Mel é o alimento produzido pelas abelhas melíferas a partir do néctar das flores ou de secreções de partes vivas das plantas. | R08-A12 | sim |
| K-ALI-MEL-02 | alimentos | mel | O mel pode se apresentar líquido, cristalizado ou parcialmente cristalizado. | R08-A12 | sim |
| K-ALI-MEL-03 | alimentos | mel | A cristalização do mel é um processo natural de solidificação, que ocorre pela cristalização dos açúcares. | R08-A12 | sim |
| K-ALI-MEL-04 | alimentos | mel | O mel é uma solução concentrada de açúcares, com predominância de glicose e frutose. | R08-A12 | sim |
| K-ALI-MEL-05 | alimentos | mel | A cor do mel varia de quase incolor a pardo-escura, e o sabor e o aroma variam conforme a origem floral. | R08-A12 | sim |
| K-ALI-CAFE-01 | alimentos | café | O café torrado é classificado em dois grupos: torrado em grão e torrado e moído. | R08-A14 | sim |
| K-ALI-CAFE-02 | alimentos | café | O rótulo do café torrado informa a espécie, arábica ou canéfora (também chamada de robusta ou conilon), ou a espécie predominante, no caso de blend. | R08-A14 | sim |
| K-ALI-CAFE-03 | alimentos | café | O rótulo do café torrado informa o ponto de torra; o grau de moagem é uma informação opcional. | R08-A14 | sim |
| K-ALI-CAFE-04 | alimentos | café | Blend de café é a combinação de duas ou mais espécies ou qualidades de café. | R08-A14 | sim |
| K-ALI-AZEITE-01 | alimentos | azeite | Azeite de oliva é o produto obtido somente do fruto da oliveira (Olea europaea L.), sem uso de solvente e sem mistura com outros óleos. | R08-A15 (média) | sim |
| K-ALI-AZEITE-02 | alimentos | azeite | A classificação oficial do azeite de oliva tem os tipos extravirgem, virgem e lampante. | R08-A15 (média) | sim |
| K-ALI-CHOC-01 | alimentos | chocolate | Os sólidos totais de cacau do chocolate são a soma da manteiga de cacau e dos sólidos secos desengordurados das amêndoas de cacau fermentadas, secas e descascadas. | R08-A16 | sim |
| K-BRI-GERAL-01 | brinquedos | (todos) | A embalagem de brinquedo traz, em português, a descrição do conteúdo, as instruções de uso e montagem, a data de fabricação e os dados do fornecedor. | R08-A22 | sim |
| K-BRI-GERAL-02 | brinquedos | (todos) | A faixa etária indicada no brinquedo se refere ao desenvolvimento cognitivo da criança e ao aproveitamento do brinquedo. | R08-A22 | sim |
| K-COS-GERAL-01 | cosmeticos | (todos) | A lista de ingredientes de cosméticos usa a Nomenclatura Internacional de Ingredientes Cosméticos (INCI). | R08-A18 | sim |
| K-COS-GERAL-02 | cosmeticos | (todos) | A composição em português pode aparecer logo após a lista INCI ou em formato digital, acessado por um código no rótulo. | R08-A18 | sim |
| K-HIG-GERAL-01 | higiene_pessoal | (todos) | A lista de ingredientes de produtos de higiene pessoal usa a Nomenclatura Internacional de Ingredientes Cosméticos (INCI). | R08-A18 | sim |
| K-HIG-CREME-01 | higiene_pessoal | creme dental | Na classificação de produtos da Anvisa, o creme dental é chamado de dentifrício. | R08-A19 | sim |
| K-HIG-DESOD-01 | higiene_pessoal | desodorante aerossol | Na classificação da Anvisa, desodorante axilar e desodorante antitranspirante axilar são tipos distintos de produto. | R08-A19 | sim |
| K-PER-GERAL-01 | perfumaria | (todos) | A lista de ingredientes de perfumes usa a Nomenclatura Internacional de Ingredientes Cosméticos (INCI). | R08-A18 | sim |
| K-PER-GERAL-02 | perfumaria | (todos) | Na classificação da Anvisa, água de colônia, água perfumada, perfume e extrato aromático formam um mesmo tipo de produto. | R08-A19 | sim |
| K-MOD-GERAL-01 | moda | calça jeans, camiseta, moletom, vestido | A etiqueta de roupas informa o nome das fibras têxteis e o percentual de cada uma na composição. | R08-A20 | sim |
| K-MOD-GERAL-02 | moda | calça jeans, camiseta, moletom, vestido | Os cuidados de conservação aparecem na etiqueta por símbolos ou texto, na ordem: lavagem, alvejamento, secagem, passadoria e limpeza profissional. | R08-A20 | sim |
| K-MOD-GERAL-03 | moda | calça jeans, camiseta, moletom, vestido | A etiqueta de produtos têxteis indica o país de origem, precedido de "Feito no(a)", "Fabricado no(a)" ou "Indústria". | R08-A20 | sim |
| K-MOD-TENIS-01 | moda | tênis | A etiqueta de calçados informa a composição dos materiais predominantes, o país de origem e o tamanho. | R08-A21 (baixa) | sim |
| K-INF-TOALHA-01 | infantil | toalha de banho | A etiqueta da toalha de banho informa a composição das fibras em percentual e os cuidados de conservação. | R08-A20 | sim |
| K-NBC-CHUPETA-01 | infantil_nbcal | chupeta | Chupeta é um bico artificial destinado à sucção, sem a finalidade de administrar alimentos, medicamentos ou líquidos. | R08-A26 | sim |
| K-NBC-BICO-01 | infantil_nbcal | bico de mamadeira | Bico de mamadeira é o objeto destinado à sucção com a finalidade de administrar alimentos ou líquidos. | R08-A26 | sim |
| K-SUP-GERAL-01 | suplementos | (todos) | Suplemento alimentar é um produto para ingestão oral, apresentado em formas como cápsulas, comprimidos, pós ou líquidos. | R08-A27 | sim |
| K-SUP-GERAL-02 | suplementos | (todos) | A denominação de venda é "Suplemento Alimentar" seguida da forma de apresentação, como "Suplemento Alimentar em pó". | R08-A27 | sim |
| K-SUP-GERAL-03 | suplementos | (todos) | O prazo de validade do suplemento considera as instruções de conservação indicadas pelo fabricante. | R08-A27 | sim |

Contagem por categoria: alimentos 12; brinquedos 2; cosméticos 2; higiene pessoal 3; perfumaria 2; moda 4; infantil 1; infantil_nbcal 2; suplementos 3; cozinha 0. Total: 31.

### Observações para quem aprova (interpretação)
1. **Fonte não primária em categoria regulada.** Pela ADR 0011, B.5, as categorias sensíveis só aceitam fatos com fonte primária oficial. Por isso K-ALI-AZEITE-01 e 02 (A15, republicação) **não devem ser aprovadas** até alguém ler a IN 1/2012 em fonte oficial. K-NBC-* (A26) vêm de transcrição oficial da Anvisa: decidir se ela basta.
2. **Fatos sobre rótulo** (K-ALI-CAFE-02 e 03, K-MOD-*, K-INF-TOALHA-01, K-BRI-GERAL-01) dizem o que a norma manda informar, não que o produto informa. Se o gerador usar a frase para um produto concreto, ela vira afirmação sobre aquele produto. Sugiro aprovar só se o gerador as tratar como contexto, ou reescrevê-las quando o atributo correspondente estiver preenchido.
3. **Excluídas de propósito, mesmo com fonte:**
   - "o mel não pode ter aditivos ou açúcar adicionado" (A12, itens 4.1.1 e 5). Vira "sem aditivos", que destaca ausência própria de todo produto do tipo e induz a erro (RDC 727, art. 4º, I, R02-A14; interpretação).
   - "o selo do Inmetro é obrigatório em brinquedos e panelas" e a frase do Inmetro "Brinquedo seguro é aquele que traz o Selo" (A22, A24). São alegação de segurança e conformidade (bloqueada na T16), e o uso da marca Inmetro em publicidade exige autorização (A24).
   - A restrição "proibido para menores de 3 anos" (A22). É informação de segurança, que deve vir do atributo e do rótulo, não da base.
   - Percentuais mínimos de cacau (A16). Dependem de data e de regulamentação.
   - Qualquer fato sobre proteína, colágeno ou creatina como "fonte de" (A27). "Fonte de" é alegação nutricional regulada, e a ADR veda alegação em suplementos.
   - O aviso obrigatório do Ministério da Saúde em mamadeiras, bicos e chupetas (A26, art. 16 §1º). É texto legal fixo, não fato da base. Se o projeto publicar essas categorias, ele deveria entrar como bloco obrigatório na geração, e isso merece decisão própria.
4. **NBCAL:** a lei veda a promoção comercial de mamadeiras, bicos e chupetas (R02-A27). Um texto de venda mais rico pode ser, ele mesmo, promoção. Sugiro que a T18 **não** enriqueça descrições dessas três categorias sem validação jurídica. O extrator de leite não está na lista da lei (A26).
5. **Albumina (A27):** a albumina de ovo não está entre os constituintes autorizados em suplemento alimentar. O produto do catálogo de teste pode estar mal enquadrado (talvez seja alimento comum). Verificar antes de gerar texto como "suplemento".
6. **Mel em revisão (A13) e chocolate (A16):** reveja as entradas quando sair o novo RTIQ do mel e a regulamentação da Lei 15.404/2026.

### Sites bloqueados que fariam diferença

| Host | Situação | O que destravaria |
|---|---|---|
| `www.embrapa.br` e `www.infoteca.cnptia.embrapa.br` | 403 do proxy | documentos da Embrapa sobre azeite (ex.: https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1165759/1/DOC-148.pdf), mel e café: fatos de conservação e características dos tipos |
| `anvisalegis.datalegis.net` | 403 do proxy (já na R02) | texto da RDC 907/2024 (rotulagem de cosméticos, Anexo I de Grau 1 e 2) |
| `www.in.gov.br` | 403 do proxy | texto oficial da IN MAPA 1/2012 (azeite), da Portaria Inmetro 459/2025 (calçados) e da Lei 15.404/2026 |
| `www.legisweb.com.br` | 403 do proxy | republicação da IN 1/2012 (azeite) e da RDC 907/2024 |
| `www.agenciaminas.mg.gov.br` | 403 do proxy | material da Epamig sobre azeite (https://www.agenciaminas.mg.gov.br/news/pdf/112374.pdf) |
| `bvsms.saude.gov.br` | 403 do proxy | RDC 211/2005 e outros textos do Saúde Legis |
| `www.planalto.gov.br` | sem resposta (não é bloqueio do proxy) | Lei 11.265/2006 e Lei 10.674/2003 em texto compilado |
| `www.gov.br/participamaisbrasil` e parte do FAQ do Inmetro | sem resposta ou 502 (instabilidade, não bloqueio) | consulta pública de calçados; requisitos e marcações de panelas metálicas |

## Perguntas novas
- **Lactose e alergênicos como atributos estruturados:** são dizeres obrigatórios (A17). Como modelar "contém / pode conter / não contém" sem criar alegação ("sem lactose" é alegação regulada)? Sobrepõe-se a R02.
- **NBCAL e texto de venda:** descrição de mamadeira, bico e chupeta em marketplace é "promoção comercial" para a Lei 11.265/2006? Pede parecer jurídico.
- **Enquadramento da albumina e do extrator de leite:** a albumina é suplemento, alimento ou produto de ovo (MAPA)? O extrator é produto para saúde (Anvisa)?
- **Booleanos de alegação dos marketplaces** (ML `IS_HYPOALLERGENIC_*`, `IS_DERMATOLOGICALLY_TESTED`, `IS_BPA_FREE`): mapeá-los para os `allowed_if_attribute` de `config/blocked_terms.yaml` na etapa de publicação.
- **Atributos obrigatórios do ML por categoria** (A2 a A11), agora que a API abriu: a R05 pode ser atualizada com os `required` reais (ex.: `MATERIAL` em canecas, `SLEEVE_TYPE` em camisetas, `PERFUME_NAME` em perfumes, `SUPPLEMENT_FORMAT` em suplementos).
