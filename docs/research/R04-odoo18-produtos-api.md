# R04 — Modelo de produtos e API externa do Odoo 18

- **Pergunta:** como produtos, variantes, categorias e atributos são modelados no Odoo 18 (`product.template`, `product.product`, `product.attribute`, `product.attribute.value`)? Como ler e escrever esses dados pela API externa (XML-RPC/JSON-RPC) e onde fica o campo de descrição de venda e de e-commerce?
- **Data da pesquisa:** 2026-11-24
- **Status:** aprovado (2026-11-25)
- **Substitui:** `R04-odoo17-produtos-api.md` (ADR 0003)

## Resumo
No 18 a modelagem de produto é a mesma do 17. O `product.template` guarda nome, categoria, preço, descrições e linhas de atributo, e cada combinação de atributos que gera variante vira um `product.product` (`_inherits`), que tem SKU e código de barras próprios. `description_sale` (Text, traduzível) existe com o módulo `product` e é copiada para pedido e fatura. `description_ecommerce` e `website_description` (HTML, traduzíveis) e `website_meta_*` (traduzíveis) só existem com `website_sale`. A API XML-RPC/JSON-RPC do 18 é a mesma do 17 (`/xmlrpc/2/common`, `/xmlrpc/2/object` com `execute_kw`, `/jsonrpc`), e a página do 18 não anuncia depreciação. A depreciação aparece a partir da documentação do 19, com remoção prevista para o Odoo 22 (outono de 2028).

Há 5 mudanças do 17 para o 18 que afetam o projeto:
1. `detailed_type` foi trocado por `type` (`consu`/`service`/`combo`) mais `is_storable`.
2. O par (nome, atributo) de `product.attribute.value` deixou de ser único no banco.
3. A página do produto na loja não mostra mais `description_sale`.
4. `description_ecommerce` passou a aparecer no formulário interno.
5. As chaves de API têm validade: no máximo 90 dias para usuário interno; só o administrador cria chave permanente.

Suporte padrão do 18: até setembro de 2027 (planejado). A imagem `odoo:18.0` é mantida (build noturno, Community).

Fontes: código no GitHub, branch `18.0` (HEAD `d001a3af56` em 2026-11-24), e páginas publicadas em `www.odoo.com/documentation/18.0` (agora acessível; o relatório do 17 só tinha os `.rst`).

## Achados
Abreviações: `GH18` = `https://github.com/odoo/odoo/blob/18.0`; `GH17` = `https://github.com/odoo/odoo/blob/17.0`; `DOC` = `https://www.odoo.com/documentation`. Todas as fontes foram acessadas em 2026-11-24. Todas são primárias (código ou documentação oficial da Odoo S.A., Docker Hub oficial).

### Modelo de dados (addons/product)
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A1 | `product.template` tem `name` (Char, obrigatório, traduzível), `description` (Html, traduzível, "nota interna"), `description_purchase` (Text, traduzível) e `description_sale` (Text, traduzível). O help de `description_sale` diz que ela é copiada para pedido de venda, entrega e fatura. | GH18/addons/product/models/product_template.py#L53-L62 | sim | `description_sale = fields.Text('Sales Description', translate=True, help="... This description will be copied to every Sales Order, Delivery Order and Customer Invoice/Credit Note")` | 18.0 | alta |
| A2 | Campo de tipo no 18: `type` com `consu` ("Goods"), `service` e `combo`, obrigatório, padrão `consu`. Não existe mais `detailed_type`. O tipo `combo` exige `combo_ids`. | GH18/addons/product/models/product_template.py#L63-L77 , #L489-L493 | sim | `selection=[('consu', "Goods"), ('service', "Service"), ('combo', "Combo")], required=True, default='consu'` | 18.0 | alta |
| A3 | Controle de estoque virou o booleano `is_storable` ("Track Inventory", padrão False), definido no módulo `stock`. | GH18/addons/stock/models/product.py#L714-L716 | sim | `is_storable = fields.Boolean('Track Inventory', ... default=False ...)` | 18.0 | alta |
| A4 | Outros campos do template: `categ_id` (Many2one `product.category`, obrigatório, com padrão), `list_price` (Float "Sales Price", padrão 1.0), `sale_ok` (padrão True), `active`, `uom_id`, `product_tag_ids`, `attribute_line_ids` (One2many para `product.template.attribute.line`) e `product_properties` (Properties definidas pela categoria). | GH18/addons/product/models/product_template.py#L88-L104 , #L121-L146 , #L181-L185 | sim | `categ_id = fields.Many2one('product.category', 'Product Category', ... required=True)` / `list_price = fields.Float('Sales Price', default=1.0` | 18.0 | alta |
| A5 | Dependências do `product`: `base`, `mail`, `uom`. Licença LGPL-3. | GH18/addons/product/__manifest__.py#L7 , #L82 | sim | `'depends': ['base', 'mail', 'uom'],` / `'license': 'LGPL-3'` | 18.0 | alta |
| A6 | `default_code` (SKU) e `barcode` do template são calculados a partir da variante. O valor escrito no template só passa para a variante quando há exatamente 1 variante; com várias, o template fica sem SKU. Ao criar um template com `default_code`, o `create` grava esse valor na variante recém-criada. A interface mostra só um aviso (onchange) quando o SKU se repete. | GH18/addons/product/models/product_template.py#L159-L162 , #L289-L300 , #L420-L437 , #L514-L528 | sim | "Propagate the value of the given field from the templates to their unique variant. Only if it's a single variant product." / `'message': _("The Internal Reference '%s' already exists.", ...)` | 18.0 | alta |
| A7 | `product.product`: `_inherits = {'product.template': 'product_tmpl_id'}`. Campos próprios: `default_code` (indexado, sem restrição de unicidade), `barcode` (único por empresa, via `_check_barcode_uniqueness`), `product_template_attribute_value_ids`, `lst_price` (= `list_price` + `price_extra`) e `image_variant_1920`. A combinação de valores é única por template entre as variantes ativas (índice `product_product_combination_unique`). | GH18/addons/product/models/product_product.py#L19 , #L39-L57 , #L98 , #L212 , #L249-L256 , #L301 | sim | `default_code = fields.Char('Internal Reference', index=True)` / `CREATE UNIQUE INDEX IF NOT EXISTS product_product_combination_unique ON %s (product_tmpl_id, combination_indices) WHERE active is true` | 18.0 | alta |
| A8 | As variantes são geradas no `create` do template, exceto com o contexto `create_product_product=False`, e são regeneradas no `write` quando `attribute_line_ids` muda. Atributos `no_variant` ficam de fora das combinações. Por isso a variante não aponta para os valores desses atributos. | GH18/addons/product/models/product_template.py#L517-L518 , #L534-L535 , #L726-L774 | sim | `lines_without_no_variants = tmpl_id.valid_product_template_attribute_line_ids._without_no_variant_attributes()` | 18.0 | alta |
| A9 | `product.attribute`: `name` (traduzível), `create_variant` (`always` = Instantly, padrão; `dynamic`; `no_variant` = Never; não muda depois de usado num produto) e `display_type` (radio/pills/select/color/multi). Restrição SQL: `multi` exige `no_variant`. | GH18/addons/product/models/product_attribute.py#L14-L50 | sim | "Note: this cannot be changed once the attribute is used on a product." / `CHECK(display_type != 'multi' OR create_variant = 'no_variant')` | 18.0 | alta |
| A10 | `product.attribute.value`: `name` (obrigatório, traduzível), `attribute_id` (obrigatório), `default_extra_price`, `is_custom`, `html_color`, `image` e `active`. **No 18 não há `_sql_constraints` com unicidade (name, attribute_id).** No 17 havia, e a restrição ainda existe em saas-17.2 mas não em saas-17.4. | GH18/addons/product/models/product_attribute_value.py#L19-L51 ; GH17/addons/product/models/product_attribute_value.py#L56 ; https://github.com/odoo/odoo/blob/saas-17.4/addons/product/models/product_attribute_value.py | sim | 17.0: `'unique (name, attribute_id)'`; 18.0: arquivo sem `_sql_constraints` nem `unique` | 18.0 | alta (ausência verificada por busca no arquivo; o commit que removeu não foi localizado) |
| A11 | `product.template.attribute.line`: `product_tmpl_id`, `attribute_id` e `value_ids` (M2M para `product.attribute.value`, com domínio no mesmo atributo). Uma linha ativa exige ao menos 1 valor, e cada valor precisa pertencer ao atributo da linha. | GH18/addons/product/models/product_template_attribute_line.py#L19-L75 | sim | "The attribute %(attribute)s must have at least one value for the product %(product)s." | 18.0 | alta |
| A12 | Cada par (linha, valor) gera um `product.template.attribute.value` (PTAV), único por `(attribute_line_id, product_attribute_value_id)` e com `price_extra`. A variante liga-se aos PTAVs pela relação `product_variant_combination`. | GH18/addons/product/models/product_template_attribute_value.py#L36 , #L57 , #L67-L68 | sim | `'unique(attribute_line_id, product_attribute_value_id)'` | 18.0 | alta |
| A13 | `product.category` é hierárquica (`parent_id`, `_parent_store`), com `_rec_name = 'complete_name'` ("Pai / Filho") e `product_properties_definition`. | GH18/addons/product/models/product_category.py#L13-L35 | sim | `category.complete_name = '%s / %s' % (category.parent_id.complete_name, category.name)` | 18.0 | alta |
| A14 | A imagem do produto continua em `image.mixin` (`image_1920`, base64 pela API), e a rota `/web/image/<model>/<id>/<field>` continua existindo. | GH18/odoo/addons/base/models/image_mixin.py#L13 ; GH18/addons/web/controllers/binary.py#L170 | sim | `image_1920 = fields.Image("Image", max_width=1920, max_height=1920)` | 18.0 | alta |
| A15 | Na interface, atributos e variantes só aparecem com o grupo `product.group_product_variant`, ligado pela configuração "Variants" (Vendas → Configuração → Configurações), que corresponde ao campo `group_product_variant` de `res.config.settings`. | GH18/addons/product/views/product_views.xml#L245 ; GH18/addons/product/models/res_config_settings.py#L10 ; DOC/18.0/applications/sales/sales/products_prices/products/variants.html | sim | "To use product variants, the Variants setting must be activated in the Odoo Sales app" | 18.0 | alta |

### Descrições de venda, e-commerce e SEO
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A16 | No formulário, `description` fica em "Internal Notes". `description_sale` fica na aba "Sales", no grupo "Quotation Description" (placeholder: "This note is added to sales orders and invoices"). O módulo `product` esconde essa aba, e o `sale` a mostra. | GH18/addons/product/views/product_views.xml#L166-L180 ; GH18/addons/sale/views/product_views.xml#L9-L11 | sim | `<page string="Sales" name="sales" invisible="1 or not sale_ok">` / sale: `<attribute name="invisible" remove="1" separator="or"/>` | 18.0 | alta |
| A17 | Pedido: a descrição padrão da linha é `display_name` + "\n" + `description_sale` (+ atributos sem variante e atributos personalizados). Fatura: no diário de venda, a linha usa `display_name` + `description_sale`, no idioma do parceiro. | GH18/addons/product/models/product_product.py#L845-L854 ; GH18/addons/sale/models/sale_order_line.py#L394-L408 ; GH18/addons/account/models/account_move_line.py#L505-L521 | sim | `if product.description_sale: values.append(product.description_sale)` / `product = line.product_id.with_context(lang=line.move_id.partner_id.lang)` | 18.0 | alta |
| A18 | `website_sale` adiciona ao `product.template` `website_description` ("Description for the website") e `description_ecommerce` ("eCommerce Description"), ambos `Html` com `translate=html_translate` e `sanitize_overridable=True`. No `write`, um `description_ecommerce` com HTML vazio é gravado como `''`. | GH18/addons/website_sale/models/product_template.py#L45-L58 , #L181-L189 | sim | `description_ecommerce = fields.Html(string="eCommerce Description", translate=html_translate, sanitize_overridable=True, ...)` | 18.0 | alta |
| A19 | `website_sale` depende de `website`, `sale`, `website_payment`, `website_mail`, `portal_rating`, `digest` e `delivery`, e é LGPL-3. No 18, `delivery` depende só de `sale`, então instalar `website_sale` não instala `stock`. | GH18/addons/website_sale/__manifest__.py#L10-L12 , #L173 ; GH18/addons/delivery/__manifest__.py#L14 | sim | `'depends': ['website', 'sale', 'website_payment', 'website_mail', 'portal_rating', 'digest', 'delivery']` / delivery: `'depends': ['sale'],` | 18.0 | alta |
| A20 | Página do produto na loja (18.0): `description_ecommerce` fica logo abaixo do nome, e `website_description` fica no bloco `product_full_description`, no fim da página. **`description_sale` não aparece na página do produto.** Na loja ela só aparece na listagem com a opção "Product Description" (template `products_description`, `active="False"`, ou seja, desligado por padrão), no carrinho (linhas seguintes da descrição da linha do pedido) e nos produtos sugeridos do carrinho. | GH18/addons/website_sale/views/templates.xml#L245-L252 , #L1338-L1339 , #L1452 , #L1897-L1905 , #L2169 | sim | `<template id="products_description" inherit_id="website_sale.products_item" active="False" name="Product Description">` / `<div t-field="product.description_ecommerce" class="oe_structure" .../>` | 18.0 | alta |
| A21 | No backend do 18, `website_sale` acrescenta à aba "Sales" o grupo "Ecommerce Description" com `description_ecommerce`. No 17, esse campo não aparecia nas views de produto do `website_sale`. | GH18/addons/website_sale/views/product_views.xml#L187-L197 ; GH17/addons/website_sale/views/product_views.xml (busca por `description_ecommerce`: 0 ocorrências) | sim | `<group string="Ecommerce Description" name="ecom_description"> <field ... name="description_ecommerce"` | 18.0 | alta |
| A22 | Com `website_sale`, o template herda `website.seo.metadata`, que traz `website_meta_title` (Char), `website_meta_description` (Text), `website_meta_keywords` (Char) e `seo_name`, **todos traduzíveis**, além de `website_meta_og_img` (não traduzível). Sem meta description, a página usa `description_sale` como meta description e og/twitter description, e `name` como og:title. | GH18/addons/website_sale/models/product_template.py#L16-L22 , #L693-L699 ; GH18/addons/website/models/mixins.py#L25-L29 , #L86-L91 | sim | `website_meta_description = fields.Text("Website meta description", translate=True, prefetch="website_meta")` / `res['default_meta_description'] = self.description_sale` | 18.0 | alta |
| A23 | Publicação: `is_published` (padrão False) e `website_published`. A categoria da loja é `public_categ_ids` → `product.public.category`, um modelo separado de `categ_id`, hierárquico e com `name` traduzível. | GH18/addons/website/models/mixins.py#L183-L194 ; GH18/addons/website_sale/models/product_template.py#L89-L95 ; GH18/addons/website_sale/models/product_public_category.py#L8-L30 | sim | `def _default_is_published(self): return False` | 18.0 | alta |
| A24 | Escrita em campo traduzível: no `create`, o valor vai para `en_US` e para o idioma do contexto. No `write` com `lang` ≠ `en_US`, só esse idioma muda, a menos que `en_US` esteja inativo; nesse caso `en_US` também recebe o valor. Nos campos HTML (`html_translate`), o `write` reconstrói as traduções termo a termo. | GH18/odoo/fields.py#L1847-L1852 , #L1995-L2018 , #L2028-L2084 | sim | `return PsycopgJson({'en_US': value, record.env.lang or 'en_US': value})` / "if 'en_US' is not active, we always write en_US to make sure value_en is meaningful" | 18.0 | média (mecanismo lido no código; efeito não testado em instância) |

### API externa no 18
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A25 | `xmlrpc/2/common` oferece `version()` e `authenticate(db, username, password, {})`, que devolve o `uid`. `xmlrpc/2/object` oferece `execute_kw(db, uid, password, model, method, args, kwargs)`. | DOC/18.0/developer/reference/external_api.html (seções "Logging in" e "Calling methods") | sim | "The second endpoint is xmlrpc/2/object. It is used to call methods of odoo models via the execute_kw RPC function." | 18.0 | alta |
| A26 | Exemplos oficiais do 18: `search_read` com domínio, `fields` e `limit`; `create` com `[{vals}]`, que devolve o id; `write` com `[[ids], {vals}]`; `fields_get` com `attributes`. One2many e Many2many usam o "command protocol". | DOC/18.0/developer/reference/external_api.html (seções "Search and read", "Create records", "Update records", "List record fields") | sim | `models.execute_kw(db, uid, password, 'res.partner', 'search_read', [[['is_company', '=', True]]], {'fields': ['name', 'country_id', 'comment'], 'limit': 5})` | 18.0 | alta |
| A27 | Pela RPC, os comandos x2many precisam ser tuplas literais: `(0,0,vals)` cria, `(1,id,vals)` atualiza, `(2,id,0)` apaga, `(3,id,0)` desvincula, `(4,id,0)` vincula, `(5,0,0)` limpa e `(6,0,ids)` substitui. | GH18/odoo/fields.py#L4297-L4326 | sim | "Via RPC, it is impossible nor to use the functions nor the command constant names. It is required to instead write the literal 3-elements tuple" | 18.0 | alta |
| A28 | Rotas no 18: `/xmlrpc/<service>` (histórica), `/xmlrpc/2/<service>` e `/jsonrpc` (`type='json'`), todas com `auth="none"`, no módulo `base` (Community). A resposta XML-RPC usa `OdooMarshaller(allow_none=False)`, então vazios chegam como `False`. Binários chegam como string base64, e datas como string. | GH18/odoo/addons/base/controllers/rpc.py#L71-L114 , #L142-L177 | sim | `@route("/xmlrpc/2/<service>", auth="none", methods=["POST"], csrf=False, save_session=False)` / `OdooMarshaller(allow_none=False).dumps(params)` | 18.0 | alta |
| A29 | JSON-RPC: o tutorial do 18 usa o envelope `{"jsonrpc":"2.0","method":"call","params":{"service","method","args"}}` em `/jsonrpc`, com `common.login` e `object.execute`, e diz que os exemplos de XML-RPC se adaptam. | DOC/18.0/developer/howtos/web_services.html ("JSON-RPC Library") | sim | "Examples can be easily adapted from XML-RPC to JSON-RPC." | 18.0 | alta |
| A30 | O `context` passado nos kwargs (ex.: `{'context': {'lang': 'pt_BR'}}`) é retirado dos kwargs e aplicado aos registros antes da chamada. Métodos com `_` no início, marcados `_api_private` ou listados em `_UNSAFE_ATTRIBUTES` não podem ser chamados pela RPC. | GH18/odoo/api.py#L528-L531 ; GH18/odoo/service/model.py#L29-L44 , #L81-L82 | sim | `context = kwargs.pop('context', None) or {}` / `recs = recs.with_context(context)` / `if name.startswith('_') or getattr(cla_method, '_api_private', False) or name in _UNSAFE_ATTRIBUTES` | 18.0 | alta |
| A31 | Chaves de API (desde a 14.0): no script, a chave entra no lugar da senha e o login continua o mesmo. São criadas em Preferências → "Account Security" → "New API Key" e não servem para entrar pela interface. | DOC/18.0/developer/reference/external_api.html ("API Keys") | sim | "The way to use API Keys in your scripts is to simply replace your password by the key. The login remains in-use." | 18.0 | alta |
| A32 | **Validade da chave no 18:** a chave tem `expiration_date`. Usuário não administrador precisa informar uma data de expiração, limitada ao maior `api_key_duration` dos seus grupos (1 dia se nenhum grupo definir). O grupo "Internal User" vem com 90 dias. Só o administrador do sistema (`is_system`) cria "Persistent Key". Chaves vencidas são apagadas pelo autovacuum. No 17 esse campo não existia. | GH18/odoo/addons/base/models/res_users.py#L195-L200 , #L2356 , #L2419-L2429 , #L2459-L2467 , #L2469-L2495 ; GH18/odoo/addons/base/security/base_groups.xml#L25-L28 ; GH17/odoo/addons/base/models/res_users.py (sem `expiration_date`/`api_key_duration`) | sim | "The API key must have an expiration date" / `<field name="api_key_duration">90.0</field>` / `persistent_duration = ('0', 'Persistent Key')` | 18.0 | alta (código). A página "API Keys" da doc 18 não menciona a validade. |
| A33 | Restrição comercial na doc 18: a API externa só está disponível nos planos *Custom*, e não nos planos *One App Free* nem *Standard*. A página não fala da Community. | DOC/18.0/developer/reference/external_api.html | sim | "Access to data via the external API is only available on Custom Odoo pricing plans. Access to the external API is not available on One App Free or Standard plans." | 18.0 | alta |
| A34 | A página External API do 18 **não** tem aviso de depreciação, nem `/json/2`. A partir da doc 19 ("External RPC API"), XML-RPC e JSON-RPC (`/xmlrpc`, `/xmlrpc/2`, `/jsonrpc`) aparecem como "Deprecated since version 19.0", com remoção prevista para o Odoo 22 (outono de 2028) e Online 21.1. Na doc 20, o serviço `db` aparece como removido no Odoo 20, e `common`/`object` continuam previstos para remoção no 22. O substituto é a "External JSON-2 API" (`/json/2/<model>/<method>`, `Authorization: bearer <API key>`). | DOC/18.0/developer/reference/external_api.html ; DOC/19.0/developer/reference/external_rpc_api.html ; DOC/20.0/developer/reference/external_rpc_api.html ; DOC/19.0/developer/reference/external_api.html | sim | 19.0: "Deprecated since version 19.0. Both the XML-RPC and JSON-RPC APIs at endpoints /xmlrpc, /xmlrpc/2 and /jsonrpc are scheduled for removal in Odoo 22 (fall 2028)" / 20.0: "The db service was removed in Odoo 20 (fall 2026)" | docs 18/19/20 | alta |
| A35 | Instalação de módulos: `-i/--init` na linha de comando (exige `-d`) ou `ir.module.module.button_immediate_install` (método público). | GH18/odoo/tools/config.py#L111 ; GH18/odoo/addons/base/models/ir_module.py#L484 | sim | `"-i", "--init", ... help="install one or more modules (...), requires -d"` | 18.0 | alta |

### Edição Community, suporte e imagem Docker
| # | Afirmação | Fonte (URL) | Primária? | Trecho citado | Vigência / data | Confiança |
|---|---|---|---|---|---|---|
| A36 | `product`, `sale`, `website` e `website_sale` ficam no repositório Community `odoo/odoo`, todos com licença LGPL-3. As rotas RPC ficam em `odoo/addons/base`. | GH18/addons/{product,sale,website,website_sale}/__manifest__.py (campo `license`) ; A28 | sim | `'license': 'LGPL-3'` | 18.0 | alta |
| A37 | API na Community self-hosted: o código não verifica edição nem plano (rotas `auth="none"`, autenticação por usuário e senha ou chave). A nota sobre planos *Custom* (A33) trata dos planos pagos da Odoo S.A. Não há declaração oficial explícita sobre a Community. | A28, A33 | sim (código) | — | 18.0 | média (dedução) |
| A38 | Política de suporte (página atual, igual nas docs 18.0 e 20.0): suporte padrão de 3 anos, e atualizações de segurança só durante esse período. Odoo 18.0: lançada em **outubro de 2024**, com fim do suporte padrão em **setembro de 2027 (planned)**. 17.0: setembro de 2026. 19.0: setembro de 2028 (planned). | DOC/18.0/administration/standard_extended_support.html ; DOC/20.0/administration/standard_extended_support.html | sim | "Security updates are only provided during standard support." / tabela: "Odoo 18.0 … October 2024 … September 2027 (planned)" | 2026-11-24 | alta |
| A39 | A imagem oficial `odoo` (library) lista `Tags: 18.0-20261124, 18.0, 18` (amd64, arm64v8, ppc64le), mantida pela Odoo S.A. No Docker Hub, a tag `18.0` teve o último push em 2026-11-20. O `18.0/Dockerfile` do repositório `odoo/docker` usa `ubuntu:noble` e instala o `.deb` noturno `odoo_18.0.20261124` de `nightly.odoo.com`. | https://github.com/docker-library/official-images/blob/master/library/odoo ; https://hub.docker.com/v2/repositories/library/odoo/tags/18.0 ; https://github.com/odoo/docker/blob/master/18.0/Dockerfile#L1 , #L75-L78 | sim | `Tags: 18.0-20261124, 18.0, 18` / `last_updated 2026-11-20T06:12:21Z` / `ARG ODOO_RELEASE=20261124` | 2026-11-24 | alta |
| A40 | A imagem é Community: "there is no official Odoo Enterprise Docker image". A configuração padrão usa `addons_path = /mnt/extra-addons` e `data_dir = /var/lib/odoo`. O `entrypoint.sh` lê `HOST`, `USER` e `PASSWORD` (ou `POSTGRES_*`) e repassa argumentos extras ao `odoo`, como `-- -d <db> -i <módulos>`. | https://github.com/docker-library/docs/blob/master/odoo/content.md#L71-L82 ; https://github.com/odoo/docker/blob/master/18.0/odoo.conf ; https://github.com/odoo/docker/blob/master/18.0/entrypoint.sh#L11-L44 | sim | "Altough there is no official Odoo Enterprise Docker image, the Enterprise modules can be mounted" | 2026-11-24 | alta |

## Diferenças em relação ao 17
Comparação item a item com `R04-odoo17-produtos-api.md`. "=" quer dizer que o achado do 17 foi reconferido no código ou na doc do 18 e continua igual.

| Item | Odoo 17 (relatório antigo) | Odoo 18 (este relatório) | Afeta | Achados |
|---|---|---|---|---|
| Tipo de produto | `detailed_type` (`consu`, `service`; `stock` acrescenta `product`) | `type` (`consu` "Goods", `service`, `combo`) + `is_storable` (só com `stock`) | T02 (não enviar `detailed_type`; `type='consu'`), T03 (não ler `detailed_type`) | A2, A3 |
| Unicidade de valor de atributo | `unique (name, attribute_id)` no banco | **Sem restrição**. Dá para criar "Inox" duas vezes no mesmo atributo. | T02 (o search-or-create passa a ser obrigatório para não duplicar valores; duplicata acidental vira "sujeira" fora do manifesto), T03/T04 (o mesmo texto pode ter ids diferentes) | A10 |
| `description_sale` na página da loja | Aparecia sob o nome ("short description that will also appear on documents") | **Não aparece** na página do produto. Só aparece na listagem (opção desligada por padrão), no carrinho e nos sugeridos. A meta description padrão continua sendo ela. | T09 (o texto curto do canal `site` não tem mais lugar visível na página; ver Impacto) | A20, A22 |
| `description_ecommerce` no backend | Só editável na página do site | Aparece no formulário, aba "Sales" → "Ecommerce Description" | T02 (revisão humana no backend fica mais fácil), T09 (o revisor vê o resultado no formulário) | A21 |
| Chaves de API | Sem validade | Têm validade. Usuário interno: máximo de 90 dias por padrão. Só o admin cria chave permanente. Chave vencida é apagada. | T02/T03/T09 (documentar a renovação; usuário dedicado precisa de chave com data ou de ajuste em `api_key_duration`) | A32 |
| `website_sale` instala `stock`? | Não verificado no 17 | Não: `delivery` depende só de `sale` | T02 (não usar `is_storable` sem instalar `stock`) | A19 |
| Depreciação da RPC | Doc 17 sem aviso; aviso a partir da 19 | = (doc 18 sem aviso; remoção prevista no 22) | T03/T09: XML-RPC é seguro no 18 | A34 |
| Endpoints, `execute_kw`, `search_read`/`create`/`write`, comandos x2many, `context`, `False` no lugar de `None` | Conforme A19–A27 (17) | = (no 18 o marshaller é `OdooMarshaller`, ainda com `allow_none=False`) | — | A25–A30 |
| Plano *Custom* na doc | Sim | = | — | A33 |
| `product.template`/`product.product`/PTAL/PTAV/categoria/`_inherits`/SKU propagado só com 1 variante | Conforme A1–A12 (17) | = | — | A1, A4, A6–A13 |
| `description_sale`, `website_description`, `description_ecommerce`, `website_meta_*`: módulo e tradução | `product` / `website_sale`; traduzíveis | = (os campos SEO são traduzíveis; `website_meta_og_img` não é) | — | A1, A18, A22 |
| Copia de `description_sale` para pedido e fatura | Pelo help do campo | = e confirmado no código de `sale` e `account` (fatura no idioma do parceiro) | T09 | A17 |
| Imagem Docker | `odoo:17.0` sem build desde 2026-09-09 | `odoo:18.0` com build noturno (push de 2026-11-20; 18.0-20261124 listado) | compose OK | A39 |
| Fim do suporte padrão | 17: set/2026 | 18: set/2027 (planned) | ADR 0003 | A38 |
| Atributos `no_variant` na variante | Relatório antigo sugeria ler `product_template_attribute_value_ids` da variante como alternativa | **Correção (vale também para o 17):** atributos `no_variant` não entram na combinação da variante. Para ter todos os atributos, ler `attribute_line_ids` do template. | T03 | A8 |

## Conflitos e lacunas
- **Remoção da unicidade de `product.attribute.value`:** o código mostra que a restrição saiu entre saas-17.2 e saas-17.4. Não achei o commit nem a justificativa, porque a API do GitHub não está liberada nesta sessão (`gh api` deu 403). Também não sei se há checagem equivalente em Python em outro lugar. Busquei `unique`, `_sql_constraints` e `constrains` em `product_attribute_value.py` e não achei. Não testado em instância.
- **Duas linhas do mesmo atributo no mesmo template:** nenhum `constrains` relevante em `product_template.py` nem em `product_template_attribute_line.py` (18.0). Não testado, mesma lacuna do relatório do 17.
- **Validade da chave de API:** está no código (A32), mas a página "API Keys" da doc 18 não fala disso. As duas fontes não se contradizem; a doc só está incompleta. Prevalece o código.
- **API na Community:** continua sem declaração oficial explícita (A37). Consultei as páginas External API 18/19/20 e o código.
- **Datas do Docker Hub e da official-images:** a official-images já lista `18.0-20261124`, mas o último push da tag `18.0` no Hub é de 2026-11-20. Provavelmente o build de 24/11 ainda não tinha sido publicado no momento da consulta. Não há conflito de fundo: a imagem é mantida.
- **Efeito de `lang` na escrita de HTML traduzível (A24):** o código foi lido, mas não testei se gravar `description_ecommerce` com `lang=pt_BR` mantém ou altera a versão `en_US` num banco com os dois idiomas.
- **Formato de `product_properties` via RPC:** não pesquisado (fora do cartão).
- **Nada foi executado contra um Odoo 18 real.** Os esboços abaixo não foram testados.

## Impacto no projeto (interpretação)
| Proposta | Arquivo | Baseada em | Observação |
|---|---|---|---|
| Instalar `website_sale` no banco: `command: -- -d <db> -i website_sale` no serviço `odoo` ou `button_immediate_install` no início do seed. `stock` não é necessário. | docker-compose.yml ou scripts/seed_odoo.py (T02) | A19, A35, A40 | Sem `website_sale` não existem `description_ecommerce`, `website_description` nem `website_meta_*`. |
| T02: ligar "Variants" (`res.config.settings` com `group_product_variant=True` + `execute`) para o revisor humano ver atributos no formulário. | scripts/seed_odoo.py | A15 | Sem isso, a aba de atributos fica oculta na interface, mas a API funciona do mesmo jeito. |
| T02: não usar `detailed_type`. Usar `type='consu'` (padrão) e não enviar `is_storable` sem `stock`. | scripts/seed_odoo.py | A2, A3, A19 | Campo inexistente na escrita gera erro na RPC. |
| T02: fazer search-or-create em `product.attribute.value` por `(name, attribute_id)`, porque o banco do 18 não impede duplicatas. Registrar no manifesto só as sujeiras intencionais. As unidades misturadas ("50mm", "5 cm", "0,05m") continuam sendo valores distintos. | scripts/seed_odoo.py, data/seed_manifest.json | A10 | No 17, a duplicata gerava erro; no 18, vira sujeira silenciosa. |
| T02: atributos descritivos (material, largura, voltagem) com `create_variant='no_variant'`, para não multiplicar variantes. Usar `always` só quando houver variante real (cor, tamanho). Em templates com várias variantes, gravar `default_code` em cada `product.product` depois do `create`. | scripts/seed_odoo.py | A6–A9, A11 | Idempotência por SKU feita pelo script (`search_count` em `product.product`), porque `default_code` não é único. Não repetir `barcode` nos quase duplicados (A7). |
| T03: ler atributos de `attribute_line_ids` do template (→ `product.template.attribute.line`: `attribute_id`, `value_ids`) e não dos PTAVs da variante, que omitem os atributos `no_variant`. | src/erp_product_content_ai/extract.py | A8, A11, A12 | Corrige a sugestão alternativa do relatório do 17. |
| T03: mapeamento: `source_id`←`id` do template, `sku`←`default_code` (cair para as variantes quando vier `False`), `name`, `category`←`categ_id[1]` ("All / X"), `price`←`list_price`, `active`, `existing_description`←`description_sale` (canal `site`: considerar também `description_ecommerce`), `image_urls`←`/web/image/product.template/<id>/image_1920`. Converter `False`→`None`. Filtro `only_missing_description` → `[('description_sale','=',False)]`. | extract.py | A4, A6, A14, A28 | Igual ao 17, exceto pela leitura dos atributos. Conferir com `fields_get` (A26). |
| T09: mapeamento do canal `site` no 18: `long_description`→`description_ecommerce` (aparece sob o nome na página e no backend); `meta_title`→`website_meta_title`; `meta_description`→`website_meta_description`; `keywords`→`website_meta_keywords` (texto separado por vírgula). `website_description` fica livre para conteúdo extra no rodapé da página. | src/erp_product_content_ai/publish.py | A18, A20–A22 | Ler os valores antes do `write` para preencher `PublishResult.before`. |
| T09: **não gravar `short_description` em `description_sale` por padrão.** No 18 ela não aparece na página do produto (A20), mas vai para pedido, entrega e fatura (A1, A17) e serve de meta description padrão (A22). Escrever ali exige decisão humana. Alternativa: ignorar `short_description` no canal `site`, ou ligar a opção "Product Description" da listagem se quiserem usá-la na loja. | publish.py + decisão humana | A1, A17, A20, A22 | No 17, ela aparecia na página; no 18, não. |
| T09: usar um usuário dedicado com permissões mínimas e chave de API. Como usuário interno, a chave vale no máximo 90 dias. Opções: renovar a chave periodicamente, ajustar `api_key_duration` do grupo ou gerar a chave como admin (permanente, menos seguro). Documentar no `.env.example`/README. | .env / docs | A31, A32 | Mudança nova do 18. Sem isso, o script começa a dar erro de autenticação quando a chave vence. |
| T03/T09: passar `{'context': {'lang': 'pt_BR'}}` em leitura e escrita se pt_BR estiver instalado. Para evitar divergência entre `en_US` e `pt_BR`, avaliar deixar o banco só com pt_BR (com `en_US` inativo, a escrita em pt_BR também grava `en_US`). | extract.py, publish.py, seed | A24, A30 | Testar na instância antes do primeiro `--no-dry-run`. |
| Isolar a chamada RPC numa função única em extract/publish. | extract.py, publish.py | A34 | Sem urgência no 18. Prepara a migração para `/json/2` se o projeto subir para 19+. |

### Esboços de código (interpretação, derivados de A6–A12, A25–A28; não executados)

Autenticação e leitura:
```python
import xmlrpc.client

url, db, user, key = "http://localhost:8069", "catalogo", "admin", "<api-key>"
common = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/common")
uid = common.authenticate(db, user, key, {})
models = xmlrpc.client.ServerProxy(f"{url}/xmlrpc/2/object", allow_none=True)
ctx = {"lang": "pt_BR"}

tmpls = models.execute_kw(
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
            "type",
            "description_sale",
            "description_ecommerce",
            "website_meta_title",
            "website_meta_description",
            "attribute_line_ids",
            "product_variant_ids",
        ],
        "limit": 50,
        "context": ctx,
    },
)
linhas = models.execute_kw(
    db,
    uid,
    key,
    "product.template.attribute.line",
    "read",
    [[l for t in tmpls for l in t["attribute_line_ids"]]],
    {"fields": ["product_tmpl_id", "attribute_id", "value_ids"], "context": ctx},
)
# value_ids -> ler product.attribute.value (name) para montar RawProduct.attributes
```

Seed com atributo descritivo (`no_variant`) e atributo de variante (`always`):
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
cor = get_or_create(
    "product.attribute", [["name", "=", "Cor"]], {"name": "Cor", "create_variant": "always"}
)
inox = get_or_create(
    "product.attribute.value",
    [["name", "=", "Inox"], ["attribute_id", "=", material]],
    {"name": "Inox", "attribute_id": material},
)  # 18: sem unicidade no banco
pretas = [
    get_or_create(
        "product.attribute.value",
        [["name", "=", n], ["attribute_id", "=", cor]],
        {"name": n, "attribute_id": cor},
    )
    for n in ("Preto", "Vermelho")
]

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
            "type": "consu",
            "description_sale": "Panela de inox 24 cm.",
            "attribute_line_ids": [
                (0, 0, {"attribute_id": material, "value_ids": [(6, 0, [inox])]}),
                (0, 0, {"attribute_id": cor, "value_ids": [(6, 0, pretas)]}),
            ],
        }
    ],
    {"context": {"lang": "pt_BR"}},
)
# 2 variantes (Preto, Vermelho): gravar o SKU em cada uma
variantes = models.execute_kw(
    db,
    uid,
    key,
    "product.product",
    "search_read",
    [[["product_tmpl_id", "=", tmpl]]],
    {"fields": ["product_template_attribute_value_ids"]},
)
for i, v in enumerate(variantes):
    models.execute_kw(
        db, uid, key, "product.product", "write", [[v["id"]], {"default_code": f"PAN-024-{i + 1}"}]
    )
```

## Perguntas novas
- **R07 (mantida do relatório do 17):** ler e escrever `product_properties` (Properties por categoria) pela API do 18. Pode ser um lugar melhor que atributos `no_variant` para a ficha técnica.
- **R08 (mantida):** a "External JSON-2 API" na Community 19+ e o custo de migração, só se o projeto subir de versão.
- Decisão de projeto (não é pesquisa): qual campo recebe o `short_description` do canal `site` no 18, já que `description_sale` saiu da página do produto e continua indo para documentos fiscais.
