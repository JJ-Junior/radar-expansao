# Cópia de contingência da gold (`src/app/dados_snapshot/`)

O dashboard lê a camada gold ao vivo pela API REST do Supabase. Quando faltam os segredos ou a API não responde, ele usa
estes arquivos e mostra no topo de toda página o aviso **"Dados de <data>"**. Nada aqui é editado à mão.

| Arquivo | Origem |
|---|---|
| `<tabela>.json` (7 arquivos) | uma tabela `gold.<tabela>` cada, com os **mesmos nomes de colunas** — gerados por `python -m src.app.exportar_snapshot` (também a última etapa de `python -m src.pipeline`) |
| `meta.json` | data da exportação (`gerado_em`), versão dos pesos, períodos de cada fonte e contagem de linhas de bronze, silver e gold |
| `territorio.json` | município → região imediata e intermediária + centroide (API de Malhas do IBGE); completa coordenadas de cópias antigas |
| `malha/ufs.topo.json`, `malha/municipios/<uf>.topo.json` | malhas do IBGE (API de Malhas v3, qualidade mínima) em TopoJSON, para as divisas do mapa sem servidor de mapas externo |

## Formato das tabelas

Colunar, para manter os arquivos pequenos (nomes das colunas uma vez, depois só valores):

```json
{
  "tabela": "gold.ranking_expansao",
  "gerado_em": "2026-11-28T06:41:29-03:00",
  "colunas": ["municipio_id", "municipio_nome", "uf_sigla", "nota_final"],
  "linhas": [[2611606, "Recife", "PE", 80.97]]
}
```

## Garantias

- O exportador só grava se o **contrato de qualidade** da gold passar (`src/transformacao/qualidade.py`: schema, nulos,
  unicidade e intervalos) e se as checagens do `prd.md` (seção 9) fecharem: soma dos pesos = 1, notas entre 0 e 100,
  exatamente 5 recomendadas.
- O CI roda o mesmo contrato sobre estes arquivos a cada push (`.github/workflows/quality-security.yml`).
- Nenhuma credencial entra aqui: só dado público já agregado na gold.
