# Radar de Expansão

[![qualidade e seguranca](https://github.com/JJ-Junior/radar-expansao/actions/workflows/quality-security.yml/badge.svg)](https://github.com/JJ-Junior/radar-expansao/actions/workflows/quality-security.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![Supabase](https://img.shields.io/badge/Supabase-Postgres-3ECF8E?logo=supabase&logoColor=white)](https://supabase.com)
[![n8n](https://img.shields.io/badge/n8n-automa%C3%A7%C3%A3o-EA4B71?logo=n8n&logoColor=white)](https://n8n.io)
[![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io)

> **Status:** pipeline implementado. A execução depende das credenciais e da infraestrutura descritas em `docs/instalacao.md`.
>
> | Etapa | Situação |
> |---|---|
> | 1 · Planejamento (`prd.md`, `spec.md`, `agents.md`) | ✅ rascunhos em revisão pelo squad |
> | 2 · Exploração das APIs | ✅ concluída (achados em `spec.md`, seção 2) |
> | 3 · Camada bronze (ingestão em Python) | ✅ concluída: 13 recursos carregados no banco do projeto; incremental sem duplicar |
> | 4 · Camada silver (modelo estrela) | ✅ concluída: 5 dimensões, 2 fatos, 12 testes de qualidade passando |
> | 5 · Camada gold (ranking, contexto macro, semáforo) | ✅ concluída: tabelas de consumo + parâmetros do ranking + coordenadas e estimativas do simulador de região (P9) + semáforo com janela móvel até o último fechamento; 25 testes verificados no servidor, 31 definidos a partir da v0.15 |
> | 6 · n8n | ✅ cenário A semanal (segunda 06:00) e cenário B validado; workflows exportados em `n8n/` |
> | Revisão v0.15 (job diário BCB, alertas, disparo assíncrono, tolerância IPCA, lacuna bruta, persistência × transitório) | ✅ implementada no repositório (seção 6.2); pendente aplicar no servidor: reimportar workflows, rebuild do container de ETL |
> | 7 · Dashboard Streamlit | ✅ app com 6 páginas (inclui o simulador de região) lendo a gold pela API REST, com cópia de contingência; publicado em https://radar-expansao.streamlit.app |
> | Extra · Site de apoio | ✅ publicado em https://radar-expansao.lovelearning.com.br |

Sistema que cruza dados oficiais do **IBGE** e do **Banco Central** para responder a uma pergunta de negócio:
**onde abrir a próxima unidade — e se o momento econômico favorece abrir agora ou esperar.**

Projeto Integrador do Data Challenger 2 da Pós Tech em Engenharia de Dados & IA, no cenário da consultoria fictícia **Bússola Pública**.

- **Repositório:** https://github.com/JJ-Junior/radar-expansao
- **Site de apoio:** https://radar-expansao.lovelearning.com.br
- **Dashboard publicado:** https://radar-expansao.streamlit.app
- **Entrega:** 20/12/2026

---

## 1. O problema

Redes de varejo e serviços decidem a abertura de novas unidades no "feeling": a cidade "parece estar crescendo", "o concorrente abriu lá".
Os dados para uma decisão melhor são públicos e gratuitos, mas chegam espalhados, em JSON aninhado, com periodicidades diferentes
(censo decenal, estimativa anual, PIB com dois anos de atraso, IPCA mensal, dólar diário) e sem histórico organizado.
O Radar de Expansão captura essas fontes, organiza em camadas e entrega um ranking de municípios explicável.

## 2. O cliente escolhido

**Rede de academias.** Academia é um gasto que o aluno corta primeiro quando o orçamento aperta, então o ranking cruza
tamanho de mercado com poder de compra, concorrência (academias por habitante) e crescimento, e o momento econômico
(Selic, IPCA e dólar, que encarece equipamentos importados) indica se é hora de expandir. Detalhes em [`prd.md`](prd.md).

## 3. Arquitetura

```mermaid
flowchart LR
    IBGE[API IBGE<br/>Localidades + Agregados] --> PY[Cenário A<br/>container Python]
    BCB[API BCB<br/>SGS] --> PY
    IBGE --> WF[Cenário B<br/>nós do n8n]
    BCB --> WF
    N8N[n8n<br/>agenda semanal] -.->|A: dispara por HTTP interno| PY
    N8N -.->|B: executa| WF
    PY -->|origem_carga = python| B[(bronze<br/>JSON original)]
    WF -->|origem_carga = n8n| B
    B --> S[(silver<br/>modelo estrela)]
    S --> G[(gold<br/>tabelas de consumo)]
    G -->|API REST| APP[Streamlit Cloud<br/>dashboard]
    G -->|JSON exportado| SITE[Site de apoio<br/>servidor autohospedado]
```

**Supabase e n8n autohospedados via Docker.** O dashboard lê só a camada gold, pela API REST do Supabase, com permissão somente leitura.
Na internet ficam só o site de apoio e a API de leitura da gold; Studio e n8n são administrados apenas por túnel SSH.

Detalhes completos (endpoints, modelo das tabelas, regras de transformação, lotes, carga incremental e os dois cenários de ingestão) em [`spec.md`](spec.md).

### 3.1 Dicionário de dados da gold (contrato de leitura)

A gold é a única camada exposta ao consumo. Sete tabelas, recalculadas inteiras por `gold.atualizar()`
(DDL completo em [`sql/gold/01_tabelas.sql`](sql/gold/01_tabelas.sql)):

| Tabela | Granularidade | Colunas-chave | Responde |
|---|---|---|---|
| `gold.indicadores_municipio` | 1 linha por município | `populacao`, `crescimento_pop_aa`, `pib_per_capita`, `renda_dom_per_capita`, `academias_por_10mil_hab`, `salario_medio`, `latitude`/`longitude`, `populacao_projetada`, `lacuna_academias` | P1, P3, P4, P9 |
| `gold.ranking_expansao` | 1 linha por município com ≥ 50 mil hab. | `nota_<criterio>` (7 notas 0–100), `nota_final`, `posicao_brasil`/`_regiao`/`_uf`, `recomendado_top5`, `ordem_recomendacao`, `dados_incompletos`, `peso_considerado` | P2, P5, P8 |
| `gold.ranking_criterio` | 1 linha por critério | `peso`, `sentido`, `fonte`, `versao_pesos` | P8 |
| `gold.parametro_ranking` | 1 linha por parâmetro | `valor`, `descricao`, `versao_pesos` (trava de renda, semáforo, sentinela de idade, persistência) | P7, P8, P9 |
| `gold.contexto_macro` | 1 linha por mês | `selic_meta`, `dolar_medio`, `ipca_mensal`, `ipca_12m`, variações em 12 m, `mes_parcial` + 15 colunas de persistência × transitório por sinal | P6 |
| `gold.momento_atual` | 1 linha (o agora) | `sinal_juros`/`sinal_inflacao`/`sinal_cambio`, `pontuacao`, `recomendacao`, `justificativa`, datas de referência (`ref_*`) + persistência por sinal | P7 |
| `gold.momento_expansao` | 1 linha por mês | os 3 sinais, `pontuacao`, `recomendacao`, `justificativa`, `mes_parcial` | P6, P7 |

**Contrato de acesso.** O dashboard lê `GET {SUPABASE_URL}/rest/v1/<tabela>` (API REST do Supabase), com
chaves em variáveis de ambiente e papel **somente leitura** restrito ao schema `gold` com RLS. Convenções:
nomes em `snake_case` sem acento; chaves `<entidade>_id`; datas de controle `<acao>_em` (`timestamptz`);
notas `nota_<criterio>` de 0 a 100; símbolos de ausência da fonte (`-`, `...`, `X`, `..`) viram nulo **com flag**
na silver — nunca zero silencioso.

**Cópias offline (mesmo contrato).** `site/dados/<tabela>.json` espelha cada tabela no formato
`{"tabela", "gerado_em", "colunas", "linhas"}` — é o fallback do dashboard e a vitrine do site, validado por
[`src/quality/validar.py`](src/quality/validar.py). O Parquet Snappy em `output/parquet/<tabela>/ano=AAAA/mes=MM/`
é **artefato de exportação** para análise externa, não a fonte de verdade (a fonte de verdade é o Postgres).

## 4. Infraestrutura (Supabase e n8n autohospedados via Docker)

O banco (Supabase) e a automação (n8n) rodam em containers Docker num servidor próprio, sem nenhuma porta exposta na internet:

- **Supabase em perfil enxuto:** Postgres, API REST, gateway e Studio — só o necessário para o Lakehouse.
- **API REST restrita:** expõe somente o schema `gold`, por um papel somente leitura com RLS; é por ela que o dashboard lê os dados.
- **n8n** com versão fixa, fuso `America/Sao_Paulo` e limpeza automática do histórico de execuções.
- **Acesso** pelos desenvolvedores via túnel SSH; backup diário das três camadas com teste de restauração.

Guia passo a passo, com pré-requisitos, geração de segredos, SQL inicial, backup e problemas comuns:
[`docs/instalacao.md`](docs/instalacao.md). Modelos de configuração (só com marcadores, sem segredos) em [`infra/`](infra/).

## 5. Dashboard

- **Link do app publicado:** https://radar-expansao.streamlit.app (Streamlit Cloud, lendo a gold ao vivo pela API)
- **Prints** (app publicado, lendo a API ao vivo, 27/11/2026):

| Visão geral | Simulador de região |
|---|---|
| ![Visão geral do dashboard](docs/img/dashboard-visao-geral.png) | ![Simulador de região](docs/img/dashboard-simulador.png) |
| **Ranking** | **Momento econômico** |
| ![Ranking](docs/img/dashboard-ranking.png) | ![Momento econômico](docs/img/dashboard-momento-economico.png) |

Feito para o diretor de expansão entender **em 30 segundos** quais cidades priorizar e por quê. Código em
[`src/app/`](src/app/); tema em [`.streamlit/config.toml`](.streamlit/config.toml) (escuro, verde-limão como cor de marca e
escala azul como cor de dado, igual ao site de apoio).

| Página | O que mostra | Perguntas do `prd.md` |
|---|---|---|
| **Visão geral** | semáforo do momento econômico com a justificativa, as 5 unidades recomendadas (nota, posição, população e 2 pontos fortes), por que cidades bem colocadas ficaram fora, mapa das 687 cidades (tamanho = população, cor = nota) e números de contexto | P7, P8 |
| **Ranking** | tabela filtrável por região, UF, faixa de população e nome, com as notas de cada critério, gráfico do top 10 do recorte, download em CSV e um simulador de pesos (só para comparar; o ranking oficial não muda) | P2, P4, P5 |
| **Município** | nota final, posições (Brasil, região, UF), nota e peso de cada critério, indicadores com percentil no universo e medianas, alertas de dados incompletos e de verificar concorrência | P1, P3, P8 |
| **Simulador de região** | cidade central (qualquer município) + raio de 10 a 300 km: mapa com o círculo do raio, ranking local (posição no raio e no Brasil, distância, notas, população projetada e lacuna de academias), resumo da região e o aviso das estimativas | P9 |
| **Momento econômico** | Selic, IPCA (mês e 12 meses) e dólar no tempo (média do mês, marcada como parcial no mês corrente, e último fechamento com a data) + linha do tempo do semáforo mês a mês | P6, P7 |
| **Como o ranking é calculado** | critérios, pesos, sentido e fontes (lidos da gold), regras do cálculo e da lista recomendada, regras do semáforo e o caminho bronze → silver → gold | P8 |

**De onde vêm os dados.** O app só lê e apresenta: o ranking, as notas, a lista recomendada e o semáforo vêm prontos da
camada gold; a distância do simulador de região é calculada no app (haversine) a partir das coordenadas da gold, e o
semáforo exibido é o de `gold.momento_atual` (janela até o último fechamento). A leitura é pela API REST do Supabase, com papel somente leitura, guardada em cache por 10 minutos
([`src/app/dados.py`](src/app/dados.py)). Se faltar segredo ou a API não responder, o app usa a cópia da gold em
`site/dados/*.json` (a mesma do site de apoio) e mostra no topo o aviso **"Dados de <data>"**.

**Rodar no computador** (na raiz do repositório, com o ambiente virtual ativo):

```powershell
pip install -r requirements.txt
streamlit run src/app/app.py
```

Sem segredos, o app abre com a cópia da gold. Para ler a API, preencha `SUPABASE_URL`, `SUPABASE_ANON_KEY` e
`SUPABASE_CHAVE_LEITURA` no `.env` ou em `.streamlit/secrets.toml` (modelo em
[`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example)).

**Controles de segurança implantados.** Segredos de CNPJ e Supabase são somente variáveis de ambiente; o
ETL usa lock único com heartbeat; a RPC de bairros serializa quotas; snapshots do site validam estrutura e
frescor; dados dinâmicos são escapados antes de HTML; bibliotecas CDN usam SRI. A verificação automatizada fica
em `.github/workflows/quality-security.yml`.

**Publicar no Streamlit Cloud** ([share.streamlit.io](https://share.streamlit.io)):

1. **Create app** → *Deploy a public app from GitHub*.
2. Repositório `JJ-Junior/radar-expansao`, branch `junior`, arquivo principal `src/app/app.py`.
3. **Advanced settings** → Python 3.12 e, em **Secrets**, as três linhas do modelo com os valores reais:
   `SUPABASE_URL`, `SUPABASE_ANON_KEY` e `SUPABASE_CHAVE_LEITURA`.
4. **Deploy**. Sem o aviso "Dados de …" no topo, o app está lendo a API ao vivo.

## 6. Como rodar o projeto

_(roteiro completo em [`spec.md`](spec.md#10-stack-e-como-rodar); o comando abaixo é o caminho recomendado)_

**Atalhos** (na raiz do repositório, com o `.env` preenchido):

| Comando | O que faz |
|---|---|
| `make setup` | cria o `.venv`, instala as dependências fixadas e copia o `.env.example` (Linux/macOS/WSL) |
| `make run` ou `./run.sh` | pipeline incremental ponta a ponta (`make run ARGS="--modo inicial"` para a 1ª carga histórica) |
| `.\run.ps1` | o mesmo pipeline no Windows/PowerShell (aceita `-modo inicial`, `-fonte bcb`, …) |
| `make test` | pytest + contrato de qualidade dos snapshots |
| `make lint` | ruff com as regras de [`ruff.toml`](ruff.toml) |

**Execução ponta a ponta:**

```powershell
python -m src.pipeline.run --modo incremental
```

Use `--modo inicial` apenas para a primeira carga histórica. O comando cria a estrutura, executa a ingestão,
transforma silver/gold, valida o contrato de qualidade e gera:

- `output/execucao.json`: status, duração e saída resumida de cada etapa;
- `output/qualidade.json`: schema, null ratio, unicidade e intervalos;
- `output/parquet/<tabela>/ano=AAAA/mes=MM/dados.parquet`: Parquet Snappy particionado;
- `site/dados/*.json`: snapshots usados pelo site e pelo fallback do dashboard.

**Preparação manual da infraestrutura:** Supabase e n8n via Docker, papéis e schemas criados, conforme
[`docs/instalacao.md`](docs/instalacao.md). Com o túnel SSH aberto, o banco fica acessível em `localhost:5432`.

**Passo 1 — ambiente local:**

```powershell
git clone https://github.com/JJ-Junior/radar-expansao.git
cd radar-expansao
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # preencha com as credenciais do seu banco
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml   # segredos do dashboard
```

Os campos estão explicados no [`.env.example`](.env.example) e no [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example).

**Passo 2 — criar as tabelas da bronze** (idempotente; roda os arquivos de `sql/bronze/` na ordem):

```powershell
python -m src.transformacao.criar_estrutura --camadas bronze
```

**Passo 3 — carga da bronze** (cenário A, Python):

```powershell
python -m src.ingestao.carga_inicial          # todo o histórico do IBGE e do BCB, em lotes
python -m src.ingestao.carga_incremental      # só o que é novo ou foi revisado (o que o n8n roda toda semana)
```

Cada fonte também roda sozinha (`--fonte ibge` ou `--fonte bcb`, ou `python -m src.ingestao.bcb_sgs --modo incremental`).
Ao final, o terminal mostra uma tabela por recurso (status, chamadas, respostas novas, segundos), e o mesmo resultado fica em
`bronze.execucao`. Rodar de novo não duplica nada: respostas iguais são reconhecidas pelo hash.

**Passo 4 — camada silver** (cria as tabelas, transforma a bronze e roda os testes de qualidade):

```powershell
python -m src.transformacao.criar_estrutura --camadas silver
python -m src.transformacao.executar
```

A transformação é a função SQL `silver.atualizar()`: "achata" o JSON do IBGE em município + ano + valor, converte tipos,
troca os símbolos da fonte (`-`, `...`, `X`, `..`) por nulo com uma flag explicando o motivo e grava sem duplicar.
Ao final, o terminal mostra os 12 testes de qualidade (esperado × obtido); se algum falhar, o comando termina com erro.

**Passo 5 — camada gold** (ranking, indicadores por município, contexto macro e semáforo):

```powershell
python -m src.transformacao.criar_estrutura --camadas gold
python -m src.transformacao.executar            # silver + gold, com os testes de cada camada
```

A gold é recalculada inteira pela função SQL `gold.atualizar()` seguindo as regras do [`prd.md`](prd.md) (seção 4):
notas de 0 a 100 por percentil, peso redistribuído quando falta dado, espaço competitivo limitado aos percentis 5% e 95%,
e as **5 unidades recomendadas com renda acima da mediana do universo e no máximo uma cidade por região imediata**. Ao final, o terminal mostra os testes,
as 5 recomendadas, o top 10 e o semáforo do momento econômico.

**Passo 6 — dashboard:** `streamlit run src/app/app.py` (detalhes e publicação na seção 5).

**Passo 7 — automação no n8n:** importar os workflows de [`n8n/`](n8n/README.md) (sem credenciais; criar no n8n as
credenciais `Radar · Postgres etl_radar` e `Radar · X-Radar-Token`), ativar o **Radar · Cenário A** (segunda 06:00) e o
**Radar · Cenário A · diário** (todos os dias 05:00, só BCB + transformação), e atribuir os *error workflows* de alerta
(ordem de importação e passos em [`n8n/README.md`](n8n/README.md); horários em America/Sao_Paulo). O container de ETL
que eles disparam está em [`infra/radar-etl/`](infra/radar-etl/) e no guia de instalação
([`docs/instalacao.md`](docs/instalacao.md), seção 4.1).

### 6.1 Automação: cenário A × cenário B

Os dois cenários do enunciado foram construídos e gravam na **mesma bronze**, com o mesmo contrato
(`bronze.api_resposta` + `bronze.execucao`, separados por `origem_carga`), a mesma trava contra execução simultânea
(`bronze.trava_carga`) e a **mesma transformação** (as regras SQL da silver e da gold, rodadas por
`src/transformacao/executar.py`). A diferença é quem chama as APIs. Detalhes em [`spec.md`](spec.md#8-ingestão-e-automação-dois-cenários).

| | **Cenário A** — n8n agenda, Python ingere | **Cenário B** — o n8n ingere |
|---|---|---|
| Workflow | **Radar · Cenário A**: agenda → `GET /saude` → `POST /rodar/cenario-a` (responde `202` + `job_id` na hora, v0.15) → consulta `GET /job/<id>` a cada 30 s até o job concluir (ou ~60 min de espera) → resultado | **Radar · Cenário B**: trava → último período salvo → `/periodos` do IBGE → monta as chamadas → sub-workflow por chamada (GET + `INSERT`) → fecha a execução → `POST /rodar/transformar` → solta a trava |
| Quem chama IBGE e BCB | `src/ingestao/` (Python, `requests`) no container de ETL | nós *HTTP Request* do n8n |
| Lotes do IBGE | 1 ano × todos os municípios (divide por UF só se passar do limite) | sempre ano × UF (27 chamadas por ano), para respostas pequenas na memória do n8n |
| Alcance | histórico completo + incremental semanal | anos recentes (`ANO_INICIO = 2022`) + incremental semanal |
| Agenda | **ativo**: segunda 06:00 | **desligado** por padrão (manual); se ativado, segunda 07:00 |
| Erros | código de saída do script → resultado com erro registrado na `bronze.execucao`; 409 (trava) registrado sem erro; *error workflow* **Radar · Cenário A · erro** fecha execuções abertas e **notifica a falha** por webhook (v0.15) | retry de 3 tentativas por chamada; lote com erro marca o recurso como `erro` em `bronze.execucao`; a trava é solta mesmo com erro (e por um *error workflow* se o fluxo quebrar) |
| Revisão em PR | código Python com `CONFIG` no topo | JSON exportado (mais difícil de revisar) |
| Ponto forte | uma implementação para carga inicial e incremental; testável fora do n8n | toda a ingestão visível num fluxo só, chamada por chamada |
| Ponto fraco | um container a mais para manter | lógica espalhada em nós; memória e número de chamadas exigem cuidado |

**Validação (27/11/2026, servidor do projeto):**

| Execução | Resultado | Duração | Bronze |
|---|---|---|---|
| Cenário A (real) | sucesso: carga `sem_novidade` nos 14 recursos + silver/gold | 23 s | nenhuma resposta nova (`origem_carga = 'python'`: 73) |
| Cenário B (teste, 1ª carga do n8n) | sucesso: 14 recursos, 368 chamadas, 0 erro, transformação 200, trava solta | 3 min 48 s | +368 respostas com `origem_carga = 'n8n'` |

Depois do cenário B, o ranking, as 5 recomendadas e o semáforo ficaram iguais, e os 25 testes de qualidade da gold
seguiram passando: a silver não duplica fatos quando as duas origens trazem o mesmo dado.

**Escolha para a entrega: cenário A** como rotina oficial (agenda ativa). O cenário B fica pronto para demonstração e para a
comparação: como as duas cargas convivem na bronze, a silver pode ser gerada só com uma origem
(`python -m src.transformacao.executar --origem n8n` ou `--origem python`) e os resumos de controle comparados
(`spec.md`, seção 8.5).

### 6.2 Revisão v0.15 (05/12/2026)

Seis entregas da revisão do spec (achados em `docs/designs/revisao-spec-egm/`) e do design de sinal persistente
(`docs/designs/especificacao_sinal_persistente_transitorio.md`), com `prd.md` v0.8 e `spec.md` v0.15 atualizados junto:

1. **Job diário leve do BCB** — workflow **Radar · Cenário A · diário** (todos os dias 05:00): Selic + dólar (~35 dias)
   + IPCA mensal do BCB (433), seguido da transformação completa silver → gold. Mantém o semáforo com no máximo 1 dia
   de atraso e a data de cálculo da gold sempre fresca (`prd.md` §7, `spec.md` §7/§8.1).
2. **Alerta de falha + sentinela de idade** — *error workflows* dos cenários A e B notificam a falha por webhook
   (canal configurado só dentro do n8n); o dashboard avisa nos dois caminhos (API e cópia) quando a gold passa de
   `idade_maxima_gold_dias` (3) sem recálculo (`spec.md` §8.1/§9.1).
3. **Disparo assíncrono + trava com lease** — o cenário A semanal responde `202` + `job_id` e o n8n consulta
   `GET /job/<id>` a cada 30 s; a trava da bronze é renovada por heartbeat (a cada 60 s no Python; por chamada no
   cenário B) e expira por falta de renovação, não por tempo total de carga (`spec.md` §8.1/§8.3).
4. **Tolerância IPCA IBGE × BCB** — diferenças de até 0,05 p.p. ou em meses ainda sob revisão (2 meses de carência)
   não derrubam a transformação; ficam visíveis em `silver.vw_ipca_divergencias` e no log (`spec.md` §4).
5. **Lacuna de academias sem winsorização** — a estimativa do simulador usa a densidade atual **bruta**; os limites
   P5–P95 continuam valendo só para a nota de espaço competitivo (`prd.md` §4.3, `spec.md` §5.4).
6. **Persistência × transitório por sinal** — colunas informativas em `gold.contexto_macro` e `gold.momento_atual`
   (classificação, escore 0–100, direções longa/curta e cobertura por sinal), calculadas por `gold.persistencia()`
   com 7 parâmetros novos; semáforo e pesos inalterados; testes da gold 27 a 31 (`prd.md` §5.2, `spec.md` §5.5).

**Para aplicar no servidor** (guia em [`n8n/README.md`](n8n/README.md)): rodar `criar_estrutura` (DDL idempotente),
rebuild do container `radar-etl` (novo disparador), reimportar os workflows alterados e importar os novos
(diário + erro), configurar o webhook de alerta dentro do n8n e ativar o job diário.

## 7. Estrutura do repositório

| Pasta / arquivo | Conteúdo |
|---|---|
| `prd.md` | O que o cliente quer: perguntas de negócio, critérios e pesos do ranking |
| `spec.md` | Como construímos: arquitetura, APIs, modelo de dados, regras de transformação |
| `agents.md` | Regras da casa para o assistente de IA |
| `prompts/` | Registro dos principais prompts por etapa |
| `sql/` | DDL e transformações das camadas bronze, silver e gold |
| `src/ingestao/` | Coleta das APIs → bronze |
| `src/transformacao/` | Bronze → silver → gold |
| `src/quality/` | Contratos e validações de qualidade, com relatório JSON |
| `src/pipeline/` | Orquestração ponta a ponta e relatório da execução |
| `src/app/` | Dashboard Streamlit |
| `n8n/` | Workflows do n8n exportados (sem credenciais) e guia de importação |
| `site/` | Site de apoio (documentação + vitrine de dados) |
| `infra/` | Modelos de configuração do Supabase e do n8n, SQL inicial de papéis e script de backup |
| `output/` | Artefatos gerados: qualidade, execução e Parquet particionado; não é versionado |
| `docs/instalacao.md` | Guia de instalação da infraestrutura |
| `docs/responsabilidades.md` | Frentes de trabalho, tarefas e prazos do squad |
| `docs/img/` | Prints do dashboard e da execução do n8n |
| `tests/` | Testes automatizados (exportação Parquet, contrato de qualidade, segurança de bairros) |
| `.github/` | CI de qualidade e segurança + modelos de PR e issue |
| `Makefile`, `run.sh`, `run.ps1` | Atalhos: `make setup/run/test/lint/clean` e wrappers do pipeline |
| `LICENSE` | Licença MIT |

## 8. Fontes de dados

- **IBGE** — API de Localidades e API de Agregados v3 (`servicodados.ibge.gov.br`): população estimada, Censo 2022, PIB dos Municípios, IPCA, Cadastro Central de Empresas.
- **Banco Central do Brasil** — Sistema Gerenciador de Séries Temporais (SGS, `api.bcb.gov.br`): meta da Selic e câmbio do dólar.

## 9. Como eu usei IA neste projeto

As decisões do projeto ficam registradas em [`prd.md`](prd.md), [`spec.md`](spec.md) e [`AGENTS.md`](AGENTS.md).
Os prompts relevantes e as entregas correspondentes ficam em [`prompts/`](prompts/README.md), sujeitos à revisão do squad.

## 10. Squad

**DROP Database — Squad #21001**

- José Martins (Junior)
- Marco Pereira
- Mario Castilho
- Rodrigo Oliveira (Rodrigo Cesar Silva De Oliveira)
- Rodrigo Vincensi

Frentes, tarefas, prazos e forma de trabalho do squad: [`docs/responsabilidades.md`](docs/responsabilidades.md).
