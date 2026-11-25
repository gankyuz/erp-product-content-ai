# ADR 0005 — Interface da fila de revisão: FastAPI + HTMX

- **Status:** aceito
- **Data:** 2026-11-25
- **Substitui:** a escolha de Streamlit no esqueleto (T01)
- **Caminhos:** atualizados pelo ADR 0007 (fila em `review/web/`, armazenamento em `review/storage.py`)

## Contexto
A fila de revisão (T08) é usada em sequência rápida: ler atributos, ler o texto, aprovar, editar ou rejeitar, passar para o próximo. O tempo de revisão por item é uma métrica do projeto (SPEC §6).

O Streamlit reexecuta o script inteiro a cada interação. Numa tela de formulário usada dezenas de vezes seguidas, isso deixa a experiência lenta e infla o tempo de revisão medido.

## Opções consideradas

| Opção | Prós | Contras |
|---|---|---|
| Streamlit | Rápido de começar, Python puro | Reexecuta tudo a cada clique; controle limitado de layout e atalhos |
| **FastAPI + HTMX** | HTML gerado no servidor; o HTMX troca só o trecho que mudou; reaproveita os contratos Pydantic; base para uma API futura; FastAPI é muito pedido no mercado | Exige escrever templates HTML (Jinja2) |
| NiceGUI | Python puro, sem reexecução | Menos conhecido no mercado; menos controle sobre o HTML |
| Gradio | Bom para demos de IA | Fraco para fila com formulário e edição |
| React/Next.js + API | Máxima flexibilidade | Dobra o trabalho; front-end não é o foco do projeto |

## Decisão
**FastAPI + Jinja2 + HTMX**, servidos pelo `uvicorn`.

- Uma página por item: atributos de origem à esquerda, texto gerado à direita, motivos de roteamento e achados de validação no topo.
- Atalhos de teclado: `A` aprova, `E` edita, `R` rejeita (com motivo obrigatório), `J`/`K` navegam.
- Ao decidir, o HTMX carrega só o próximo item. `review_seconds` é medido do carregamento do item até a decisão.
- O arquivo do HTMX fica dentro do repositório (`static/`), sem depender de CDN em tempo de execução.
- Os dados da fila ficam em SQLite (`storage.py`), lendo e gravando `ReviewRecord`.

## Consequências
- `pyproject.toml`: o extra `review` troca `streamlit` por `fastapi`, `uvicorn`, `jinja2` e `python-multipart`.
- T08 inclui testes da interface com o `TestClient` do FastAPI (aprovar, editar, rejeitar sem motivo deve falhar).
- A mesma aplicação FastAPI pode expor, depois, endpoints para o pipeline (ex.: status da fila).
