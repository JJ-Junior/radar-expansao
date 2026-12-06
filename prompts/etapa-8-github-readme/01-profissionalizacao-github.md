# Etapa 8 · Profissionalização do repositório para o GitHub

- **Data:** 05/12/2026
- **Responsável:** Marco Pereira
- **Arquivos afetados:** `README.md`, `LICENSE`, `Makefile`, `run.sh`, `run.ps1`, `ruff.toml`,
  `requirements-dev.txt`, `.github/workflows/quality-security.yml`, `.github/PULL_REQUEST_TEMPLATE.md`,
  `.github/ISSUE_TEMPLATE/`, `.gitignore`, `AGENTS.md`, `src/bairros/base_cnpj.py`, `src/bairros/ibge.py`,
  `src/app/mapas.py`, `src/exportacao/baixar_territorio.py`, `src/exportacao/exportar_site.py`,
  `infra/radar-bairros/worker.py`

## Objetivo

Deixar o repositório com apresentação e fluxo de trabalho profissionais para a publicação no GitHub:
licença, lint automatizado, atalhos de execução, modelos de PR/issue e README com badges e dicionário de dados.

## Contexto fornecido

Prompt de profissionalização (papel: Engenheiro de Dados Sênior / DevAdvocate) + `prd.md`, `spec.md`, `AGENTS.md`.
O prompt original citava DuckDB/UNNEST como stack; o squad corrigiu para a stack real (Supabase/Postgres;
Parquet Snappy é artefato de exportação, não a camada gold).

## Entrada (prompt)

Checklist: árvore limpa, `.gitignore`/`.env.example` revisados, LICENSE MIT, dependências fixadas,
`run.sh` com `set -euo pipefail`, README de alto impacto (badges, mermaid, dicionário de dados, quickstart),
Makefile (`setup/run/test/lint/clean`), CI com lint + pytest, modelos de PR e issue, sugestão de
Description (≤ 160 caracteres) e Topics. Restrições: não alterar regras de negócio, contratos de dados
nem lógica do pipeline em funcionamento sem consulta; apresentar plano antes de aplicar.

## Saída esperada

Arquivos de profissionalização sem tocar em regra de negócio; lint verde antes de entrar no CI;
README fiel à stack real; commits no padrão da casa.

## O que a IA entregou

- `LICENSE` (MIT, Squad DROP Database #21001), `Makefile`, `run.sh`, `run.ps1` (wrappers de `src.pipeline.run`).
- `ruff.toml` (E/F/W; E402 e E501 ignorados por serem estilo da casa: CONFIG antes dos imports e banners ASCII).
- `ruff==0.17.6` em `requirements-dev.txt` + etapa de lint no CI existente (`quality-security.yml`).
- README: badges (CI, licença, Python, stack), seção 3.1 com dicionário da gold e contrato de leitura,
  atalhos `make`/`run.sh`/`run.ps1` na seção 6, novas linhas na estrutura do repositório.
- Modelos de PR e issue alinhados ao checklist do `AGENTS.md`; higiene do `.gitignore` (`.venv-*/`, `*.tmp`);
  remoção da cópia antiga `prd.md.new` (rascunho v0.7, aprovada pelo responsável).

## O que foi ajustado

- **Bugs reais encontrados pelo lint (F821):** o endurecimento de segurança anterior havia removido
  `log`/`norm` de `src/bairros/base_cnpj.py`, o `import zipfile` e o `conf = {}` de `src/bairros/ibge.py` —
  funções ainda usadas (NameError em execução). Restaurados verbatim do `origin/main`. O `compileall`
  não pega esse erro (só sintaxe); a execução do subsistema de bairros não fazia parte da verificação anterior.
- Estilo: variável ambígua `l` renomeada para `ln` (4 pontos) e lambda atribuída virou `def` (`mapas.py`),
  em vez de enfraquecer o lint com ignores.
- Stack do prompt corrigida: nada de DuckDB na documentação; Parquet documentado como exportação.

## Lições

- Lint com F821 pega nome removido-mas-usado que `compileall` deixa passar; lint entrou no CI antes de pytest.
- Verificação de subsistema precisa executar o caminho, não só compilar: o de bairros roda em container
  próprio (dependências como `shapely` fora do ambiente principal).