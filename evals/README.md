# Avaliação

## `reference/`
Dataset de referência revisado por humano (tarefa T10). Um arquivo JSONL, uma linha por produto e canal:

```json
{
  "sku": "CAN-001",
  "channel": "site",
  "product": { "...": "NormalizedProduct" },
  "reference_content": { "...": "texto aprovado por humano" },
  "facts_allowed": ["material: cerâmica", "capacidade: 350 ml", "cor: azul"],
  "notes": "observações do revisor"
}
```

`facts_allowed` é a lista do que o texto **pode** afirmar. A taxa de alucinação é medida contra ela, de forma independente dos validadores automáticos — assim dá para medir também quanto os validadores deixam passar.

## `reference/style_examples/`
Textos aprovados usados como few-shot na geração. Não use os mesmos itens do dataset de avaliação (evita vazamento).

## `results/`
Saída de `catalogo-ia eval`. Não versionado, exceto relatórios que você decidir citar no README.
