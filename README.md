# Radar de Expansão · onde abrir as próximas academias

[![qualidade e seguranca](https://github.com/JJ-Junior/radar-expansao/actions/workflows/quality-security.yml/badge.svg)](https://github.com/JJ-Junior/radar-expansao/actions/workflows/quality-security.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)
[![Supabase](https://img.shields.io/badge/Supabase-Postgres-3ECF8E?logo=supabase&logoColor=white)](https://supabase.com)
[![n8n](https://img.shields.io/badge/n8n-automa%C3%A7%C3%A3o-EA4B71?logo=n8n&logoColor=white)](https://n8n.io)
[![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io)

Lakehouse em três camadas (**bronze → silver → gold**) que cruza dados oficiais do **IBGE** e do **Banco Central** para
responder a uma pergunta de negócio de uma rede de academias: **em quais cidades abrir as próximas 5 unidades — e se o
momento econômico favorece abrir agora ou esperar.** Atualizado sozinho pelo **n8n** e entregue num dashboard **Streamlit**.

Projeto Integrador do Data Challenger 2 da Pós Tech em Engenharia de Dados & IA, no cenário da consultoria fictícia
**Bússola Pública** · Squad **DROP Database #21001** · entrega em 20/12/2026.

| | |
|---|---|
| **Dashboard publicado** | **https://radar-expansao.streamlit.app** |
| **Espelho do dashboard (autohospedado)** | https://radar-app.lovelearning.com.br — mesmo app e mesma gold; use se o app do Streamlit Cloud estiver hibernando — ele acorda em ~30 s com o botão *Yes, get this app back up!* |
| **Site de apoio** | https://radar-expansao.lovelearning.com.br — a resposta em uma página, para o diretor ([seção 4.1](#41-site-de-apoio)) |
| **Repositório** | https://github.com/JJ-Junior/radar-expansao |
| **Planejamento** | [`prd.md`](prd.md) (o que o cliente quer) · [`spec.md`](spec.md) (como construímos) · [`agents.md`](agents.md) (regras para o assistente de IA) |
| **Processo com IA** | [`prompts/`](prompts/README.md) — um registro por etapa (1 a 8): pedido, entrega e o que o squad ajustou |
| **Apresentação executiva** | [`docs/apresentacao-radar-de-expansao.pdf`](docs/apresentacao-radar-de-expansao.pdf) — 6 slides: cliente e problema, solução, arquitetura, ranking e recomendação, uso de IA, próximos passos |

### A resposta em 30 segundos

As 5 cidades recomendadas pela gold recalculada em 20/12/2026, entre os **687 municípios com 50 mil habitantes ou mais**
(lista com trava de renda e no máximo uma cidade por região imediata; Manaus e Porto Velho, 5º e 6º na nota, ficam fora
pela renda):

| # | Cidade | Nota (0–100) | Por quê (pontos fortes) |
|---|---|---|---|
| 1 | **Recife (PE)** | 80,97 | tamanho de mercado e poder de compra |
| 2 | **Rio de Janeiro (RJ)** | 79,58 | tamanho de mercado e mercado formal |
| 3 | **Cuiabá (MT)** | 76,84 | poder de compra e tamanho de mercado |
| 4 | **Itajaí (SC)** | 76,49 | crescimento e poder de compra |
| 5 | **Santana de Parnaíba (SP)** (7ª no ranking geral) | 75,42 | poder de compra e mercado formal |

**Momento econômico: ESPERAR** (pontuação −1). Juros **verde** (meta da Selic de 13,75% em 20/12/2026, queda de
1,25 p.p. em 12 meses), inflação **vermelho** (IPCA de 4,82% em 12 meses até 11/2026, acima do teto de 4,5%) e câmbio
**vermelho** (dólar de R$ 5,68 em 18/12/2026, em alta, com alerta de curto prazo). Na prática:
preparar as 5 praças agora e assinar contratos quando o semáforo virar. O ranking completo, a ficha de cada cidade e as
regras ficam no dashboard; os números exatos de hoje estão sempre lá.

---

## 1. O problema

Redes de varejo e serviços decidem onde abrir unidades no "feeling": a cidade "parece estar crescendo", "o concorrente abriu
lá". Para uma academia o erro custa caro — contrato de locação longo, obra e equipamento importado — e academia é o gasto que
o aluno corta primeiro quando o orçamento aperta.

Os dados para decidir melhor são públicos, mas chegam espalhados e difíceis de cruzar: JSON aninhado do IBGE, limite de
volume por chamada, valores ausentes como `"-"`, `"..."` ou `"X"`, e periodicidades diferentes (Censo decenal, estimativa
anual, PIB com dois anos de atraso, IPCA mensal, Selic e dólar diários). **O problema não é falta de dado; é falta de
engenharia de dados.**

## 2. O cliente: uma rede de academias

Rede de padrão intermediário a alto, com equipamentos em boa parte importados, que quer abrir **5 unidades no próximo ano**.
Quem usa o Radar é o **diretor de expansão**: em 30 segundos ele precisa ver quais cidades priorizar e por quê.

O ranking ("fator **onde**") dá a cada cidade uma nota de 0 a 100 por **percentil** no universo, em seis critérios:

| Critério | O que mede (fonte) | Peso |
|---|---|---|
| Tamanho de mercado | população estimada mais recente (IBGE 6579) | 25% |
| Poder de compra | renda domiciliar per capita (Censo 2022, IBGE 10295) | 25% |
| Espaço competitivo | academias da CNAE 93.13-1 por 10 mil habitantes, **menor é melhor** (IBGE 9418) | 20% |
| Crescimento | crescimento anual da população desde o Censo 2022 (IBGE 4714 + 6579) | 15% |
| Riqueza local | PIB per capita: nível + tendência de 5 anos (IBGE 5938) | 10% |
| Mercado formal | salário médio dos empregos formais (IBGE 9509) | 5% |

As 5 recomendadas seguem a nota com duas travas: **renda acima da mediana do universo** (nota de poder de compra ≥ 50) e
**no máximo uma cidade por região imediata**, para as unidades não disputarem o mesmo público. O **semáforo** ("fator
**quando**") soma três sinais — juros (Selic, BCB 432), inflação (IPCA, IBGE 7060) e câmbio (dólar, BCB 10813) — em
**Expandir / Expandir com cautela / Esperar**. Justificativa de cada peso, as nove perguntas de negócio (P1 a P9), escopo e
critérios de sucesso: [`prd.md`](prd.md).

## 3. Arquitetura

```mermaid
flowchart LR
    subgraph Fontes["APIs públicas"]
        IBGE["IBGE<br/>Localidades + Agregados v3"]
        BCB["Banco Central<br/>SGS"]
    end
    N8N["n8n<br/>carga completa: seg, qua e sex 06:00<br/>+ job diário do BCB 05:00"] -->|"HTTP interno<br/>(cenário A)"| ETL["Python · src/ingestao<br/>container de ETL"]
    Fontes --> ETL
    ETL -->|"JSON como veio<br/>INSERT apenas"| B[("bronze<br/>api_resposta (jsonb)<br/>execucao · trava_carga")]
    B -->|"silver.atualizar()<br/>achata, tipa, trata ausentes"| S[("silver<br/>modelo estrela<br/>5 dimensões + 2 fatos")]
    S -->|"gold.atualizar()<br/>notas, ranking, semáforo"| G[("gold<br/>7 tabelas de consumo")]
    G -->|"API REST<br/>só leitura, só gold"| APP["Streamlit Cloud<br/>src/app"]
    G -->|"exportação JSON<br/>src/exportacao"| SNAP["site/dados<br/>JSON da gold"]
    SNAP --> SITE["Site de apoio<br/>site/ (estático)"]
    SNAP -.->|"contingência"| APP
```

- **Banco:** Postgres do **Supabase** (no projeto, autohospedado via Docker; o mesmo SQL roda no Supabase gerenciado), com
  os schemas `bronze`, `silver` e `gold`. As regras de transformação são **SQL versionado** em
  [`src/transformacao/sql/`](src/transformacao/sql/), chamado pelo Python e pelo n8n — um único caminho de código.
- **Ingestão** ([`src/ingestao/`](src/ingestao/)): `requests` com timeout, até 3 tentativas e registro de cada chamada em
  `bronze.execucao`. O IBGE é chamado em **lotes de 1 ano × todos os municípios** (divide por UF só se passar do limite de
  ~100 mil valores por chamada, medido na exploração); o BCB em janelas de até 10 anos.
- **Carga incremental:** compara a data de `modificacao` de cada período do IBGE e a última data salva de cada série do BCB
  com o que já está na bronze; baixa só o que é novo ou revisado. Respostas iguais são barradas pelo hash do JSON.
- **Consumo:** o dashboard lê **só a gold**, pela API REST do Supabase, com um papel somente leitura e RLS; sem segredo ou
  sem resposta, usa a cópia de contingência versionada e avisa na tela de quando são os dados.

Endpoints, modelo de cada tabela, regras de transformação e os dois cenários de ingestão: [`spec.md`](spec.md).

### 3.1 As três camadas, populadas

| Camada | O que guarda | Tabelas (linhas na carga final de 20/12/2026, depois do diário automático das 13:38) |
|---|---|---|
| **bronze** — o cofre | a resposta da API **exatamente como veio** (`payload` jsonb + texto original), com fonte, endpoint, parâmetros, URL, lote, data/hora e hash. Só recebe `INSERT` | `api_resposta` (459), `execucao` (202), `trava_carga` (1) |
| **silver** — o que o negócio entende | JSON "achatado" em localidade + período + valor, tipos convertidos, `"-"`/`"..."`/`"X"` → nulo **com flag do motivo**, sem duplicatas, códigos padronizados; **toda linha guarda o `bronze_id`** | `dim_regiao` (5), `dim_uf` (27), `dim_municipio` (5.571), `dim_calendario` (11.322), `dim_indicador` (19), `fato_indicador_municipal` (969.202), `fato_indicador_macro` (7.682) |
| **gold** — pronta para consumo | uma tabela por pergunta do `prd.md`, recalculada inteira a cada carga, com testes de qualidade no banco | `indicadores_municipio` (5.571), `ranking_expansao` (687), `ranking_criterio` (7), `parametro_ranking` (18), `contexto_macro` (144), `momento_expansao` (70), `momento_atual` (1) |

![Contagem de linhas das três camadas, na página "Como o ranking é calculado"](docs/img/dashboard-camadas-bronze-silver-gold.png)

*Página "Como o ranking é calculado" com a contagem de linhas da exportação final (20/12/2026 13:48), igual à tabela acima.
Como conferir no próprio banco: seção 5.4.*

### 3.2 Dicionário da gold (contrato de leitura)

| Tabela | Granularidade | Colunas-chave | Responde |
|---|---|---|---|
| `gold.indicadores_municipio` | 1 linha por município | `populacao`, `crescimento_pop_aa`, `pib_mil_reais`, `pib_per_capita`, `renda_dom_per_capita`, `academias_por_10mil_hab`, `salario_medio`, `latitude`/`longitude`, `populacao_projetada`, `lacuna_academias` | P1, P3, P4, P9 |
| `gold.ranking_expansao` | 1 linha por município com ≥ 50 mil hab. | `nota_<criterio>` (0–100), `nota_final`, `posicao_brasil`/`_regiao`/`_uf`, `recomendado_top5`, `ordem_recomendacao`, `dados_incompletos` | P2, P5, P8 |
| `gold.ranking_criterio` | 1 linha por critério | `peso`, `sentido`, `fonte`, `versao_pesos` (`prd-v0.4`: os pesos foram definidos na v0.4 do `prd.md` e mantidos sem alteração até a versão atual) | P8 |
| `gold.parametro_ranking` | 1 linha por parâmetro | travas, limiares do semáforo e premissas do simulador (`valor`, `descricao`) | P7, P8, P9 |
| `gold.contexto_macro` | 1 linha por mês | `selic_meta`, `dolar_medio`, `ipca_mensal`, `ipca_12m`, variações em 12 meses, `mes_parcial` | P6 |
| `gold.momento_atual` | 1 linha (hoje) | `sinal_juros`/`_inflacao`/`_cambio`, `pontuacao`, `recomendacao`, `justificativa`, datas de referência | P7 |
| `gold.momento_expansao` | 1 linha por mês | os 3 sinais, `pontuacao`, `recomendacao`, `justificativa` | P6, P7 |

DDL completo em [`src/transformacao/sql/gold/01_tabelas.sql`](src/transformacao/sql/gold/01_tabelas.sql); 31 testes da gold
em [`03_testes_qualidade.sql`](src/transformacao/sql/gold/03_testes_qualidade.sql) (soma dos pesos = 100%, notas entre 0 e
100, todo o universo com nota, as 5 recomendadas em regiões imediatas diferentes e com renda acima da mediana, coordenadas
dentro do Brasil…) e os da silver em [`silver/05_testes_qualidade.sql`](src/transformacao/sql/silver/05_testes_qualidade.sql).

### 3.3 Rastreabilidade: da gold até a resposta original da API

Qualquer número do dashboard volta até a chamada que o trouxe. Exemplo: a **nota de tamanho de mercado de Recife** vem da
população em `gold.indicadores_municipio`, que vem de um fato da silver, que aponta para a resposta bruta da bronze:

```sql
SELECT r.municipio_nome, r.nota_mercado,            -- gold: nota (percentil da população no universo)
       g.populacao, g.populacao_ano,                -- gold: indicador usado na nota
       f.valor, f.flag_valor, f.bronze_id,          -- silver: fato com o id da resposta de origem
       b.fonte, b.endpoint, b.parametros, b.lote, b.url, b.ingerido_em, b.payload_hash  -- bronze: a chamada
FROM   gold.ranking_expansao              r
JOIN   gold.indicadores_municipio         g ON g.municipio_id = r.municipio_id
JOIN   silver.fato_indicador_municipal    f ON f.municipio_id = g.municipio_id
                                           AND f.indicador_id = 'populacao_estimada'
                                           AND f.ano          = g.populacao_ano
JOIN   bronze.api_resposta                b ON b.resposta_id  = f.bronze_id
WHERE  r.municipio_id = 2611606;                    -- Recife
```

Resultado real no banco: [print 21](#54-como-o-avaliador-confere-o-banco) (e a linha da bronze com o payload no print 22). O `url` reproduz a chamada original ao IBGE e o `payload` guarda o JSON que ela devolveu. O mesmo vale para os fatos macro
(`silver.fato_indicador_macro.bronze_id`). Se algo der errado nas camadas de cima, a silver e a gold são refeitas da bronze
sem chamar as APIs de novo (`python -m src.transformacao.executar`).

## 4. Dashboard

**https://radar-expansao.streamlit.app** — feito para o diretor de expansão entender em 30 segundos quais cidades
priorizar e por quê. Prints do app publicado, lendo a gold ao vivo (20/12/2026):

> **Espelho autohospedado:** https://radar-app.lovelearning.com.br (mesmo app, mesma gold) — use se o app do Streamlit Cloud estiver hibernando — ele acorda em ~30 s com o botão *Yes, get this app back up!*.

| Visão geral: semáforo e as 5 recomendadas | Mapa das 687 cidades avaliadas |
|---|---|
| ![Visão geral](docs/img/dashboard-visao-geral.png) | ![Mapa](docs/img/dashboard-mapa.png) |
| **Ranking com filtros por região, UF e população** | **Ficha do município** |
| ![Ranking](docs/img/dashboard-ranking.png) | ![Ficha do município](docs/img/dashboard-municipio.png) |
| **Momento econômico: Selic, IPCA e dólar no tempo** | **Como o ranking é calculado** |
| ![Momento econômico](docs/img/dashboard-momento-economico.png) | ![Metodologia](docs/img/dashboard-metodologia.png) |
| **Simulador de região (cidade + raio)** | |
| ![Simulador de região](docs/img/dashboard-simulador.png) | |

| Página | O que mostra | Perguntas |
|---|---|---|
| **Visão geral** | semáforo com a justificativa, as 5 recomendadas (nota, posição, população, 2 pontos fortes), por que cidades bem colocadas ficaram fora da lista e mapa do universo | P7, P8 |
| **Ranking** | tabela filtrável por região, UF, faixa de população e nome, top 10 do recorte, CSV e um simulador de pesos (só para comparar; o oficial não muda) | P2, P4, P5 |
| **Município** | nota final, posições no Brasil, na região e na UF, nota e peso de cada critério, indicadores com percentil e medianas, alertas de dado incompleto | P1, P3, P8 |
| **Simulador de região** | qualquer cidade + raio de 10 a 300 km: ranking local, população projetada e espaço estimado para novas academias | P9 |
| **Momento econômico** | Selic, IPCA (mês e 12 meses) e dólar no tempo + linha do tempo do semáforo mês a mês | P6, P7 |
| **Como o ranking é calculado** | critérios, pesos, sentido e fontes lidos da gold, regras do cálculo e do semáforo, e o caminho bronze → silver → gold com a contagem de linhas | P8 |
| Bairros *(piloto sob demanda)* | desce da cidade ao bairro (setores do Censo 2022, CNEFE e academias ativas do CNPJ da Receita Federal); é um piloto do próximo passo, calculado fora das camadas oficiais e marcado como tal na página (fora do escopo, `spec.md` §12) | — |

O app só lê e apresenta: ranking, notas, lista recomendada e semáforo vêm prontos da gold; só a distância do simulador
(haversine) é calculada no app. Leitura pela API REST com cache de 10 minutos ([`src/app/dados.py`](src/app/dados.py)).

### 4.1 Site de apoio

**https://radar-expansao.lovelearning.com.br** — página única para o diretor da rede: as 5 cidades com o motivo de cada
uma, o veredito do momento econômico (juros, inflação e dólar) e por que cidades bem colocadas ficaram fora da lista. Quem
quiser ir além segue para o dashboard. Desenho e código da versão atual: **Rodrigo Vincensi**, do squad. Código em
[`site/`](site/README.md): HTML, CSS e JavaScript puro, sem build e sem biblioteca de terceiros.

**Como os dados chegam ao site:** o site não calcula nada nem fala com o banco. Ele lê JSONs estáticos exportados da gold
por `python -m src.exportacao.exportar_site`, que:

1. lê as 7 tabelas `gold.*` e conta as linhas das três camadas;
2. roda o contrato de qualidade da gold e só grava se ele aprovar;
3. grava `site/dados/*.json` (contrato em [`site/dados/README.md`](site/dados/README.md)) e a imagem de prévia do link.

O site publicado se atualiza sozinho a partir do repositório, então nova carga + exportação = site novo, com as mesmas
cidades, frases e veredito da gold. Os mesmos JSONs são a cópia de contingência do dashboard quando a API não responde.

## 5. Automação com n8n

O n8n mantém o Radar atualizado sem ninguém mexer. Workflows exportados do servidor **sem credenciais** em
[`n8n/`](n8n/README.md). Agenda ativa, no fuso America/Sao_Paulo:

| Workflow | Agenda | O que atualiza |
|---|---|---|
| **Radar · Cenário A · diário** | todo dia 05:00 | só o BCB (Selic, dólar e IPCA mensal) + silver + gold + semáforo (~25 s): o semáforo nunca fica mais de 1 dia atrasado |
| **Radar · Cenário A** (carga completa) | segunda, quarta e sexta 06:00 | chama o container de ETL ([`n8n/disparador/`](n8n/disparador/)), que roda a carga incremental em Python do IBGE e do BCB (compara o último período salvo com o que a API tem e busca só o novo) e depois silver → gold com os testes; disparo assíncrono (202 + `job_id`, consulta a cada 30 s) |
| **Radar · Cenário A · erro** (alerta de falha, ativo) | quando um dos dois falha | *error workflow*: registra a falha em `bronze.execucao` (`recurso = 'alerta_falha'`) **e avisa no grupo do squad no Telegram** (workflow, nó, erro, horário e link da execução); testado em 20/12/2026 às 12:00 |
| **Radar · Cenário B** (demonstração) | manual | o próprio n8n chama IBGE e BCB nó a nó e grava na mesma bronze (`origem_carga = 'n8n'`), com a mesma trava e a mesma transformação |

**Os jobs não se sobrepõem:** rodam em horários diferentes (o diário leva menos de 1 minuto) e usam a mesma trava de
carga do banco (`bronze.trava_carga`, renovada a cada 60 s); se dois coincidirem, o segundo registra `ignorada_trava` e
termina sem chamar as APIs. Os dois cenários gravam na **mesma bronze** e passam pela mesma transformação; a silver não
duplica fatos quando as duas origens trazem o mesmo dado. Comparação completa em
[`spec.md`](spec.md#8-ingestão-e-automação-dois-cenários) §8.

### 5.1 Execução de ponta a ponta (servidor do projeto, 20/12/2026)

![Radar · Cenário A executado de ponta a ponta, todos os nós do caminho de sucesso em verde](docs/img/n8n/01-cenario-a-execucao-ponta-a-ponta-sucesso.jpg)

*Radar · Cenário A em 20/12/2026 às 11:32, **execução manual de demonstração** (botão *Execute workflow*, mesmo fluxo que a
agenda dispara): gatilho → saúde do container → disparo (202) → consulta do job → resultado → resumo. As execuções
**automáticas** estão na seção 5.3.*

| Gatilho: segunda, quarta e sexta, 06:00 | `GET /saude` na execução **automática** do diário (20/12 13:38:32): container livre, no commit `d54bb38` da `main` |
|---|---|
| ![Gatilho do cenário A](docs/img/n8n/02-no-gatilho-seg-qua-sex-06h.jpg) | ![Saúde do container de ETL no commit da main](docs/img/n8n/16-saude-radar-etl-commit-d54bb38.jpg) |
| **`POST /rodar/cenario-a` com a credencial *Header Auth* (só o nome aparece): job aceito com `job_id`** | **Resultado do job assíncrono: HTTP 200 e o resumo por recurso da bronze** |
| ![Disparo do cenário A](docs/img/n8n/04-no-dispara-cenario-a-202-job-id.jpg) | ![Resultado do job](docs/img/n8n/05-no-resultado-do-job-200.jpg) |
| **Resumo: `sucesso`, `com_novidade`, 14 recursos, 2 respostas novas; carga 3,9 s e silver + gold 20,2 s** | **Radar · Cenário A · diário às 11:35 (execução manual de demonstração), todos os nós em verde** |
| ![Resumo do sucesso](docs/img/n8n/06-no-resumo-do-sucesso-silver-gold.jpg) | ![Execução do job diário](docs/img/n8n/07-cenario-a-diario-execucao-sucesso.jpg) |
| **Resumo do diário: 3 séries do BCB `sem_novidade` (já atualizadas às 11:32), silver e gold recalculadas** | **Alerta de falha: registra em `bronze.execucao` e avisa no Telegram; teste controlado em 20/12 11:55, todos os nós em verde** |
| ![Resumo do job diário](docs/img/n8n/08-cenario-a-diario-resumo-bcb-silver-gold.jpg) | ![Workflow de alerta de falha com o Telegram](docs/img/n8n/11-cenario-a-erro-com-telegram-teste-ok.jpg) |
| **Nó do Telegram: a mensagem chegou ao grupo do squad (teste de 20/12 12:00); a API respondeu `ok: true` (identificadores tarjados)** | **Alerta de falha recebido no grupo do squad no Telegram (20/12 12:00; usuário do bot e link tarjados)** |
| ![Nó que avisa no Telegram](docs/img/n8n/12-no-avisa-no-telegram-tarjado.jpg) | ![Alerta de falha recebido no grupo do squad no Telegram](docs/img/n8n/13-telegram-grupo-alerta-recebido.png) |
| **Cadeia completa: um workflow de teste falha de verdade (execução 400, nó "Falha de teste") → o *error workflow* registra e avisa no grupo; a API do Telegram respondeu `ok: true` (identificadores tarjados)** | **O n8n disparou sozinho o workflow de erro após a falha de produção da execução 400 (execução 401, 12:03:40, sem o ícone de teste manual); o workflow de teste foi apagado em seguida** |
| ![Cadeia de falha até a mensagem no grupo](docs/img/n8n/14-cadeia-de-falha-mensagem-no-grupo-tarjado.jpg) | ![Workflow de erro disparado sozinho](docs/img/n8n/15-cadeia-de-falha-erro-disparado-sozinho.jpg) |

![Lista de execuções do n8n](docs/img/n8n/10-lista-de-execucoes.jpg)

*Lista de execuções: o diário (11:35) e o Cenário A (11:32) com sucesso, as duas **manuais** (ícone de teste); a versão
anterior, síncrona, com sucesso às 11:19, também manual. A linha de erro é a execução **automática** de segunda 14/12 às 06:00: o BCB respondeu HTTP 503 nas séries do dólar
(10813) e do IPCA (433). O fluxo registrou a falha em `bronze.execucao`, a gold anterior foi mantida e a carga seguinte
trouxe os dados que faltavam.*

### 5.2 Busca só o que é novo: o banco antes e depois

Retrato do banco antes (11:15) e depois (11:36) das cargas de 20/12/2026. O IBGE não tinha publicação nova, e a carga
**não baixou de novo** nenhum dado municipal; do BCB vieram só os dias que faltavam.

| Tabela | Antes (11:15) | Depois (11:36) | O que mudou |
|---|---|---|---|
| `bronze.api_resposta` | 454 | **459** | +5 respostas novas das APIs (3 na carga das 11:19, 2 na das 11:32) |
| `bronze.execucao` | 164 | **195** | +31 registros (14 + 14 recursos das duas cargas completas, 3 do diário) |
| `silver.fato_indicador_macro` | 7.656 | **7.682** | +26 observações do BCB |
| `silver.fato_indicador_municipal` | 969.202 | 969.202 | IBGE sem publicação nova (`sem_novidade`) |
| `gold.ranking_expansao` | 687 (calculada em 07/12 06:00) | 687 (calculada em **20/12 11:35**) | 687 municípios com 50 mil habitantes ou mais |
| `gold.momento_expansao` | 69 | **70** | um mês a mais na linha do tempo do semáforo |

| Referência do semáforo | Antes | Depois |
|---|---|---|
| Selic (meta) | 07/12/2026 | **20/12/2026** (13,75%) |
| Dólar (PTAX venda) | 04/12/2026 | **18/12/2026** (R$ 5,68; último fechamento antes do fim de semana) |
| IPCA | 10/2026 | **11/2026** (último mês publicado) |

Depois da carga: testes de qualidade **gold 31/31** e **silver 14/14** aprovados.

Depois desse retrato, `bronze.execucao` chegou a **202** linhas: +4 alertas de falha gravados nos testes do Telegram
(11:54 a 12:03, seção 5.1) e +3 recursos do diário automático das 13:38 (seção 5.3), sem resposta nova. As outras
contagens não mudaram; a tabela da seção 3.1 mostra a carga final.

### 5.3 Prova de que roda sozinho

**Como se distingue uma execução automática:** ela começa no horário da agenda (06:00 no completo, 05:00 no diário) e,
na lista de execuções do n8n, aparece **sem o ícone de teste** (as manuais, pelo botão *Execute workflow*, têm o ícone).
O campo `disparado_por = 'agenda_n8n'` diz só que a rodada veio do n8n; quem a iniciou, a agenda ou um clique, se vê pelo
horário. O n8n guarda o histórico por 7 dias; as rodadas mais antigas ficam em `bronze.execucao`.

| Execução automática | Workflow | Resultado |
|---|---|---|
| segunda 30/11/2026 06:00 | Radar · Cenário A | sucesso: 14 recursos, 2 respostas novas do BCB, silver e gold recalculadas |
| segunda 07/12/2026 06:00 | Radar · Cenário A | sucesso: 14 recursos, 2 respostas novas do BCB, silver e gold recalculadas |
| segunda 14/12/2026 06:00 | Radar · Cenário A | **falha tratada**: o BCB respondeu HTTP 503 no dólar e no IPCA; a falha ficou registrada e a gold anterior foi mantida |
| domingo 20/12/2026 13:38 | Radar · Cenário A · diário | sucesso (execução 402, 21,9 s): 3 séries do BCB sem publicação nova, silver, gold e semáforo recalculados, container no commit `d54bb38` |

A de 20/12 é a versão da entrega rodando pela agenda: para registrar a prova no mesmo dia, o gatilho do diário foi movido
para 13:38, publicado às 13:31 e devolvido a **todo dia 05:00** às 13:39. O Cenário A completo não foi alterado.

| Lista de execuções do diário: 13:38:32 **automática** (sem ícone de teste) × 11:35:10 manual (com o ícone) | Resumo da execução automática: `sucesso`, carga 1,4 s e transformação 20,4 s, commit `d54bb38` |
|---|---|
| ![Execução automática do diário](docs/img/n8n/17-diario-execucao-automatica-de-producao.jpg) | ![Resumo da execução automática](docs/img/n8n/18-diario-automatico-resumo-sucesso.jpg) |

Consulta que lista as rodadas no banco, com o horário de início de cada uma:

```sql
SELECT to_char(min(iniciado_em) AT TIME ZONE 'America/Sao_Paulo', 'DD/MM/YYYY HH24:MI') AS inicio,
       min(disparado_por)                                AS disparado_por,
       count(*) FILTER (WHERE recurso <> 'rodada')       AS recursos,
       string_agg(DISTINCT status, ', ')                 AS status,
       sum(respostas_novas)                              AS respostas_novas
FROM   bronze.execucao
GROUP  BY rodada_id
ORDER  BY min(iniciado_em);
```

### 5.4 Como o avaliador confere o banco

O banco é um Supabase autohospedado, sem acesso público de escrita. Quem avalia confere por três caminhos:

1. **Contagem das três camadas**, na página *Como o ranking é calculado* do dashboard (print da seção 3.1), com os mesmos
   números da tabela da seção 3.1.
2. **Prints do banco**, tirados no SQL Editor do Supabase Studio, só com leitura, depois do diário automático de 20/12/2026:

| Print 19: as 17 tabelas das camadas bronze, silver e gold com a contagem de linhas (iguais às da seção 3.1) | Print 20: as quatro rodadas **automáticas** do n8n registradas em `bronze.execucao` (as da tabela da seção 5.3) |
|---|---|
| ![Contagem de linhas das três camadas no Supabase Studio](docs/img/banco/19-studio-contagens-bronze-silver-gold.jpg) | ![Execuções automáticas do n8n no Supabase Studio](docs/img/banco/20-studio-execucoes-automaticas.jpg) |

| Print 21: rastreio de Recife, da nota de mercado na gold (98,83) até a chamada ao IBGE na bronze: população 1.588.983 (2026), fato da silver com `bronze_id` 250, endpoint, parâmetros, URL, data de ingestão e hash. Mesma consulta da seção 3.3, em formato vertical (uma linha por campo) | Print 22: a linha 250 de `bronze.api_resposta` com o payload aberto linha a linha (`jsonb_pretty`). A série vem filtrada só para Recife; o JSON original tem 25.208 bytes (24.947 caracteres) e os 185 municípios de Pernambuco |
|---|---|
| ![Rastreio de Recife da gold até a bronze no Supabase Studio](docs/img/banco/21-studio-rastreio-recife-gold-silver-bronze.jpg) | ![Linha da bronze com o payload da API do IBGE no Supabase Studio](docs/img/banco/22-studio-bronze-linha-com-payload.jpg) |

3. **As consultas**, que qualquer pessoa com acesso de leitura roda no SQL Editor. Além do rastreio da gold até a bronze
   (seção 3.3), estas geram os prints acima:

```sql
-- Print 19: tabelas das camadas bronze, silver e gold com a contagem de linhas
-- (no print, o mesmo resultado aparece formatado em colunas, uma por camada)
select table_schema as camada, table_name as tabela,
       (xpath('/row/n/text()', query_to_xml(format('select count(*) as n from %I.%I', table_schema, table_name),
                                            false, true, '')))[1]::text::bigint as linhas
from   information_schema.tables
where  table_schema in ('bronze', 'silver', 'gold') and table_type = 'BASE TABLE'
order  by 1, 2;

-- Print 20: rodadas AUTOMÁTICAS do n8n, identificadas pelo horário da agenda
-- (completo às 06:00 e o diário agendado de 20/12 às 13:38), em horário de Brasília
select to_char(min(iniciado_em) at time zone 'America/Sao_Paulo', 'DD/MM/YYYY HH24:MI') as inicio_brasilia,
       case when to_char(min(iniciado_em) at time zone 'America/Sao_Paulo', 'HH24:MI') = '06:00'
            then 'Cenário A (agenda 06:00)' else 'Cenário A · diário (agenda)' end   as workflow_n8n,
       count(*) filter (where recurso <> 'rodada')     as recursos,
       count(*) filter (where status = 'sucesso')      as com_novidade,
       count(*) filter (where status = 'sem_novidade') as sem_novidade,
       count(*) filter (where status = 'erro')         as erros,
       case when bool_or(status = 'erro')
            then 'falha tratada: BCB fora do ar (503), registrada na bronze' else 'sucesso' end as resultado
from   bronze.execucao
where  disparado_por = 'agenda_n8n'
  and (to_char(iniciado_em at time zone 'America/Sao_Paulo', 'DD/MM HH24:MI') in ('30/11 06:00', '07/12 06:00', '14/12 06:00')
       or ((iniciado_em at time zone 'America/Sao_Paulo')::date = '2026-12-20'
           and to_char(iniciado_em at time zone 'America/Sao_Paulo', 'HH24:MI') = '13:38'))
group  by date_trunc('minute', iniciado_em)
order  by min(iniciado_em);

-- Print 21: rastreio de Recife, da nota na gold até a chamada original na bronze
-- (mesma consulta da seção 3.3, apresentada em formato vertical: uma linha por campo)
with rastreio as (
  select r.municipio_nome, r.nota_mercado,
         g.populacao, g.populacao_ano,
         f.valor, f.flag_valor, f.bronze_id,
         b.fonte, b.endpoint, b.parametros, b.lote, b.url, b.ingerido_em, b.payload_hash
  from   gold.ranking_expansao            r
  join   gold.indicadores_municipio       g on g.municipio_id = r.municipio_id
  join   silver.fato_indicador_municipal  f on f.municipio_id = g.municipio_id
                                         and f.indicador_id = 'populacao_estimada'
                                         and f.ano          = g.populacao_ano
  join   bronze.api_resposta              b on b.resposta_id  = f.bronze_id
  where  r.municipio_id = 2611606                -- Recife
)
select v.ordem, v.camada, v.campo, v.valor
from   rastreio,
lateral (values
  (1,  'gold',   'municipio_nome',             municipio_nome),
  (2,  'gold',   'nota_mercado',               nota_mercado::text),
  (3,  'gold',   'populacao (indicador usado)', populacao::text),
  (4,  'gold',   'populacao_ano',              populacao_ano::text),
  (5,  'silver', 'fato.valor',                 valor::text),
  (6,  'silver', 'fato.flag_valor',            flag_valor::text),
  (7,  'silver', 'fato.bronze_id',             bronze_id::text),
  (8,  'bronze', 'fonte',                      fonte::text),
  (9,  'bronze', 'endpoint',                   endpoint::text),
  (10, 'bronze', 'parametros',                 parametros::text),
  (11, 'bronze', 'lote',                       lote::text),
  (12, 'bronze', 'url',                        url::text),
  (13, 'bronze', 'ingerido_em (Brasília)',     to_char(ingerido_em at time zone 'America/Sao_Paulo', 'DD/MM/YYYY HH24:MI:SS')),
  (14, 'bronze', 'payload_hash',               payload_hash::text)
) as v(ordem, camada, campo, valor)
order by v.ordem;

-- Print 22: a linha da bronze com o payload aberto (a resposta do IBGE que deu a população de Recife).
-- A série do payload traz os 185 municípios de PE; no print ela aparece filtrada só para Recife,
-- e o restante do JSON é o original, linha a linha (jsonb_pretty).
with b as (
  select r.*, (select s from jsonb_array_elements(r.payload->0->'resultados'->0->'series') s
               where s->'localidade'->>'id' = '2611606')                         as serie_recife,
         jsonb_array_length(r.payload->0->'resultados'->0->'series')             as municipios_no_payload
  from bronze.api_resposta r where r.resposta_id = 250
)
select ordem, campo, valor from (
  select 1 ordem, 'resposta_id' campo, resposta_id::text valor from b
  union all select 2, 'fonte · endpoint', fonte || ' · ' || endpoint from b
  union all select 3, 'ingerido_em (Brasília)', to_char(ingerido_em at time zone 'America/Sao_Paulo', 'DD/MM/YYYY HH24:MI:SS') from b
  union all select 4, 'payload (tamanho)', octet_length(payload::text) || ' bytes · ' || length(payload::text) || ' caracteres · ' || municipios_no_payload || ' municípios na série' from b
  union all select 4 + n, 'payload', replace(linha, ' ', chr(160))
  from b, regexp_split_to_table(jsonb_pretty(jsonb_set(payload, '{0,resultados,0,series}', jsonb_build_array(serie_recife))), E'\n') with ordinality as t(linha, n)
) x order by ordem;
```

### 5.5 Carga inicial completa num banco vazio

Para provar que o projeto sobe do zero, a sequência da seção 6 rodou num **Postgres 17 vazio e descartável** (container
Docker local, criado e removido no mesmo roteiro), chamando as APIs reais do IBGE e do BCB com o código da `main`, em
20/12/2026. Log completo, com horário de cada etapa: [`docs/evidencias/carga-inicial-banco-vazio.log`](docs/evidencias/carga-inicial-banco-vazio.log).

| Etapa | Comando | Resultado |
|---|---|---|
| Banco vazio | Postgres 17.12, 0 tabelas em bronze/silver/gold | ok |
| Schemas, papéis e RLS | `00_schemas_roles.sql` (como administrador) | ok |
| Estrutura das camadas | `python -m src.transformacao.criar_estrutura` | 13 arquivos SQL, 1 s |
| Carga inicial da bronze | `python -m src.ingestao.carga_inicial` | 14 recursos, 76 chamadas, **0 erro**, 69 respostas gravadas, 21 min 39 s (3 tempos esgotados do IBGE resolvidos pela nova tentativa automática) |
| Silver e gold | `python -m src.transformacao.executar` | testes **silver 14/14** e **gold 31/31** aprovados, 1 min 35 s |
| **Total** | | **23 min 28 s** |

| Camada | Linhas no banco novo |
|---|---|
| bronze | `api_resposta` 69 · `execucao` 14 · `trava_carga` 1 |
| silver | `dim_regiao` 5 · `dim_uf` 27 · `dim_municipio` 5.571 · `dim_calendario` 11.322 · `dim_indicador` 19 · `fato_indicador_municipal` 969.202 · `fato_indicador_macro` 7.682 |
| gold | `indicadores_municipio` 5.571 · `ranking_expansao` 687 · `ranking_criterio` 7 · `parametro_ranking` 18 · `contexto_macro` 144 · `momento_expansao` 70 · `momento_atual` 1 |

A silver e a gold saíram **idênticas às do banco de produção** (seção 3.1), com o mesmo top 5 (Recife 80,97; Rio de Janeiro
79,58; Cuiabá 76,84; Itajaí 76,49; Santana de Parnaíba 75,42) e o mesmo semáforo (*Esperar*). Só a bronze é menor: a de
produção guarda também as respostas das cargas incrementais e da primeira carga pelo n8n (cenário B, 368 respostas em
27/11/2026); como a bronze só recebe `INSERT`, esse histórico fica.

## 6. Como rodar o projeto

**Pré-requisitos:** Python 3.12, Git e um Postgres do Supabase (gerenciado ou autohospedado). Para a automação, n8n.

```powershell
# 1. Ambiente
git clone https://github.com/JJ-Junior/radar-expansao.git
cd radar-expansao
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env        # preencha o bloco do banco (papel etl_radar)
```

```powershell
# 2. Schemas, papéis e RLS — uma vez, como administrador do banco (ou cole o arquivo no SQL Editor do Supabase)
psql "<conexao-de-administrador>" -v ON_ERROR_STOP=1 -v senha_etl='<senha-do-etl_radar>' -f src/transformacao/sql/00_schemas_roles.sql

# 3. Tabelas, views e funções das três camadas (idempotente; roda os .sql de src/transformacao/sql/ na ordem)
python -m src.transformacao.criar_estrutura

# 4. Carga inicial da bronze: todo o histórico do IBGE e do BCB, em lotes
python -m src.ingestao.carga_inicial

# 5. Bronze → silver → gold, com os testes de qualidade de cada camada
python -m src.transformacao.executar

# 6. Dashboard
streamlit run src/app/app.py
```

Depois da primeira carga, **um comando faz tudo** (estrutura → carga incremental → silver/gold → cópia de contingência),
com relatório de cada etapa em `output/execucao.json`:

```powershell
python -m src.pipeline --modo incremental
```

Rode o `00_schemas_roles.sql` de novo depois do passo 3 para aplicar o RLS nas tabelas novas da gold. Cada fonte também
roda sozinha (`python -m src.ingestao.carga_incremental --fonte bcb`). Rodar de novo não duplica nada.

**Dashboard sem banco:** `streamlit run src/app/app.py` abre direto com a cópia de contingência em
[`site/dados/`](site/dados/README.md). Para ler a API ao vivo, preencha `SUPABASE_URL`,
`SUPABASE_ANON_KEY` e `SUPABASE_CHAVE_LEITURA` (token do papel `web_leitor`) no `.env` ou em `.streamlit/secrets.toml`
(modelo em [`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example)).

**Publicar no Streamlit Cloud:** *Create app* → repositório `JJ-Junior/radar-expansao`, arquivo `src/app/app.py`; em
*Advanced settings*, Python 3.12 e os três segredos acima. Sem o aviso "Dados de …" no topo, o app está lendo a API.
O app gratuito do Streamlit Cloud hiberna depois de um tempo sem visitas; por isso o squad mantém o mesmo app num
espelho autohospedado, https://radar-app.lovelearning.com.br (útil se o app do Streamlit Cloud estiver hibernando — ele acorda em ~30 s com o botão *Yes, get this app back up!*).

**Automação:** suba o n8n ([`n8n/compose.yml`](n8n/compose.yml)) e o container de ETL
([`n8n/disparador/`](n8n/disparador/)) na mesma rede Docker do banco, importe os workflows e crie as duas credenciais
indicadas — passo a passo em [`n8n/README.md`](n8n/README.md).

**Testes** (sem banco e sem chaves; os mesmos do CI a cada push):

```powershell
pip install pytest
python -m pytest -q tests
python -m src.transformacao.qualidade --snapshot-dir site/dados
```

**Site de apoio:** depois de uma carga, `python -m src.exportacao.exportar_site` atualiza `site/dados/`; para ver localmente,
`python -m http.server 8000 --directory site`.

## 7. Estrutura do repositório

```
radar-expansao/
├── README.md
├── prd.md                       o que o cliente quer: perguntas, critérios, pesos, escopo
├── spec.md                      como construímos: arquitetura, APIs, modelo, regras, carga
├── agents.md                    regras da casa para o assistente de IA
├── prompts/                     registro do processo com IA, etapa por etapa
├── src/
│   ├── ingestao/                APIs do IBGE e do BCB → bronze (carga inicial e incremental)
│   ├── transformacao/           bronze → silver → gold, contrato de qualidade da gold
│   │   └── sql/                 DDL e regras SQL de bronze/, silver/ e gold/ + schemas e papéis
│   ├── app/                     dashboard Streamlit (páginas em paginas/)
│   ├── exportacao/              gold → JSON do site (e contingência do app), malhas do IBGE, prévia do link
│   └── pipeline.py              orquestração ponta a ponta
├── site/                        site de apoio estático (dados/ = JSON exportados da gold + malhas do IBGE)
├── n8n/                         workflows exportados (sem credenciais), compose do n8n
│   └── disparador/              container de ETL que o n8n chama no cenário A
├── tests/                       testes automatizados (pytest)
├── docs/                        apresentação executiva (PDF) e prints do dashboard e do n8n (img/)
├── .github/workflows/           CI: segredos, lint, testes e contrato da gold
├── .streamlit/                  tema do app e modelo dos segredos
├── requirements.txt             dependências com versão fixa
├── .env.example                 modelo das variáveis (o .env nunca sobe)
└── .gitignore
```

## 8. Como eu usei IA neste projeto

O Radar foi construído com um **assistente de IA como parceiro de desenvolvimento**, num processo pensado para ser
auditável. A IA acelerou; as decisões e a revisão ficaram com o squad.

**1. Documentar antes de codar.** Os três documentos de planejamento vieram antes de qualquer código. A IA redigiu o
primeiro rascunho do `prd.md` a partir do enunciado e da escolha do cliente; o squad revisou critérios, pesos e escopo, e
cada mudança posterior de regra entrou primeiro no `prd.md`/`spec.md` (o `spec.md` passou por 15 versões até a v1.0, todas
registradas no topo do arquivo).

**2. Regras claras para a IA.** O [`agents.md`](agents.md) é o manual do assistente: ler `prd.md` e `spec.md` antes de
qualquer tarefa; nunca apagar ou atualizar respostas da bronze; nunca transformar dado na ingestão; nunca colocar chave no
código; nunca pedir tudo ao IBGE numa chamada; atualizar o `spec.md` no mesmo commit de qualquer mudança de modelo; cabeçalho
e bloco `CONFIG` padronizados em todo script. Várias regras nasceram de erros reais encontrados no caminho.

**3. Testar contra a API real, não contra a documentação.** Todo pedido de código começava com chamadas pequenas e reais.
Foi assim que apareceram as armadilhas que viraram regra: estimativa de população sem 2007, 2010, 2022 e 2023; PIB só até
2023; limite de ~100 mil valores por chamada no IBGE; `periodos/all` devolvendo 500; o BCB devolvendo 404 para "nada novo"
e 304 vazio em certas janelas.

**4. Trabalho em frentes, com um coordenador.** Uma conversa principal com o assistente coordenava o projeto e repassava
tarefas fechadas a conversas separadas por frente (pipeline e n8n, dashboard, infraestrutura, documentação), cada uma com o
mesmo `agents.md` e um escopo de arquivos próprio. Cada frente devolvia um relatório; o squad conferia o resultado antes de
seguir.

**5. Revisão humana e revisão independente.** O código entrou por pull request com revisão de outro membro do squad. O
`spec.md` também passou por uma revisão feita por revisores de IA que não participaram da escrita e só liam o documento —
ela expôs inconsistências entre seções que viraram cinco tarefas da versão 0.15.

**6. Registro de cada etapa.** A pasta [`prompts/`](prompts/README.md) guarda, para as etapas 1 a 8, o pedido, o contexto
fornecido, o que a IA entregou e — a parte mais importante — **o que foi ajustado**. Alguns exemplos:

| O que a IA propôs | O que o squad mudou |
|---|---|
| crescimento da população a partir da estimativa de 2021 | a estimativa de 2021 (213,3 mi) é maior que o Censo 2022 (203,1 mi), quebra metodológica: a base virou o Censo 2022 |
| pessoal ocupado por CNAE como critério | descartado: sigilo ("X") em cerca de 2.500 municípios |
| mapa do dashboard com fundo de mapa da internet | não carregou no Plotly do Streamlit; trocado pelas divisas das UFs desenhadas da malha do IBGE, sem rede externa |
| cenário B baixando todo o histórico por ano × UF | milhares de chamadas e memória demais no n8n: o B ficou com os anos recentes e o histórico com o Python |
| teste de "100% dos fatos casando com municípios" | redundante com a chave estrangeira; o teste útil virou "nenhum município da bronze sem par na dimensão" |
| DDL da gold com `ALTER TABLE` antes do `CREATE TABLE` | quebraria um banco novo; corrigido e conferido no resto do SQL |

**7. A responsabilidade é nossa.** Nada foi aceito sem revisão: os números da silver foram conferidos contra chamadas diretas
à API (população 2024 de 212.583.750, Censo 2022 de 203.080.756, 65.346 academias em 2024), e a gold só publica se os testes
de qualidade passarem. Nenhuma credencial passou pela IA ou entrou no repositório: segredos ficam no `.env`, nos *Secrets* do
Streamlit e nas credenciais do n8n, e o CI procura segredos versionados a cada push.

## 9. Fontes de dados

- **IBGE** — API de Localidades e API de Agregados v3 (`servicodados.ibge.gov.br`): estimativas de população (6579), Censo
  2022 (4714 e 10295), PIB dos Municípios (5938), IPCA (7060) e Cadastro Central de Empresas (9418 e 9509); API de Malhas.
- **Banco Central do Brasil** — SGS (`api.bcb.gov.br`): meta da Selic (432), dólar (10813) e IPCA mensal (433).

## 10. Squad

**DROP Database — Squad #21001**: José Martins (Junior) · Marco Pereira · Mario Castilho · Rodrigo Oliveira · Rodrigo Vincensi.
Site de apoio: Rodrigo Vincensi.
