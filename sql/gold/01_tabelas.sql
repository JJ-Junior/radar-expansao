-- =============================================================================
-- RADAR DE EXPANSAO - ETAPA 5: CAMADA GOLD · 01_tabelas.sql
-- =============================================================================
-- Tabelas de consumo. Cada uma responde a perguntas do prd.md (P1 a P8),
-- anotadas no comentario da tabela. A gold e recalculada inteira por
-- gold.atualizar() (02_atualizar_gold.sql).
-- Rodar como etl_radar (python -m src.transformacao.criar_estrutura). Idempotente.
-- =============================================================================

-- P1, P3, P4: uma linha por municipio com os indicadores do "fator onde" -------
CREATE TABLE IF NOT EXISTS gold.indicadores_municipio (
    municipio_id              integer       PRIMARY KEY,
    municipio_nome            text          NOT NULL,
    uf_sigla                  char(2)       NOT NULL,
    regiao_sigla              char(2)       NOT NULL,
    regiao_imediata_id        integer,
    regiao_imediata_nome      text,
    populacao                 integer,          -- estimativa mais recente (IBGE 6579)
    populacao_ano             smallint,
    populacao_censo_2022      integer,          -- IBGE 4714
    crescimento_pop_aa        numeric(7,4),     -- CAGR Censo 2022 -> populacao_ano (fracao: 0.0123 = 1,23% a.a.)
    pib_mil_reais             numeric,          -- PIB do ultimo ano disponivel (IBGE 5938)
    pib_ano                   smallint,
    pib_per_capita            numeric(12,2),    -- R$ por habitante no pib_ano
    pib_per_capita_tendencia  numeric(7,4),     -- CAGR do PIB per capita: 1o -> ultimo ano da janela de 5 anos
    tendencia_ano_inicial     smallint,         -- 1o ano da janela (ex.: 2019)
    renda_dom_per_capita      numeric(10,2),    -- R$/mes, Censo 2022 (IBGE 10295)
    renda_ano                 smallint,
    academias_qtd             integer,          -- empresas CNAE 93.13-1 (IBGE 9418); "-" da fonte = 0
    academias_ano             smallint,
    academias_por_10mil_hab   numeric(8,3),     -- academias / populacao do mesmo ano x 10.000
    salario_medio             numeric(10,2),    -- R$/mes (IBGE 9509)
    salario_ano               smallint,
    atualizado_em             timestamptz   NOT NULL DEFAULT now()
);
COMMENT ON TABLE gold.indicadores_municipio IS
    'P1, P3, P4: indicadores de cada municipio (populacao, crescimento, PIB, PIB per capita, renda, academias, salario).';

-- P8: criterios, pesos, sentido e fonte (metodologia do ranking) ----------------
CREATE TABLE IF NOT EXISTS gold.ranking_criterio (
    criterio      text          PRIMARY KEY,   -- a nota fica em ranking_expansao.nota_<criterio>
    grupo         text          NOT NULL,      -- criterio do prd (riqueza agrupa nivel + tendencia)
    descricao     text          NOT NULL,
    fonte         text          NOT NULL,
    peso          numeric(4,3)  NOT NULL CHECK (peso > 0 AND peso <= 1),
    sentido       text          NOT NULL CHECK (sentido IN ('maior_melhor', 'menor_melhor')),
    ordem         smallint      NOT NULL,
    versao_pesos  text          NOT NULL
);
COMMENT ON TABLE gold.ranking_criterio IS
    'P8: criterios e pesos do ranking (prd.md, secao 4), para explicar o calculo no dashboard.';

INSERT INTO gold.ranking_criterio (criterio, grupo, descricao, fonte, peso, sentido, ordem, versao_pesos) VALUES
    ('mercado', 'mercado', 'Tamanho de mercado: populacao estimada mais recente',
     'IBGE 6579', 0.250, 'maior_melhor', 1, 'prd-v0.4'),
    ('poder_compra', 'poder_compra', 'Poder de compra: renda domiciliar per capita media (Censo 2022)',
     'IBGE 10295', 0.250, 'maior_melhor', 2, 'prd-v0.4'),
    ('espaco_competitivo', 'espaco_competitivo',
     'Espaco competitivo: academias (CNAE 93.13-1) por 10 mil habitantes, limitado aos percentis 5% e 95%',
     'IBGE 9418 / 6579', 0.200, 'menor_melhor', 3, 'prd-v0.4'),
    ('crescimento', 'crescimento', 'Crescimento: taxa anual da populacao desde o Censo 2022',
     'IBGE 4714 / 6579', 0.150, 'maior_melhor', 4, 'prd-v0.4'),
    ('riqueza_nivel', 'riqueza', 'Riqueza local (nivel): PIB per capita do ultimo ano',
     'IBGE 5938 / 6579', 0.050, 'maior_melhor', 5, 'prd-v0.4'),
    ('riqueza_tendencia', 'riqueza', 'Riqueza local (tendencia): taxa media anual (CAGR) do PIB per capita em 5 anos',
     'IBGE 5938 / 6579', 0.050, 'maior_melhor', 6, 'prd-v0.4'),
    ('mercado_formal', 'mercado_formal', 'Mercado formal: salario medio mensal',
     'IBGE 9509', 0.050, 'maior_melhor', 7, 'prd-v0.4')
ON CONFLICT (criterio) DO UPDATE SET
    grupo = EXCLUDED.grupo, descricao = EXCLUDED.descricao, fonte = EXCLUDED.fonte, peso = EXCLUDED.peso,
    sentido = EXCLUDED.sentido, ordem = EXCLUDED.ordem, versao_pesos = EXCLUDED.versao_pesos;

-- P8: parametros da recomendacao das 5 unidades (lugar unico para ajusta-los) ---
CREATE TABLE IF NOT EXISTS gold.parametro_ranking (
    parametro     text          PRIMARY KEY,
    valor         numeric       NOT NULL,
    descricao     text          NOT NULL,
    versao_pesos  text          NOT NULL
);
COMMENT ON TABLE gold.parametro_ranking IS
    'P7, P8, P9: parametros do ranking, das recomendadas, das estimativas e do semaforo; lidos por gold.atualizar().';

INSERT INTO gold.parametro_ranking (parametro, valor, descricao, versao_pesos) VALUES
    ('unidades_recomendadas', 5,
     'Quantidade de cidades na lista de unidades recomendadas (no maximo uma por regiao imediata)', 'prd-v0.4'),
    ('nota_minima_poder_compra', 50,
     'Trava de renda: so entra na lista de recomendadas quem tem nota de poder de compra >= este valor (percentil 50 do universo)',
     'prd-v0.4'),
    ('ano_projecao_populacao', 2028,
     'Estimativa: ano da populacao projetada (populacao atual x (1 + crescimento anual) ^ anos ate la)', 'prd-v0.5'),
    ('faixas_renda_referencia', 5,
     'Estimativa: faixas de renda (quintis do universo) usadas na densidade de referencia de academias', 'prd-v0.5'),
    ('semaforo_janela_dias', 30,
     'Semaforo: janela movel (dias corridos) para cambio e juros, ate o ultimo fechamento do BCB', 'prd-v0.6'),
    ('semaforo_alerta_cambio_30d_pct', 5,
     'Semaforo: alta da media do dolar nos ultimos 30 dias contra os 30 dias anteriores que impede o sinal verde (%)', 'prd-v0.6'),
    ('semaforo_limiar_selic_pp', 0.5,
     'Semaforo: variacao da meta da Selic em 12 meses que muda o sinal de juros (pontos percentuais)', 'prd-v0.6'),
    ('semaforo_teto_ipca_pct', 4.5,
     'Semaforo: teto do IPCA acumulado em 12 meses (%)', 'prd-v0.6'),
    ('semaforo_limiar_dolar_12m_pct', 10,
     'Semaforo: alta da media do dolar em 12 meses acima da qual o sinal de cambio e vermelho (%)', 'prd-v0.6'),
    ('semaforo_meses_tendencia_ipca', 3,
     'Semaforo: IPCA 12m comparado com o de N meses antes para dizer se esta desacelerando', 'prd-v0.6'),
    ('idade_maxima_gold_dias', 3,
     'Sentinela de idade: idade maxima (dias) da gold antes do dashboard alertar que o pipeline pode estar parado; o job diario a mantem em ~1 dia',
     'prd-v0.8'),
    ('persistencia_janela_curta_dias', 30,
     'Persistencia: janela curta (dias corridos) das series diarias, ate a data de referencia', 'prd-v0.8'),
    ('persistencia_janela_longa_dias', 365,
     'Persistencia: janela longa (dias corridos) das series diarias; a direcao longa compara com a janela longa anterior', 'prd-v0.8'),
    ('persistencia_janela_curta_meses', 3,
     'Persistencia: janela curta (meses) do IPCA mensal', 'prd-v0.8'),
    ('persistencia_janela_longa_meses', 12,
     'Persistencia: janela longa (meses) do IPCA mensal', 'prd-v0.8'),
    ('persistencia_limiar_transitorio_pct', 5,
     'Persistencia: variacao (%) abaixo da qual a direcao e estavel; mesmo limiar do alerta de cambio v0.6', 'prd-v0.8'),
    ('persistencia_cobertura_minima_pct', 80,
     'Persistencia: cobertura minima (%) de observacoes na janela longa; abaixo disso, dados_insuficientes e escore nulo', 'prd-v0.8'),
    ('persistencia_blocos', 12,
     'Persistencia: blocos da janela longa usados no escore (% de blocos cuja direcao concorda com a direcao longa)', 'prd-v0.8')
ON CONFLICT (parametro) DO UPDATE SET
    valor = EXCLUDED.valor, descricao = EXCLUDED.descricao, versao_pesos = EXCLUDED.versao_pesos;

-- P2, P5, P8: ranking do cliente ----------------------------------------------
CREATE TABLE IF NOT EXISTS gold.ranking_expansao (
    municipio_id              integer       PRIMARY KEY,
    municipio_nome            text          NOT NULL,
    uf_sigla                  char(2)       NOT NULL,
    regiao_sigla              char(2)       NOT NULL,
    regiao_imediata_id        integer       NOT NULL,
    regiao_imediata_nome      text          NOT NULL,
    populacao                 integer       NOT NULL,
    nota_mercado              numeric(5,2),
    nota_poder_compra         numeric(5,2),
    nota_espaco_competitivo   numeric(5,2),
    nota_crescimento          numeric(5,2),
    nota_riqueza_nivel        numeric(5,2),
    nota_riqueza_tendencia    numeric(5,2),
    nota_riqueza              numeric(5,2),     -- media ponderada de nivel e tendencia (visao do criterio do prd)
    nota_mercado_formal       numeric(5,2),
    nota_final                numeric(5,2)  NOT NULL,
    posicao_brasil            integer       NOT NULL,
    posicao_regiao            integer       NOT NULL,
    posicao_uf                integer       NOT NULL,
    dados_incompletos         boolean       NOT NULL DEFAULT false,  -- faltou criterio: peso redistribuido
    criterios_ausentes        text[],
    peso_considerado          numeric(4,3)  NOT NULL,                -- soma dos pesos disponiveis (1.000 = completo)
    verificar_concorrencia    boolean       NOT NULL DEFAULT false,  -- zero academias registradas: checar no local
    elegivel_recomendacao     boolean       NOT NULL DEFAULT false,  -- passa na trava de renda (parametro_ranking)
    recomendado_top5          boolean       NOT NULL DEFAULT false,  -- lista das 5 unidades recomendadas (P8)
    ordem_recomendacao        smallint,                              -- 1 a 5
    versao_pesos              text          NOT NULL,
    calculado_em              timestamptz   NOT NULL DEFAULT now()
);
COMMENT ON TABLE gold.ranking_expansao IS
    'P2, P5, P8: ranking dos municipios com 50 mil habitantes ou mais, notas por criterio, nota final e as 5 recomendadas.';

-- coluna criada depois da primeira versao da tabela (bancos ja existentes)
ALTER TABLE gold.ranking_expansao
    ADD COLUMN IF NOT EXISTS elegivel_recomendacao boolean NOT NULL DEFAULT false;

-- P9 (simulador de regiao): coordenadas e estimativas -------------------------
-- Colunas acrescentadas depois da primeira versao das tabelas (bancos ja existentes).
ALTER TABLE gold.indicadores_municipio
    ADD COLUMN IF NOT EXISTS latitude              numeric(9,6),   -- centroide (API de Malhas do IBGE)
    ADD COLUMN IF NOT EXISTS longitude             numeric(9,6),
    ADD COLUMN IF NOT EXISTS faixa_renda           smallint,       -- 1 (renda mais baixa) a 5: quintis da renda do universo
    ADD COLUMN IF NOT EXISTS populacao_projetada   integer,        -- ESTIMATIVA para ano_projecao
    ADD COLUMN IF NOT EXISTS ano_projecao          smallint,
    ADD COLUMN IF NOT EXISTS densidade_referencia  numeric(8,3),   -- mediana de academias/10 mil hab. da faixa de renda
    ADD COLUMN IF NOT EXISTS lacuna_academias      integer,        -- ESTIMATIVA: + espaco para novas; - saturado
    ADD COLUMN IF NOT EXISTS estimativa            text;           -- aviso: estimativa simples, nao previsao garantida

ALTER TABLE gold.ranking_expansao
    ADD COLUMN IF NOT EXISTS latitude   numeric(9,6),
    ADD COLUMN IF NOT EXISTS longitude  numeric(9,6);

-- P7: o momento atual (uma linha), com as datas e os valores de cada sinal ------
CREATE TABLE IF NOT EXISTS gold.momento_atual (
    momento_id                    smallint      PRIMARY KEY DEFAULT 1 CHECK (momento_id = 1),
    mes                           date          NOT NULL,     -- mes do ultimo fechamento do dolar
    janela_dias                   smallint      NOT NULL,
    ref_juros                     date          NOT NULL,     -- dia da meta da Selic usada
    ref_cambio                    date          NOT NULL,     -- ultimo fechamento do dolar
    ref_inflacao                  date          NOT NULL,     -- mes do IPCA usado (ultimo publicado)
    selic_meta                    numeric(6,2),
    selic_meta_12m_antes          numeric(6,2),
    selic_var_12m_pp              numeric(6,2),
    dolar_ultimo                  numeric(8,4),
    dolar_media_janela            numeric(8,4),               -- media dos ultimos N dias ate ref_cambio
    dolar_media_janela_12m_antes  numeric(8,4),               -- mesma janela 12 meses antes
    dolar_var_12m_pct             numeric(7,2),
    dolar_media_janela_anterior   numeric(8,4),               -- os N dias anteriores a janela
    dolar_var_janela_pct          numeric(7,2),               -- variacao de curto prazo
    alerta_cambio_curto_prazo     boolean       NOT NULL,
    ipca_12m                      numeric(6,2),
    ipca_12m_meses_antes          numeric(6,2),
    ipca_desacelerando            boolean,
    sinal_juros                   text          NOT NULL CHECK (sinal_juros IN ('verde', 'amarelo', 'vermelho')),
    sinal_inflacao                text          NOT NULL CHECK (sinal_inflacao IN ('verde', 'amarelo', 'vermelho')),
    sinal_cambio                  text          NOT NULL CHECK (sinal_cambio IN ('verde', 'amarelo', 'vermelho')),
    pontuacao                     smallint      NOT NULL,
    recomendacao                  text          NOT NULL,
    justificativa                 text          NOT NULL,
    atualizado_em                 timestamptz   NOT NULL DEFAULT now()
);
COMMENT ON TABLE gold.momento_atual IS
    'P7: semaforo do momento atual - cambio e juros pela janela movel ate o ultimo fechamento, inflacao pelo ultimo IPCA.';

-- Persistencia x transitorio (v0.15, prd 5.2): colunas informativas por sinal ---
-- Nao mudam o semaforo nem os pesos; calculadas por gold.persistencia() (spec 5.5).
-- DEFAULT so para o ALTER em banco com dados; gold.atualizar() sempre preenche.
ALTER TABLE gold.momento_atual
    ADD COLUMN IF NOT EXISTS selic_classificacao        text NOT NULL DEFAULT 'dados_insuficientes',
    ADD COLUMN IF NOT EXISTS selic_escore_persistencia  numeric(5,1),   -- 0-100; nulo sse dados_insuficientes
    ADD COLUMN IF NOT EXISTS selic_direcao_longa        text,           -- alta | queda | estavel
    ADD COLUMN IF NOT EXISTS selic_direcao_curta        text,
    ADD COLUMN IF NOT EXISTS selic_cobertura_pct        numeric(5,1) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS dolar_classificacao        text NOT NULL DEFAULT 'dados_insuficientes',
    ADD COLUMN IF NOT EXISTS dolar_escore_persistencia  numeric(5,1),
    ADD COLUMN IF NOT EXISTS dolar_direcao_longa        text,
    ADD COLUMN IF NOT EXISTS dolar_direcao_curta        text,
    ADD COLUMN IF NOT EXISTS dolar_cobertura_pct        numeric(5,1) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS ipca_classificacao         text NOT NULL DEFAULT 'dados_insuficientes',
    ADD COLUMN IF NOT EXISTS ipca_escore_persistencia   numeric(5,1),
    ADD COLUMN IF NOT EXISTS ipca_direcao_longa         text,
    ADD COLUMN IF NOT EXISTS ipca_direcao_curta         text,
    ADD COLUMN IF NOT EXISTS ipca_cobertura_pct         numeric(5,1) NOT NULL DEFAULT 0;

COMMENT ON TABLE gold.indicadores_municipio IS
    'P1, P3, P4, P9: indicadores de cada municipio, coordenadas e estimativas (populacao projetada e lacuna de academias).';

-- P6: evolucao mensal do cenario economico ------------------------------------
CREATE TABLE IF NOT EXISTS gold.contexto_macro (
    mes                date          PRIMARY KEY,  -- 1o dia do mes
    mes_parcial        boolean       NOT NULL DEFAULT false,  -- mes corrente, ainda em andamento
    selic_meta         numeric(6,2),               -- % a.a., meta vigente no ultimo dia com dado no mes (BCB 432)
    selic_var_12m_pp   numeric(6,2),               -- pontos percentuais contra 12 meses antes
    dolar_medio        numeric(8,4),               -- R$, media dos dias uteis do mes (BCB 10813)
    dolar_var_12m_pct  numeric(7,2),               -- % contra 12 meses antes
    ipca_mensal        numeric(6,2),               -- % (IBGE 7060/63)
    ipca_12m           numeric(6,2),               -- % (IBGE 7060/2265)
    atualizado_em      timestamptz   NOT NULL DEFAULT now()
);
COMMENT ON TABLE gold.contexto_macro IS
    'P6: Selic, dolar e IPCA mes a mes, com variacoes em 12 meses.';

-- P6, P7: ultimo fechamento diario e referencias do semaforo -------------------
-- (depois do CREATE: num banco novo a tabela precisa existir antes do ALTER)
ALTER TABLE gold.contexto_macro
    ADD COLUMN IF NOT EXISTS selic_ultima_data    date,          -- dia da meta usada no mes
    ADD COLUMN IF NOT EXISTS dolar_ultimo         numeric(8,4),  -- ultimo fechamento do dolar no mes
    ADD COLUMN IF NOT EXISTS dolar_ultimo_data    date,
    ADD COLUMN IF NOT EXISTS dolar_var_1m_pct     numeric(7,2);  -- media do mes x media do mes anterior (%)

-- Persistencia x transitorio (v0.15, prd 5.2): mesmas colunas do momento_atual,
-- ancoradas no ultimo dia com dado de cada mes (spec 5.5).
ALTER TABLE gold.contexto_macro
    ADD COLUMN IF NOT EXISTS selic_classificacao        text NOT NULL DEFAULT 'dados_insuficientes',
    ADD COLUMN IF NOT EXISTS selic_escore_persistencia  numeric(5,1),
    ADD COLUMN IF NOT EXISTS selic_direcao_longa        text,
    ADD COLUMN IF NOT EXISTS selic_direcao_curta        text,
    ADD COLUMN IF NOT EXISTS selic_cobertura_pct        numeric(5,1) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS dolar_classificacao        text NOT NULL DEFAULT 'dados_insuficientes',
    ADD COLUMN IF NOT EXISTS dolar_escore_persistencia  numeric(5,1),
    ADD COLUMN IF NOT EXISTS dolar_direcao_longa        text,
    ADD COLUMN IF NOT EXISTS dolar_direcao_curta        text,
    ADD COLUMN IF NOT EXISTS dolar_cobertura_pct        numeric(5,1) NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS ipca_classificacao         text NOT NULL DEFAULT 'dados_insuficientes',
    ADD COLUMN IF NOT EXISTS ipca_escore_persistencia   numeric(5,1),
    ADD COLUMN IF NOT EXISTS ipca_direcao_longa         text,
    ADD COLUMN IF NOT EXISTS ipca_direcao_curta         text,
    ADD COLUMN IF NOT EXISTS ipca_cobertura_pct         numeric(5,1) NOT NULL DEFAULT 0;

-- P7: "fator quando" (uma linha por mes com os tres sinais) --------------------
CREATE TABLE IF NOT EXISTS gold.momento_expansao (
    mes             date          PRIMARY KEY,
    sinal_juros     text          NOT NULL CHECK (sinal_juros IN ('verde', 'amarelo', 'vermelho')),
    sinal_inflacao  text          NOT NULL CHECK (sinal_inflacao IN ('verde', 'amarelo', 'vermelho')),
    sinal_cambio    text          NOT NULL CHECK (sinal_cambio IN ('verde', 'amarelo', 'vermelho')),
    pontuacao       smallint      NOT NULL,       -- verde = +1, amarelo = 0, vermelho = -1
    recomendacao    text          NOT NULL CHECK (recomendacao IN ('Expandir agora', 'Expandir com cautela', 'Esperar')),
    justificativa   text          NOT NULL,       -- frase pronta para o dashboard
    atualizado_em   timestamptz   NOT NULL DEFAULT now()
);
COMMENT ON TABLE gold.momento_expansao IS
    'P7: semaforo de juros, inflacao e cambio e a recomendacao expandir agora / com cautela / esperar.';

-- (depois do CREATE: num banco novo a tabela precisa existir antes do ALTER)
ALTER TABLE gold.momento_expansao
    ADD COLUMN IF NOT EXISTS mes_parcial   boolean NOT NULL DEFAULT false,  -- mes corrente, calculado pela janela movel
    ADD COLUMN IF NOT EXISTS ref_juros     date,      -- dia da meta da Selic usada
    ADD COLUMN IF NOT EXISTS ref_cambio    date,      -- ultimo fechamento do dolar usado
    ADD COLUMN IF NOT EXISTS ref_inflacao  date;      -- mes do IPCA usado
