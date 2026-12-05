# Visão geral: problema, solução e plano

Documento de entrada do projeto. Explica **por que** ele existe, **o que** ele faz e **como** está sendo construído. Os detalhes ficam nos documentos citados em cada seção.

> Projeto de portfólio. Todos os dados são sintéticos.

---

## 1. Contexto e problema

### O problema de negócio
Empresas que vendem por vários canais (loja própria, marketplaces, e-mail) mantêm o cadastro dos produtos no ERP. O cadastro costuma ter os **dados técnicos** (marca, material, medidas, registros), mas o **texto de venda** é fraco:

- descrições vazias, ou copiadas da ficha do fornecedor;
- títulos fora do padrão de busca;
- o mesmo texto usado em todos os canais, embora cada canal tenha regras próprias;
- dados técnicos incompletos ou contraditórios no próprio ERP.

Escrever tudo à mão não escala para catálogos com milhares de produtos. E as regras não são triviais:

- **Cada canal tem seu limite.** O título pode ter até 60 caracteres na maior parte das categorias do Mercado Livre, 75 na Amazon (desde julho de 2026), 120 na Shopee e cerca de 100 na Magalu ([R01](research/R01-limites-marketplaces.md)).
- **Há setores regulados.** Cosméticos, alimentos, suplementos e produtos infantis têm alegações proibidas pela Anvisa, pelo CONAR e pelo Código de Defesa do Consumidor. Por exemplo: alegação terapêutica em cosmético, emagrecimento, "aprovado pela Anvisa" e frases que comparem fórmula infantil ao leite materno ([R02](research/R02-alegacoes-restritas.md)).
- **Há mitos de mercado.** Os limites de 60 e 160 caracteres para meta tags são prática comum de ferramentas de SEO, não regra do Google ([R03](research/R03-seo-pagina-produto.md)).

### Por que IA sozinha não resolve
Um modelo de linguagem escreve bem, mas **inventa**. Ele pode afirmar uma medida, um material ou um benefício que não está no cadastro. Num texto de venda, isso é propaganda enganosa e gera devolução e reclamação.

O mercado mede a **completude** dos anúncios (atributos preenchidos, prontidão por canal), mas nenhum índice público mede se o conteúdo é **verdadeiro** ([R06](research/R06-qualidade-conteudo.md)). Essa é a lacuna que o projeto ataca.

---

## 2. Objetivo

Aumentar a cobertura de conteúdo do catálogo **sem introduzir informação falsa**, reduzindo o tempo de revisão humana por produto.

| Métrica | Meta inicial |
|---|---|
| Taxa de alucinação (conteúdo com algum fato fora do cadastro) | < 2% |
| Aprovação sem edição pelo revisor | > 60% |
| Aprovação automática, cobertura, tempo de revisão, custo por produto | medir |

Definições completas na [SPEC §6](../SPEC.md#6-métricas).

---

## 3. A solução

Um **pipeline** que lê os produtos do ERP, gera o texto de cada canal com IA, verifica o texto de forma automática e manda para revisão humana só o que precisa.

```
 Odoo 18 (ERP)
     │
     ▼
 1. Extrair ─────► 2. Normalizar ─────► produtos sem dados suficientes
                       │                  vão para "faltam atributos"
                       ▼
                 3. Gerar texto  ◄──────────────┐
                 (Groq, modelo aberto)          │ no máximo 1 reparo
                       │                        │ com os erros (RN-09)
                       ▼                        │
                 4. Validar ────── erro ────────┘
                 (regras + juiz de IA)
                       │
                       ▼
                 5. Rotear
                  │        │
        seguro e  │        │  erro, aviso, categoria sensível
        barato    │        │  ou produto caro
                  ▼        ▼
          aprovação     6. Revisão humana (fila web)
          automática       aprovar · editar · rejeitar com motivo
                  │        │
                  └───┬────┘
                      ▼
                 7. Publicar no Odoo
                 (só campos de e-commerce, dry-run por padrão)
```

### Princípios
1. **Nunca inventar (RN-02).** O modelo recebe só os atributos validados. Todo número e material citado no texto precisa existir no cadastro. Um segundo modelo atua como juiz de fidelidade.
2. **Dado ruim não gera texto (RN-01).** Produto sem atributo obrigatório da categoria é bloqueado antes de chegar à IA, e o problema volta para quem cuida do cadastro.
3. **Revisão humana por exceção (RN-05, RN-06).** Só vai para a fila o que tem problema, é de categoria sensível (cosméticos, suplementos, infantil...) ou é caro. O resto é aprovado automaticamente.
4. **Regras com fonte.** Limites por canal, termos bloqueados e atributos obrigatórios vêm de pesquisa citada. O que não tem fonte é marcado como `ASSUMPTION` ([`config/`](../config/)).
5. **Publicação segura (RN-07).** Nada é escrito no ERP sem um comando explícito. O texto vai só para os campos da loja virtual, nunca para a descrição que sai em pedidos e notas fiscais ([ADR 0004](decisions/0004-campos-de-publicacao.md)).
6. **Medir tudo.** Cada chamada de IA fica registrada (modelo, prompt, tokens, custo, resultado), e a qualidade é medida contra um dataset de referência revisado por humano.

### Fora do escopo
Geração de imagens, tradução, integração direta com marketplaces reais e qualquer dado pessoal de cliente.

---

## 4. Como vamos fazer

### 4.1 Arquitetura e tecnologias

| Camada | Escolha | Decisão |
|---|---|---|
| ERP | Odoo 18 Community, em Docker | [ADR 0003](decisions/0003-versao-do-odoo.md) |
| Linguagem e contratos | Python 3.11+, Pydantic v2 | [ADR 0001](decisions/0001-contratos-primeiro.md) |
| IA | Groq com modelos de pesos abertos (`gpt-oss-120b` e `gpt-oss-20b` em comparação) | [ADR 0002](decisions/0002-provedor-e-modelo.md), [R07](research/R07-groq-modelos.md) |
| Orquestração do pipeline | Python puro, sem framework de agentes; comparação com LangGraph planejada | [ADR 0006](decisions/0006-orquestracao-do-pipeline.md) |
| Fila de revisão | FastAPI + HTMX | [ADR 0005](decisions/0005-interface-de-revisao.md) |
| Organização do código | Quatro camadas (domínio, aplicação, infraestrutura, interfaces), DDD tático com o agregado `ContentItem`, injeção de dependência pelo `AppBuilder` e fluent interface onde ela deixa o código mais seguro; regras verificadas por teste | [ADR 0009](decisions/0009-camadas-injecao-ddd.md) |
| Linguagem do projeto | Os mesmos termos no código, na SPEC e nas tarefas | [Glossário](glossario.md) |

Lista completa em [`architecture/stack.md`](architecture/stack.md). Diagramas de casos de uso e de classes em [`architecture/diagrams/`](architecture/diagrams/README.md).

### 4.2 Como o projeto é construído: orquestração de agentes de IA
O projeto também serve para praticar **desenvolvimento orquestrado com IA**. O fluxo é este:

1. **Contratos antes do código.** Os tipos de dados compartilhados (`domain/`) e o catálogo de atributos (`config/catalog.yaml`) são definidos antes de paralelizar. Assim, tarefas feitas por agentes diferentes se encaixam. Foi o que aconteceu na T02 e na T04: feitas em paralelo, a normalização encontrou 100% das sujeiras plantadas pelo catálogo de teste, sem nenhum falso problema.
2. **Tarefas pequenas e independentes** ([`process/TASKS.md`](process/TASKS.md)), organizadas em ondas. Cada tarefa roda num agente com sua própria cópia do repositório (worktree).
3. **Pesquisa no lugar do especialista.** Sem ninguém da área no time, um agente pesquisador busca as regras de mercado na internet, cita fonte e nível de confiança, e passa por uma segunda rodada de verificação ([`research/`](research/README.md)). Na primeira rodada, a verificação corrigiu 43% dos achados de uma das pesquisas.
4. **Checks obrigatórios.** Nenhuma tarefa é dada como pronta sem lint, tipos e testes passando, inclusive os testes que verificam a arquitetura e a integração entre tarefas.
5. **Pontos de decisão humana.** Aprovação das pesquisas, escolhas de stack, revisão das decisões de cada tarefa e qualquer escrita no ERP.
6. **Rastro de tudo.** Decisões em ADRs, commits no padrão Conventional Commits e um [diário de orquestração](process/orchestration-log.md) que registra o que a IA acertou, o que errou e o que aprendemos.

Regras para os agentes em [`CLAUDE.md`](../CLAUDE.md).

### 4.3 Estado atual e próximos passos

| Etapa | Tarefa | Situação |
|---|---|---|
| Base: contratos, SPEC, regras | T01, T07, T13 | pronto |
| Pesquisa de domínio | R01 a R07 | aprovadas |
| Catálogo de teste no Odoo | T02 | pronto; falta rodar com Docker (revisão humana) |
| Normalização | T04 | pronto; decisões em revisão humana |
| Extração do Odoo | T03 | próxima |
| Gerador no Groq e comparação de modelos | T05 | próxima |
| Validações completas e juiz de fidelidade | T06 | aberto |
| Fila de revisão web | T08 | aberto |
| Publicação no Odoo | T09 | aberto |
| Dataset de referência e avaliação | T10 | aberto |
| Orquestrador e comando ponta a ponta | T11 | aberto |
| Comparação com LangGraph | T14 | aberto |
| Resultados e documentação final | T12 | aberto |

---

## 5. Riscos e como estão sendo tratados

| Risco | Tratamento |
|---|---|
| A IA inventar fatos | Entrada só com atributos validados; checagem determinística de números; juiz de fidelidade; um reparo no máximo; métrica de alucinação medida contra referência humana |
| Regras de mercado erradas ou desatualizadas | Pesquisa com fonte e data, passada de verificação, aprovação humana; tudo o que não tem fonte é marcado como `ASSUMPTION` |
| Tema regulatório (Anvisa, CONAR, CDC) | Termos bloqueados com a norma citada; categorias sensíveis sempre passam por revisão humana. Não substitui parecer jurídico |
| Groq aposentar o modelo escolhido | Nome do modelo no `.env`; checagem no início de cada execução; modelo reserva já avaliado ([ADR 0002](decisions/0002-provedor-e-modelo.md)) |
| Limites do plano gratuito do Groq | Controle por tokens por minuto; o plano Free serve para a comparação, e o catálogo inteiro exige o plano pago |
| Dados sintéticos não refletirem a realidade | Sujeiras de propósito, rotuladas e conferidas por teste; revisão humana do catálogo no Odoo |
| Escrita acidental no ERP | Dry-run por padrão; escrita só pelo pacote `erp/`; recusa de Odoo não local para o catálogo de teste |

---

## 6. Onde encontrar cada coisa

| Quero saber... | Documento |
|---|---|
| As regras de negócio e critérios de aceitação | [`SPEC.md`](../SPEC.md) |
| Por que cada decisão foi tomada | [`decisions/`](decisions/) |
| Quais tecnologias e por quê | [`architecture/stack.md`](architecture/stack.md) |
| Como o sistema é usado e como o código se organiza | [`architecture/diagrams/`](architecture/diagrams/README.md) |
| O que está sendo feito agora | [`process/TASKS.md`](process/TASKS.md) |
| Como a IA foi usada para construir o projeto | [`process/orchestration-log.md`](process/orchestration-log.md) |
| De onde vêm as regras de mercado | [`research/`](research/README.md) |
| Como rodar | [`README.md`](../README.md) |
