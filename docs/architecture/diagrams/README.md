# Diagramas UML

| Diagrama | Arquivo | O que mostra |
|---|---|---|
| Casos de uso | [casos-de-uso.md](casos-de-uso.md) | Quem usa o sistema e para quê: 3 atores humanos, 2 sistemas externos e 14 casos de uso. |
| Classes: modelo de domínio | [classes.md §1](classes.md#1-modelo-de-domínio-por-contexto-domain) | Os contextos do domínio (`shared`, `catalog`, `content`, `publishing`), o agregado `ContentItem` e seus estados. |
| Classes: camadas e componentes | [classes.md §2](classes.md#2-camadas-e-componentes) | As camadas (ADR 0009), as portas, os adaptadores, o `AppBuilder` e o que já está implementado. |
| Classes: configuração e regras | [classes.md §3](classes.md#3-configuração-e-regras-domainrulespy) | As regras do domínio que vêm de `config/*.yaml`. |

## Como foram feitos

- **Classes:** Mermaid, desenhado pelo próprio GitHub. Os `classes-*.png` são cópias renderizadas localmente com Mermaid 11.4.1, para usar fora do GitHub.
- **Casos de uso:** SVG feito à mão na notação UML, porque o Mermaid não tem diagrama de casos de uso.

Ao mudar `domain/`, as portas, as camadas ou o formato de `config/`, atualize `classes.md` (e as imagens) no mesmo commit. Os nomes seguem o [glossário](../../glossario.md).
