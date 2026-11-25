# Diagramas UML

| Diagrama | Arquivo | O que mostra |
|---|---|---|
| Casos de uso | [casos-de-uso.md](casos-de-uso.md) | Quem usa o sistema e para quê: 3 atores humanos, 2 sistemas externos e 14 casos de uso. |
| Classes: modelo de dados | [classes.md §1](classes.md#1-modelo-de-dados-contractspy) | Os contratos que as etapas trocam entre si. |
| Classes: componentes | [classes.md §2](classes.md#2-componentes-do-pipeline) | Os módulos do pipeline, suas dependências e o que já está implementado. |
| Classes: configuração | [classes.md §3](classes.md#3-configuração-configpy) | Os modelos que leem `config/`. |

## Como foram feitos

- **Classes:** Mermaid, desenhado pelo próprio GitHub. Os `classes-*.png` são cópias renderizadas localmente com Mermaid 11.4.1, para usar fora do GitHub.
- **Casos de uso:** SVG feito à mão na notação UML, porque o Mermaid não tem diagrama de casos de uso.

Ao mudar `contracts.py`, `config.py` ou os módulos, atualize `classes.md` no mesmo commit.
