-- =============================================================================
-- RADAR DE EXPANSAO - ETAPA 3: CAMADA BRONZE · 03_trava_carga.sql
-- =============================================================================
-- Trava que impede duas cargas ao mesmo tempo (cenario A e cenario B, ou duas
-- rodadas do mesmo cenario). Uma unica linha; vale entre processos e conexoes
-- diferentes (spec.md, secao 8.3).
-- LEASE COM HEARTBEAT (v0.15): 'desde' e a data da ultima renovacao, nao do
-- inicio da carga. O dono renova 'desde' a cada 60 s enquanto trabalha
-- (renovar_trava em src/ingestao/comum.py; no cenario B, o no Postgres do
-- sub-workflow de cada chamada), entao uma carga longa legitima nao perde a
-- trava. A expiracao de 2 h sem renovacao significa processo morto, nao carga
-- demorada.
-- Rodar como etl_radar. Idempotente.
-- =============================================================================

CREATE TABLE IF NOT EXISTS bronze.trava_carga (
    trava_id     smallint     PRIMARY KEY DEFAULT 1 CHECK (trava_id = 1),
    em_uso_por   text,                 -- 'python' | 'n8n' | nulo = livre
    rodada_id    uuid,                 -- rodada que esta com a trava
    desde        timestamptz           -- ultima renovacao (heartbeat), nao o inicio da carga
);

INSERT INTO bronze.trava_carga (trava_id) VALUES (1)
ON CONFLICT (trava_id) DO NOTHING;

COMMENT ON TABLE bronze.trava_carga IS 'Trava de carga (linha unica): evita cargas simultaneas; lease com heartbeat (desde = ultima renovacao).';
