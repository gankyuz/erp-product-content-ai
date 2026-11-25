# R04 — Modelo de produtos e API externa do Odoo 17

- **Pergunta:** como produtos, variantes, categorias e atributos são modelados no Odoo 17 (`product.template`, `product.product`, `product.attribute`, `product.attribute.value`)? Como ler e escrever esses dados pela API externa (XML-RPC/JSON-RPC) e onde fica o campo de descrição de venda e de e-commerce?
- **Data da pesquisa:** 2026-11-24
- **Status:** substituído por R04-odoo18-produtos-api.md (ADR 0003)

## Resumo
O produto "vendável" é o `product.template` (nome, categoria interna, preço, descrições, linhas de atributo). Cada combinação de atributos vira um `product.product` (variante), que herda o template por delegação (`_inherits`) e tem SKU (`default_code`), código de barras e valores de atributo próprios. A descrição de venda (`description_sale`, texto puro) já existe com o módulo `product`. As descrições de e-commerce (`description_ecommerce` e `website_description`, HTML) e os campos de SEO (`website_meta_*`) só existem com `website_sale` instalado. A API XML-RPC/JSON-RPC (`/xmlrpc/2/common`, `/xmlrpc/2/object` → `execute_kw`, `/jsonrpc`) está no núcleo LGPL (`odoo/addons/base`), sem checagem de edição no código. A restrição a planos "Custom" da documentação vale para os planos pagos da Odoo S.A. Atenção: o suporte padrão do 17.0 **terminou em setembro de 2026**, e a tag Docker `odoo:17.0` não recebe build novo desde 2026-09-09. A 18.0 tem suporte até setembro de 2027.

Fontes: código no GitHub, branch `17.0`, e fontes `.rst` da documentação oficial (`github.com/odoo/documentation`, branch `17.0`), que geram as páginas de `odoo.com/documentation/17.0`. **O domínio `www.odoo.com` não resolveu nesta sessão** (bloqueado pela rede). Por isso, as páginas publicadas não foram abertas diretamente. Li os `.rst` que as geram.

## Achados
Abreviações usadas nas URLs: `GH17` = `https://github.com/odoo/odoo/blob/17.0`; `DOC17` = `https://github.com/odoo/documentation/blob/17.0/content`. Todas as fontes foram acessadas em 2026-11-24.

### Modelo de dados (addons/product)
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A1 | `product.template` tem `name` (Char, obrigatório, traduzível), `description` (Html, "nota interna"), `description_purchase` (Text) e `description_sale` (Text, traduzível). | GH17/addons/product/models/product_template.py#L40-L49 | sim | `description_sale = fields.Text('Sales Description', translate=True, help="A description of the Product that you want to communicate to your customers. This description will be copied to every Sales Order, Delivery Order and Customer Invoice/Credit Note")` | branch 17.0 | alta |
| A2 | No formulário, `description` aparece no grupo "Internal Notes" ("only for internal purposes"). `description_sale` fica na aba "Sales", que o módulo `product` deixa oculta (`invisible="1 or not sale_ok"`). O módulo `sale` remove esse `invisible`. Conclusão: o **campo** existe só com `product`, mas a aba só aparece na interface com `sale`. | GH17/addons/product/views/product_views.xml#L109-L121 ; GH17/addons/sale/views/product_views.xml#L9-L11 | sim | `placeholder="This note is only for internal purposes."` / `<page string="Sales" name="sales" invisible="1 or not sale_ok">` / sale: `<attribute name="invisible" remove="1" separator=" or ">` | 17.0 | alta |
| A3 | O módulo `product` depende só de `base`, `mail` e `uom`. `sale` e `website_sale` são opcionais para o modelo de produto. | GH17/addons/product/__manifest__.py#L8 | sim | `'depends': ['base', 'mail', 'uom'],` | 17.0 | alta |
| A4 | Campos básicos do template: `categ_id` (Many2one `product.category`, obrigatório, padrão "All"), `list_price` (Float "Sales Price", padrão 1.0), `sale_ok`, `active`, `uom_id`, `weight`, `volume`, `product_tag_ids`. `detailed_type` aceita `consu` e `service`; o módulo `stock` acrescenta `product` (Storable). | GH17/addons/product/models/product_template.py#L50-L111 ; GH17/addons/stock/models/product.py#L673-L678 | sim | `categ_id = fields.Many2one('product.category', 'Product Category', ... required=True)` / `list_price = fields.Float('Sales Price', default=1.0` / stock: `('product', 'Storable Product')` | 17.0 | alta |
| A5 | No template, `default_code` (SKU) e `barcode` são **calculados a partir da variante**. O valor é gravado no template, e o setter só propaga para a variante quando o template tem exatamente 1 variante. Em templates com várias variantes, o SKU fica em cada `product.product`. | GH17/addons/product/models/product_template.py#L128-L131 , #L238-L273 , #L477-L479 | sim | `default_code = fields.Char('Internal Reference', compute='_compute_default_code', inverse='_set_default_code', store=True)` / "Propagate the value ... to their unique variant. Only if it's a single variant product." | 17.0 | alta |
| A6 | `product.product` herda o template por delegação (`_inherits = {'product.template': 'product_tmpl_id'}`). Campos próprios: `default_code` (indexado, **sem restrição de unicidade** no modelo), `barcode`, `product_template_attribute_value_ids`, `lst_price` (calculado: preço do template + `price_extra`), `image_variant_1920`. | GH17/addons/product/models/product_product.py#L16-L49 | sim | `_inherits = {'product.template': 'product_tmpl_id'}` / `default_code = fields.Char('Internal Reference', index=True)` | 17.0 | alta |
| A7 | Ao criar um template, as variantes são geradas automaticamente (`_create_variant_ids`), a menos que o contexto traga `create_product_product=False`. | GH17/addons/product/models/product_template.py#L481-L488 | sim | `if self._context.get("create_product_product", True): templates._create_variant_ids()` | 17.0 | alta |
| A8 | `product.attribute` tem `name`, `create_variant` (`always` = Instantly, padrão; `dynamic`; `no_variant` = Never) e `display_type` (radio/pills/select/color/multi). O modo de criação não pode mudar depois que o atributo é usado em um produto. | GH17/addons/product/models/product_attribute.py#L23-L46 | sim | "Note: the variants creation mode cannot be changed once the attribute is used on at least one product." | 17.0 | alta |
| A9 | `product.attribute.value` tem `name` (traduzível), `attribute_id`, `default_extra_price`, `html_color` e `is_custom`, com unicidade `(name, attribute_id)`. | GH17/addons/product/models/product_attribute_value.py#L19-L57 | sim | `'unique (name, attribute_id)', "You cannot create two values with the same name for the same attribute."` | 17.0 | alta |
| A10 | A ligação template↔atributo é o modelo intermediário `product.template.attribute.line` (`product_tmpl_id`, `attribute_id`, `value_ids` M2M para `product.attribute.value`). Uma linha ativa precisa ter ao menos 1 valor, e os valores precisam pertencer ao atributo da linha. O template expõe essas linhas em `attribute_line_ids`. | GH17/addons/product/models/product_template_attribute_line.py#L18-L70 ; product_template.py#L115 | sim | "The attribute %(attribute)s must have at least one value for the product %(product)s." | 17.0 | alta |
| A11 | Cada par (linha, valor) gera um `product.template.attribute.value` (PTAV), com `price_extra`. A variante aponta para os PTAVs da sua combinação. | GH17/addons/product/models/product_template_attribute_value.py#L14-L67 ; product_product.py#L47 | sim | `'unique(attribute_line_id, product_attribute_value_id)'` / `product_template_attribute_value_ids = fields.Many2many('product.template.attribute.value', relation='product_variant_combination'` | 17.0 | alta |
| A12 | `product.category` é hierárquica (`parent_id`, `_parent_store`), com `complete_name` no formato "Pai / Filho" e `_rec_name = 'complete_name'`. Ela também define `product_properties_definition`, e o template tem `product_properties` (campo Properties definido pela categoria). | GH17/addons/product/models/product_category.py#L9-L34 ; product_template.py#L159 | sim | `category.complete_name = '%s / %s' % (category.parent_id.complete_name, category.name)` / `product_properties = fields.Properties('Properties', definition='categ_id.product_properties_definition', copy=True)` | 17.0 | alta |
| A13 | A imagem principal vem de `image.mixin` (`image_1920`, binário em base64 na API). A URL pública segue o padrão `/web/image/<model>/<id>/<field>`. | GH17/odoo/addons/base/models/image_mixin.py#L13 ; GH17/addons/web/controllers/binary.py#L152 ; GH17/addons/website/models/website.py#L1480-L1485 | sim | `'/web/image/<string:model>/<int:id>/<string:field>'` | 17.0 | alta |

### Descrições de e-commerce e SEO (addons/website_sale, addons/website)
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A14 | `website_sale` acrescenta ao `product.template` dois campos HTML traduzíveis: `website_description` ("Description for the website") e `description_ecommerce` ("eCommerce Description"). | GH17/addons/website_sale/models/product_template.py#L44-L57 | sim | `description_ecommerce = fields.Html(string="eCommerce Description", translate=html_translate, ...)` | 17.0 | alta |
| A15 | `website_sale` depende de `website`, `sale`, `website_payment`, `website_mail`, `portal_rating`, `digest` e `delivery`. Instalar `website_sale` instala `sale` junto. | GH17/addons/website_sale/__manifest__.py#L11 | sim | `'depends': ['website', 'sale', 'website_payment', 'website_mail', 'portal_rating', 'digest', 'delivery'],` | 17.0 | alta |
| A16 | Na página do produto da loja (17.0), `description_sale` aparece como texto curto ("will also appear on documents"), com `description_ecommerce` logo abaixo (descrição formatada). `website_description` fica no bloco `product_full_description`, no fim da página. | GH17/addons/website_sale/views/templates.xml#L1074-L1076 , #L1163 | sim | `<p t-field="product.description_sale" ... placeholder="A short description that will also appear on documents." />` / `<div t-field="product.description_ecommerce" ... placeholder="A detailed, formatted description to promote your product on this page.` | 17.0 | alta |
| A17 | Com `website_sale`, o template herda `website.seo.metadata`, que traz `website_meta_title` (Char), `website_meta_description` (Text), `website_meta_keywords` (Char) e `seo_name`. A meta description padrão é `description_sale`. | GH17/addons/website_sale/models/product_template.py#L15-L22 , #L678-L684 ; GH17/addons/website/models/mixins.py#L27-L31 | sim | `res['default_meta_description'] = self.description_sale` | 17.0 | alta |
| A18 | Publicação na loja: `is_published` / `website_published` (via `website.published.multi.mixin`). A categoria da loja é `public_categ_ids` → `product.public.category`, um modelo **separado** de `categ_id` (interna), também hierárquico e com `website_description` próprio. | GH17/addons/website/models/mixins.py#L186-L187 ; GH17/addons/website_sale/models/product_template.py#L86-L92 ; product_public_category.py#L26-L33 | sim | `public_categ_ids = fields.Many2many(string="Website Product Category", comodel_name='product.public.category'` | 17.0 | alta |

### API externa
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A19 | Conexão: `xmlrpc/2/common` oferece `version()` e `authenticate(db, username, password, {})`, que devolve o `uid`. As chamadas a modelos passam por `xmlrpc/2/object` com `execute_kw(db, uid, password, model, method, args_posicionais, kwargs)`. | DOC17/developer/reference/external_api.rst#L225-L238 , #L283 , #L312-L325 | sim | "The second endpoint is ``xmlrpc/2/object``. It is used to call methods of odoo models via the ``execute_kw`` RPC function." | 17.0 | alta |
| A20 | `search_read` aceita domínio, `fields` e `limit` (e também `offset`). No exemplo de resultado, Many2one vem como `[id, "nome"]` e campo vazio vem como `false`. | DOC17/developer/reference/external_api.rst#L797 , #L836-L850 | sim | `models.execute_kw(db, uid, password, 'res.partner', 'search_read', [[['is_company', '=', True]]], {'fields': ['name', 'country_id', 'comment'], 'limit': 5})` / `"comment": false, "country_id": [ 21, "Belgium" ]` | 17.0 | alta |
| A21 | `create` recebe `[{vals}]` e devolve o id. `write` recebe `[[ids], {vals}]`. One2many e Many2many usam um "protocolo de comandos". Pela RPC, o comando tem de ser a tripla literal: `0` create `(0,0,vals)`, `1` update, `2` delete, `3` unlink, `4` link `(4,id,0)`, `5` clear, `6` set `(6,0,ids)`. | DOC17/developer/reference/external_api.rst#L890 , #L935 , #L956 ; GH17/odoo/fields.py#L4101-L4131 | sim | "Via RPC, it is impossible nor to use the functions nor the command constant names. It is required to instead write the literal 3-elements tuple" | 17.0 | alta |
| A22 | `fields_get` lista os campos de um modelo, o que serve para conferir na instância se `description_ecommerce` etc. existem. | DOC17/developer/reference/external_api.rst#L702 | sim | `'fields_get', [], {'attributes': ['string', 'help', 'type']}` | 17.0 | alta |
| A23 | Chaves de API (desde a 14.0) substituem a senha nos scripts, e o login continua o mesmo. São geradas em Preferências/Meu Perfil → "Account Security" → "New API Key" e não servem para entrar na interface. | DOC17/developer/reference/external_api.rst#L92-L133 | sim | "The way to use API Keys in your scripts is to simply replace your **password** by the key. The login remains in-use." | 14.0+ | alta |
| A24 | JSON-RPC: a rota `/jsonrpc` (`type='json'`) despacha para os mesmos serviços (`common`, `object`). O tutorial oficial mostra o envelope `{"jsonrpc":"2.0","method":"call","params":{"service","method","args"}}` com `urllib`. | GH17/odoo/addons/base/controllers/rpc.py#L160-L163 ; DOC17/developer/howtos/web_services.rst#L90-L137 | sim | `@route('/jsonrpc', type='json', auth="none", save_session=False)` / "Examples can be easily adapted from XML-RPC to JSON-RPC." | 17.0 | alta |
| A25 | Um `context` passado nos kwargs do `execute_kw` (ex.: `{'context': {'lang': 'pt_BR'}}`) é separado dos demais argumentos e aplicado ao ambiente da chamada. Isso importa para os campos `translate=True` (nome e descrições). | GH17/odoo/api.py#L348-L355 | sim | `return kwargs.pop('context', None), args, kwargs` | 17.0 | média (mecanismo explícito no código; o efeito do `lang` na leitura/escrita não foi testado aqui) |
| A26 | Métodos com nome iniciado por `_` não podem ser chamados pela RPC. | GH17/odoo/service/model.py (função `get_public_method`, ~L42) | sim | `if name.startswith('_') or getattr(cla_method, '_api_private', False) ...` | 17.0 | alta |
| A27 | A resposta XML-RPC é serializada com `allow_none=False`, então o Odoo não envia `None`. Valores vazios chegam como `False` (ver A20). | GH17/odoo/addons/base/controllers/rpc.py#L123-L128 | sim | `xmlrpc.client.dumps((result,), methodresponse=1, allow_none=False)` | 17.0 | alta |
| A28 | Restrição comercial: "Access to data via the external API is only available on *Custom* Odoo pricing plans", e não nos planos *One App Free* nem *Standard*. A página não menciona a edição Community. | DOC17/developer/reference/external_api.rst#L15-L19 | sim | "Access to the external API is not available on *One App Free* or *Standard* plans." | 17.0 (repetido nos docs 19.0 e 20.0) | alta |
| A29 | Na Community self-hosted, a API está disponível: as rotas `/xmlrpc/2/<service>` e `/jsonrpc` ficam no módulo `base` do repositório `odoo/odoo` (Community, LGPL-3), com `auth="none"` e sem checagem de edição ou plano no código. | GH17/odoo/addons/base/controllers/rpc.py#L130-L163 ; GH17/addons/product/__manifest__.py#L75 | sim (código) | `@route("/xmlrpc/2/<service>", auth="none", methods=["POST"], csrf=False, save_session=False)` | 17.0 | média (dedução a partir do código; nenhuma declaração oficial explícita sobre a Community foi encontrada) |
| A30 | Módulos podem ser instalados na linha de comando com `-i/--init` (exige `-d`) ou pela API com `ir.module.module.button_immediate_install`. | GH17/odoo/tools/config.py#L112 ; GH17/odoo/addons/base/models/ir_module.py#L473-L480 | sim | `"-i", "--init", ... help="install one or more modules (comma-separated list ...), requires -d"` | 17.0 | alta |

### Manutenção da versão e da imagem Docker
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A31 | Política de suporte: o suporte padrão cobre 3 anos e só ele inclui atualizações de segurança. O suporte estendido é pago e só existe em Odoo.sh/on-premise. Tabela: 17.0 (lançada em nov/2023) teve fim do suporte padrão em **setembro de 2026**; 18.0 vai até set/2027 (planejado); 19.0 até set/2028; 20.0 até set/2029. | https://github.com/odoo/documentation/blob/20.0/content/administration/standard_extended_support.rst | sim | "Security updates are only provided during standard support." / `**Odoo 17.0** ... November 2023 ... September 2026` | doc 20.0 (atual) | alta |
| A32 | A imagem oficial `odoo` no Docker Hub (library) hoje publica só 20.0, 19.0 e 18.0. A tag `17.0` existe, mas o último push foi em 2026-09-09. O repositório `odoo/docker` não tem mais `17.0/Dockerfile` (HTTP 404), e `18.0/Dockerfile` usa a nightly `20261124`. | https://github.com/docker-library/official-images/blob/master/library/odoo ; https://hub.docker.com/v2/repositories/library/odoo/tags/17.0 ; https://github.com/odoo/docker/tree/master | sim | `Tags: 18.0-20261124, 18.0, 18` / tag 17.0: `last_updated 2026-09-09T18:12:20Z` | 2026-11-24 | alta |
| A33 | A partir da 19.0, XML-RPC e JSON-RPC (`/xmlrpc`, `/xmlrpc/2`, `/jsonrpc`) estão **deprecados**. O serviço `db` foi removido na 20, e `common`/`object` serão removidos na Odoo 22 (outono de 2028). O substituto é a "External JSON-2 API" (`/json/2/<model>/<method>`, `Authorization: bearer <API key>`), criada na 19.0. | https://github.com/odoo/documentation/blob/20.0/content/developer/reference/external_rpc_api.rst#L5-L15 ; https://github.com/odoo/documentation/blob/19.0/content/developer/reference/external_api.rst | sim | "Both the XML-RPC and JSON-RPC APIs ... are deprecated ... The common and object services are scheduled for removal in Odoo 22 (fall 2028)" | docs 19.0/20.0 | alta |
| A34 | Na 18.0, `detailed_type` deixa de existir: `type` passa a aceitar `consu` ("Goods"), `service` e `combo`, e o controle de estoque vira o booleano `is_storable` (módulo `stock`). `description_sale`, `website_description`, `description_ecommerce`, `attribute_line_ids` e `product_properties` continuam presentes. | https://github.com/odoo/odoo/blob/18.0/addons/product/models/product_template.py#L55-L72 ; .../18.0/addons/website_sale/models/product_template.py#L45-L52 ; .../18.0/addons/stock/models/product.py#L714 | sim | `selection=[('consu', "Goods"), ('service', "Service"), ('combo', "Combo")]` | 18.0 | alta |

## Conflitos e lacunas
- **Data de fim de suporte do 17.0:** a página atual (doc 20.0) diz "September 2026". Páginas mais antigas, que a busca retornou (doc 16.0, saas-17.x), traziam datas "planned" diferentes (setembro, outubro ou novembro de 2026). Prevalece a da doc 20.0, que é a mais recente e não traz mais o "(planned)". As versões antigas não foram abertas porque `www.odoo.com` estava inacessível.
- **API na Community:** não encontrei declaração oficial explícita. A nota "Custom plan" (A28) trata de planos pagos da Odoo S.A. e não cita a Community. A conclusão de A29 se baseia no código, por isso tem confiança média. Busquei "Odoo external API Community edition XML-RPC" e consultei o rst 17.0, 19.0 e 20.0.
- **`www.odoo.com` bloqueado nesta sessão** (DNS não resolveu). As páginas publicadas da documentação (incluindo a de External API) foram lidas pelos `.rst` do repositório oficial `odoo/documentation`, que é a fonte delas. Para conferir no site publicado, é preciso liberar `www.odoo.com` na rede da sessão.
- **Duas linhas do mesmo atributo no mesmo template:** não achei restrição SQL nem `constrains` que impeça isso em `product_template_attribute_line.py` ou `product_template.py` (17.0). Também não testei se a interface ou a geração de variantes quebram. Isso pesa para a "sujeira" de atributos contraditórios do seed. **Não verificado.**
- **Formato do campo `product_properties` (Properties) via RPC:** não pesquisado a fundo, ficou fora do escopo central.
- **`lang` na escrita de campos traduzíveis:** o mecanismo (A25) está no código, mas não confirmei em qual idioma a escrita grava quando o banco tem só `en_US` ou quando `pt_BR` está instalado. Requer teste na instância.
- **Nada foi executado contra um Odoo real**, como pedido. Os esboços abaixo não foram testados.

## Impacto no projeto (interpretação)
| Proposta | Arquivo | Baseada em | Observação |
|---|---|---|---|
| Fixar uma tag mantida da imagem: trocar `odoo:17.0` por `odoo:18.0` (suporte padrão até set/2027) ou, no mínimo, registrar em ADR que 17.0 está sem suporte e sem builds novos. | docker-compose.yml (+ ADR em docs/decisions/) | A31, A32 | Na 18 o código de produto/API deste relatório continua válido, exceto `detailed_type` (A34). XML-RPC segue funcionando até a 21 (A33). Decisão humana: o SPEC fala em "Odoo 17". |
| Instalar `website_sale` (que já traz `sale`) no banco do projeto, por exemplo com `command: -- -d <db> -i website_sale` no compose ou `button_immediate_install` no início do seed. | docker-compose.yml / scripts/seed_odoo.py (T02) | A14, A15, A30 | Sem `website_sale` não existem `description_ecommerce`, `website_description` nem `website_meta_*`. Sem `sale`, a aba "Sales" com `description_sale` fica oculta na UI. |
| T02 (seed): criar categorias com `product.category` (`parent_id` para hierarquia); atributos com `product.attribute` e valores com `product.attribute.value`, fazendo search-or-create, porque `(name, attribute_id)` é único. Para atributos **descritivos** (material, largura), usar 1 valor por linha ou `create_variant='no_variant'` para não multiplicar variantes. | scripts/seed_odoo.py | A7–A10 | O modo de variante não muda depois do uso (A8). Valores sujos como "50mm" e "5 cm" são nomes distintos, então podem coexistir. |
| T02: idempotência por SKU feita pelo script (`search_count` em `product.product` por `default_code` antes de criar), porque o Odoo não impõe SKU único. Não repetir `barcode` nos "quase duplicados", que tem checagem de unicidade. | scripts/seed_odoo.py | A5, A6 | A checagem de barcode está em `_check_barcode_uniqueness` (product_product.py#L237). |
| T03: decidir se `RawProduct.source_id` é o id do **template** ou da **variante**. Para template com várias variantes, `product.template.default_code` vem `False` e o SKU real está em cada `product.product`. Sugestão: ler `product.product` (com `product_tmpl_id`) ou restringir o seed a 1 variante por template. | src/erp_product_content_ai/extract.py (docstring), contracts.py via ADR se mudar | A5, A6 | O docstring atual de `fetch_products` diz "Read product.template records". |
| T03: mapeamento sugerido: `source_id`←`id`, `sku`←`default_code`, `name`←`name`, `category`←`categ_id[1]` (vem como "All / Saleable / X") ou `complete_name`, `price`←`list_price`, `active`←`active`, `existing_description`←`description_sale` (ou `description_ecommerce`, conforme o canal), `image_urls`←`/web/image/product.template/<id>/image_1920`. Converter `False`→`None`. Atributos: ler `attribute_line_ids` → `product.template.attribute.line` (`attribute_id`, `value_ids`), ou na variante `product_template_attribute_value_ids` → PTAV (`attribute_id`, `name`). | src/erp_product_content_ai/extract.py | A4, A5, A10–A13, A20, A27 | O filtro `only_missing_description` vira o domínio `[('description_sale','=',False)]`. Conferir com `fields_get` (A22). |
| T03: passar `{'context': {'lang': 'pt_BR'}}` nas leituras se o banco tiver pt_BR instalado. | extract.py | A1, A25 | Testar na instância. |
| T09 (publicação): mapeamento canal→campo sugerido. `site`: `long_description`→`description_ecommerce` (HTML; ou `website_description`, para o bloco inferior), `short_description`→`description_sale`, `meta_title`→`website_meta_title`, `meta_description`→`website_meta_description`, `keywords`→`website_meta_keywords` (texto separado por vírgula). Ler os valores atuais com `read` antes do `write` para preencher `PublishResult.before`. | src/erp_product_content_ai/publish.py | A1, A14, A16, A17, A21 | Cuidado: `description_sale` é **copiada para pedidos e faturas** (A1). Gravar texto de marketing longo ali tem efeito fora do site, o que pede decisão humana. Os canais `marketplace` e `email` não têm campo nativo no Odoo 17. |
| T09: usar chave de API (não senha) para o usuário que publica, e um usuário dedicado com permissões mínimas. | .env / docs | A23 | — |
| Planejar a troca da API: XML-RPC deprecado a partir da 19, removido na 22. Isolar a chamada RPC numa função única em `extract.py` e `publish.py` facilita migrar para `/json/2`. | extract.py, publish.py | A33 | Sem urgência para 17 ou 18. |

### Esboços de código (interpretação, derivados das fontes A19–A21; não executados)

Autenticação e leitura:
```python
import xmlrpc.client

url, db, user, key = "http://localhost:8069", "catalogo", "admin", "<api-key-ou-senha>"
common = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common")
print(common.version())
uid = common.authenticate(db, user, key, {})
models = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/object", allow_none=True)

produtos = models.execute_kw(
    db,
    uid,
    key,
    "product.template",
    "search_read",
    [[["sale_ok", "=", True], ["active", "=", True]]],
    {
        "fields": [
            "name",
            "default_code",
            "categ_id",
            "list_price",
            "active",
            "description_sale",
            "description_ecommerce",
            "attribute_line_ids",
            "product_variant_ids",
        ],
        "limit": 50,
        "context": {"lang": "pt_BR"},
    },
)
linhas = models.execute_kw(
    db,
    uid,
    key,
    "product.template.attribute.line",
    "read",
    [sum((p["attribute_line_ids"] for p in produtos), [])],
    {"fields": ["product_tmpl_id", "attribute_id", "value_ids"]},
)
```

Criação de produto com atributos (seed):
```python
def get_or_create(model, domain, vals):
    ids = models.execute_kw(db, uid, key, model, "search", [domain], {"limit": 1})
    return ids[0] if ids else models.execute_kw(db, uid, key, model, "create", [vals])


categ = get_or_create("product.category", [["name", "=", "Cozinha"]], {"name": "Cozinha"})
material = get_or_create(
    "product.attribute",
    [["name", "=", "Material"]],
    {"name": "Material", "create_variant": "no_variant"},
)
inox = get_or_create(
    "product.attribute.value",
    [["name", "=", "Inox"], ["attribute_id", "=", material]],
    {"name": "Inox", "attribute_id": material},
)

tmpl = models.execute_kw(
    db,
    uid,
    key,
    "product.template",
    "create",
    [
        {
            "name": "Panela 24 cm",
            "categ_id": categ,
            "list_price": 199.9,
            "default_code": "PAN-024",  # propaga para a variante única (A5)
            "description_sale": "Panela de inox 24 cm.",
            "attribute_line_ids": [
                (0, 0, {"attribute_id": material, "value_ids": [(6, 0, [inox])]})
            ],
        }
    ],
)
```

## Perguntas novas
- **R07 (sugestão):** como ler e escrever o campo `product_properties` (Properties por categoria) pela API do Odoo 17/18? Ele pode ser um lugar melhor que atributos de variante para especificações técnicas (largura, material) sem gerar variantes.
- **R08 (sugestão):** a "External JSON-2 API" (19.0+) está disponível na Community self-hosted, e qual o custo de migrar `extract.py` e `publish.py`? Isso só vale se o projeto subir para 19 ou mais.
- Decisão de projeto (não é pesquisa): manter Odoo 17 (sem suporte desde set/2026) ou migrar para 18. Merece um ADR.
