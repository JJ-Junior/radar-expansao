-- =============================================================================
-- RADAR DE EXPANSAO - ETAPA 5: CAMADA GOLD · 03_testes_qualidade.sql
-- =============================================================================
-- gold.vw_rastreio_exemplo : um numero da gold seguido ate a resposta da bronze
-- gold.vw_testes_qualidade : testes do "pronto quando" da gold (esperado x obtido)
-- As duas views sao internas: o papel de leitura da API nao as enxerga (04_permissoes.sql).
-- Rodar como etl_radar. Idempotente.
-- =============================================================================

-- Rastreio: academias do 1o colocado do ranking, da gold ate o JSON da bronze --
CREATE OR REPLACE VIEW gold.vw_rastreio_exemplo AS
WITH alvo AS (
    SELECT r.municipio_id, r.municipio_nome, r.uf_sigla, i.academias_qtd, i.academias_ano
      FROM gold.ranking_expansao AS r
      JOIN gold.indicadores_municipio AS i USING (municipio_id)
     WHERE r.posicao_brasil = 1
),
silver_fato AS (
    SELECT f.municipio_id, f.valor, f.flag_valor, f.bronze_id
      FROM silver.fato_indicador_municipal AS f
      JOIN alvo AS a ON a.municipio_id = f.municipio_id
     WHERE f.indicador_id = 'academias_qtd' AND f.ano = a.academias_ano
),
bronze_valor AS (   -- o valor lido direto do JSON original
    SELECT b.resposta_id, b.recurso, b.lote, b.url, b.ingerido_em,
           s -> 'serie' ->> (a.academias_ano::text) AS valor_no_json
      FROM silver_fato AS sf
      JOIN alvo AS a ON a.municipio_id = sf.municipio_id
      JOIN bronze.api_resposta AS b ON b.resposta_id = sf.bronze_id
      CROSS JOIN LATERAL jsonb_array_elements(b.payload) AS var
      CROSS JOIN LATERAL jsonb_array_elements(var -> 'resultados') AS res
      CROSS JOIN LATERAL jsonb_array_elements(res -> 'series') AS s
     WHERE s -> 'localidade' ->> 'id' = a.municipio_id::text
)
SELECT a.municipio_id, a.municipio_nome, a.uf_sigla,
       'academias_qtd'::text  AS indicador,
       a.academias_ano        AS ano,
       a.academias_qtd        AS valor_gold,
       sf.valor               AS valor_silver,
       sf.flag_valor          AS flag_silver,
       sf.bronze_id,
       bv.recurso             AS recurso_bronze,
       bv.lote                AS lote_bronze,
       bv.valor_no_json       AS valor_bronze_json,
       bv.url                 AS url_api,
       bv.ingerido_em
  FROM alvo AS a
  LEFT JOIN silver_fato AS sf ON sf.municipio_id = a.municipio_id
  LEFT JOIN bronze_valor AS bv ON bv.resposta_id = sf.bronze_id;

COMMENT ON VIEW gold.vw_rastreio_exemplo IS
    'Rastreio de um numero da gold (academias do 1o colocado) ate a resposta original na bronze.';

-- Testes de qualidade da gold ----------------------------------------------
CREATE OR REPLACE VIEW gold.vw_testes_qualidade AS
WITH
universo AS (SELECT count(*) AS n FROM gold.indicadores_municipio WHERE populacao >= 50000),
notas AS (
    SELECT unnest(ARRAY[nota_mercado, nota_poder_compra, nota_espaco_competitivo, nota_crescimento,
                        nota_riqueza_nivel, nota_riqueza_tendencia, nota_riqueza, nota_mercado_formal,
                        nota_final]) AS nota
      FROM gold.ranking_expansao
),
ultimo_mes_silver AS (
    SELECT to_char(max(data), 'YYYY-MM') AS mes
      FROM silver.fato_indicador_macro
     WHERE indicador_id IN ('selic_meta', 'dolar_venda', 'ipca_mensal', 'ipca_12m') AND valor IS NOT NULL
),
ultimo_mes_ipca AS (
    SELECT to_char(max(mes), 'YYYY-MM') AS mes FROM gold.contexto_macro WHERE ipca_12m IS NOT NULL
),
rastreio AS (SELECT * FROM gold.vw_rastreio_exemplo),
-- persistencia x transitorio (v0.15): os 3 sinais das duas tabelas num lugar so
persistencia AS (
    SELECT 'contexto_macro'::text AS origem, c.mes::text AS referencia,
           s.sinal, s.classificacao, s.escore, s.dir_longa, s.dir_curta, s.cobertura
      FROM gold.contexto_macro AS c
      CROSS JOIN LATERAL (VALUES
          ('selic', c.selic_classificacao, c.selic_escore_persistencia, c.selic_direcao_longa, c.selic_direcao_curta, c.selic_cobertura_pct),
          ('dolar', c.dolar_classificacao, c.dolar_escore_persistencia, c.dolar_direcao_longa, c.dolar_direcao_curta, c.dolar_cobertura_pct),
          ('ipca',  c.ipca_classificacao,  c.ipca_escore_persistencia,  c.ipca_direcao_longa,  c.ipca_direcao_curta,  c.ipca_cobertura_pct)
      ) AS s(sinal, classificacao, escore, dir_longa, dir_curta, cobertura)
    UNION ALL
    SELECT 'momento_atual', a.mes::text,
           s.sinal, s.classificacao, s.escore, s.dir_longa, s.dir_curta, s.cobertura
      FROM gold.momento_atual AS a
      CROSS JOIN LATERAL (VALUES
          ('selic', a.selic_classificacao, a.selic_escore_persistencia, a.selic_direcao_longa, a.selic_direcao_curta, a.selic_cobertura_pct),
          ('dolar', a.dolar_classificacao, a.dolar_escore_persistencia, a.dolar_direcao_longa, a.dolar_direcao_curta, a.dolar_cobertura_pct),
          ('ipca',  a.ipca_classificacao,  a.ipca_escore_persistencia,  a.ipca_direcao_longa,  a.ipca_direcao_curta,  a.ipca_cobertura_pct)
      ) AS s(sinal, classificacao, escore, dir_longa, dir_curta, cobertura)
),
testes (ordem, teste, esperado, obtido) AS (
    SELECT 1, 'soma dos pesos dos criterios', '1.000',
           (SELECT to_char(sum(peso), 'FM0.000') FROM gold.ranking_criterio)
    UNION ALL
    SELECT 2, 'municipios do universo (>= 50 mil hab.) no ranking',
           (SELECT n::text FROM universo), (SELECT count(*)::text FROM gold.ranking_expansao)
    UNION ALL
    SELECT 3, 'municipios do ranking sem nota final', '0',
           (SELECT count(*)::text FROM gold.ranking_expansao WHERE nota_final IS NULL)
    UNION ALL
    SELECT 4, 'notas fora do intervalo 0-100', '0',
           (SELECT count(*)::text FROM notas WHERE nota < 0 OR nota > 100)
    UNION ALL
    SELECT 5, 'peso considerado fora de (0, 1]', '0',
           (SELECT count(*)::text FROM gold.ranking_expansao WHERE peso_considerado <= 0 OR peso_considerado > 1)
    UNION ALL
    SELECT 6, 'dados incompletos coerentes com o peso considerado', '0',
           (SELECT count(*)::text FROM gold.ranking_expansao
             WHERE dados_incompletos <> (peso_considerado < 1) OR dados_incompletos <> (criterios_ausentes IS NOT NULL))
    UNION ALL
    SELECT 7, 'posicoes no Brasil unicas e sem buraco',
           (SELECT count(*)::text FROM gold.ranking_expansao),
           (SELECT count(DISTINCT posicao_brasil)::text FROM gold.ranking_expansao
             WHERE posicao_brasil BETWEEN 1 AND (SELECT count(*) FROM gold.ranking_expansao))
    UNION ALL
    SELECT 8, 'unidades recomendadas (top 5)',
           (SELECT valor::int::text FROM gold.parametro_ranking WHERE parametro = 'unidades_recomendadas'),
           (SELECT count(*)::text FROM gold.ranking_expansao WHERE recomendado_top5)
    UNION ALL
    SELECT 9, 'regioes imediatas diferentes entre as recomendadas',
           (SELECT count(*)::text FROM gold.ranking_expansao WHERE recomendado_top5),
           (SELECT count(DISTINCT regiao_imediata_id)::text FROM gold.ranking_expansao WHERE recomendado_top5)
    UNION ALL
    SELECT 10, 'cidades sem academia marcadas para verificar concorrencia',
           (SELECT count(*)::text FROM gold.indicadores_municipio WHERE populacao >= 50000 AND academias_qtd = 0),
           (SELECT count(*)::text FROM gold.ranking_expansao WHERE verificar_concorrencia)
    UNION ALL
    SELECT 11, 'contexto macro ate o ultimo mes com dado na silver',
           (SELECT mes FROM ultimo_mes_silver), (SELECT to_char(max(mes), 'YYYY-MM') FROM gold.contexto_macro)
    UNION ALL
    SELECT 12, 'semaforo historico ate o mes do ultimo fechamento do dolar',
           (SELECT to_char(max(data), 'YYYY-MM') FROM silver.fato_indicador_macro
             WHERE indicador_id = 'dolar_venda' AND valor IS NOT NULL),
           (SELECT to_char(max(mes), 'YYYY-MM') FROM gold.momento_expansao)
    UNION ALL
    SELECT 13, 'rastreio gold -> silver -> bronze (academias do 1o colocado)',
           'iguais',
           (SELECT CASE WHEN valor_gold IS NOT NULL
                         AND valor_gold = coalesce(valor_silver, 0)
                         AND bronze_id IS NOT NULL
                         AND coalesce(nullif(valor_bronze_json, '-'), '0')::numeric = valor_gold
                        THEN 'iguais' ELSE 'divergente' END
              FROM rastreio LIMIT 1)
    UNION ALL
    SELECT 14, 'recomendadas abaixo da trava de renda (nota de poder de compra)', '0',
           (SELECT count(*)::text FROM gold.ranking_expansao AS r
             WHERE r.recomendado_top5
               AND NOT coalesce(r.nota_poder_compra >= (SELECT valor FROM gold.parametro_ranking
                                                         WHERE parametro = 'nota_minima_poder_compra'), false))
    UNION ALL
    SELECT 15, 'municipios da gold com coordenada',
           (SELECT count(*)::text FROM gold.indicadores_municipio),
           (SELECT count(*)::text FROM gold.indicadores_municipio WHERE latitude IS NOT NULL AND longitude IS NOT NULL)
    UNION ALL
    SELECT 16, 'coordenadas fora do retangulo do Brasil', '0',   -- lat -34 a 6; lon -74,5 a -28
           (SELECT count(*)::text FROM gold.indicadores_municipio
             WHERE latitude NOT BETWEEN -34 AND 6 OR longitude NOT BETWEEN -74.5 AND -28)
    UNION ALL
    SELECT 17, 'faixas de renda com densidade de referencia',
           (SELECT valor::int::text FROM gold.parametro_ranking WHERE parametro = 'faixas_renda_referencia'),
           (SELECT count(DISTINCT faixa_renda)::text FROM gold.indicadores_municipio
             WHERE densidade_referencia IS NOT NULL)
    UNION ALL
    SELECT 18, 'municipios com populacao, renda e academias sem lacuna estimada', '0',
           (SELECT count(*)::text FROM gold.indicadores_municipio
             WHERE populacao IS NOT NULL AND renda_dom_per_capita IS NOT NULL
               AND academias_por_10mil_hab IS NOT NULL AND lacuna_academias IS NULL)
    UNION ALL
    SELECT 19, 'municipios do ranking com coordenada',
           (SELECT count(*)::text FROM gold.ranking_expansao),
           (SELECT count(*)::text FROM gold.ranking_expansao WHERE latitude IS NOT NULL AND longitude IS NOT NULL)
    UNION ALL
    SELECT 20, 'momento atual com exatamente uma linha', '1',
           (SELECT count(*)::text FROM gold.momento_atual)
    UNION ALL
    SELECT 21, 'referencia do cambio = ultimo fechamento do dolar na silver',
           (SELECT max(data)::text FROM silver.fato_indicador_macro WHERE indicador_id = 'dolar_venda' AND valor IS NOT NULL),
           (SELECT ref_cambio::text FROM gold.momento_atual)
    UNION ALL
    SELECT 22, 'referencia dos juros = ultima meta da Selic na silver',
           (SELECT max(data)::text FROM silver.fato_indicador_macro WHERE indicador_id = 'selic_meta' AND valor IS NOT NULL),
           (SELECT ref_juros::text FROM gold.momento_atual)
    UNION ALL
    SELECT 23, 'referencia da inflacao = ultimo IPCA publicado',
           (SELECT max(data)::text FROM silver.fato_indicador_macro WHERE indicador_id = 'ipca_12m' AND valor IS NOT NULL),
           (SELECT ref_inflacao::text FROM gold.momento_atual)
    UNION ALL
    SELECT 24, 'cambio verde com alta de curto prazo acima do limiar', '0',
           ((SELECT count(*) FROM gold.momento_atual
              WHERE sinal_cambio = 'verde' AND alerta_cambio_curto_prazo)
          + (SELECT count(*) FROM gold.momento_expansao AS m
               JOIN gold.contexto_macro AS c ON c.mes = m.mes
              WHERE NOT m.mes_parcial AND m.sinal_cambio = 'verde'
                AND c.dolar_var_1m_pct > (SELECT valor FROM gold.parametro_ranking
                                           WHERE parametro = 'semaforo_alerta_cambio_30d_pct')))::text
    UNION ALL
    SELECT 25, 'meses parciais no historico fora do mes corrente', '0',
           (SELECT count(*)::text FROM gold.momento_expansao
             WHERE mes_parcial AND mes <> date_trunc('month', current_date)::date)
    UNION ALL
    SELECT 26, 'lacuna coerente com a densidade bruta (sem P5-P95)', '0',
           (SELECT count(*)::text FROM gold.indicadores_municipio
             WHERE lacuna_academias IS NOT NULL
               AND lacuna_academias <> round((densidade_referencia - academias_por_10mil_hab)
                                             * populacao / 10000.0))
    UNION ALL
    SELECT 27, 'escore de persistencia 0-100; nulo so em dados_insuficientes', '0',
           (SELECT count(*)::text FROM persistencia
             WHERE (escore IS NOT NULL AND (escore < 0 OR escore > 100))
                OR ((escore IS NULL) <> (classificacao = 'dados_insuficientes')))
    UNION ALL
    SELECT 28, 'classificacao de persistencia dentro do dominio', '0',
           (SELECT count(*)::text FROM persistencia
             WHERE classificacao IS NULL OR classificacao NOT IN
                   ('estavel', 'persistente_alta', 'persistente_queda',
                    'pico_transitorio', 'reversao_curta', 'dados_insuficientes'))
    UNION ALL
    SELECT 29, 'direcoes coerentes com a classificacao de persistencia', '0',
           (SELECT count(*)::text FROM persistencia AS p
             WHERE (p.classificacao <> 'dados_insuficientes' AND (p.dir_longa IS NULL OR p.dir_curta IS NULL))
                OR CASE p.classificacao
                   WHEN 'dados_insuficientes' THEN p.dir_longa IS NOT NULL OR p.dir_curta IS NOT NULL
                   WHEN 'estavel'            THEN p.dir_longa <> 'estavel' OR p.dir_curta <> 'estavel'
                   WHEN 'persistente_alta'   THEN p.dir_longa <> 'alta' OR p.dir_curta NOT IN ('alta', 'estavel')
                   WHEN 'persistente_queda'  THEN p.dir_longa <> 'queda' OR p.dir_curta NOT IN ('queda', 'estavel')
                   WHEN 'pico_transitorio'   THEN p.dir_longa <> 'estavel' OR p.dir_curta NOT IN ('alta', 'queda')
                   WHEN 'reversao_curta'     THEN p.dir_longa NOT IN ('alta', 'queda')
                                               OR p.dir_curta NOT IN ('alta', 'queda') OR p.dir_curta = p.dir_longa
                   ELSE true END)
    UNION ALL
    -- cobertura < minimo SEMPRE e dados_insuficientes; o inverso nao vale: pode
    -- faltar a janela longa anterior (inicio da serie) com cobertura alta (spec 5.5)
    SELECT 30, 'cobertura 0-100; abaixo do minimo => dados_insuficientes', '0',
           (SELECT count(*)::text FROM persistencia
             WHERE cobertura IS NULL OR cobertura < 0 OR cobertura > 100
                OR (cobertura < (SELECT valor FROM gold.parametro_ranking
                                  WHERE parametro = 'persistencia_cobertura_minima_pct')
                    AND classificacao <> 'dados_insuficientes'))
    UNION ALL
    SELECT 31, 'momento atual sem sinal dados_insuficientes', '0',
           (SELECT count(*)::text FROM persistencia
             WHERE origem = 'momento_atual' AND classificacao = 'dados_insuficientes')
)
SELECT ordem, teste, esperado, obtido, esperado IS NOT DISTINCT FROM obtido AS ok
  FROM testes
 ORDER BY ordem;

COMMENT ON VIEW gold.vw_testes_qualidade IS 'Testes de qualidade da gold: esperado x obtido.';
