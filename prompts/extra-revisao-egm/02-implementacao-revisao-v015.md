# Extra · Implementação da revisão do spec (v0.15) + persistência × transitório

- **Data:** 05/12/2026
- **Responsável:** squad (revisão pendente)
- **Arquivos afetados:** `prd.md` (v0.8), `spec.md` (v0.15), `README.md`, `sql/bronze/03_trava_carga.sql`,
  `sql/silver/05_testes_qualidade.sql`, `sql/gold/01_tabelas.sql`, `02_atualizar_gold.sql`, `03_testes_qualidade.sql`,
  `04_permissoes.sql`, `src/transformacao/executar.py`, `src/app/dados.py`, `src/app/app.py`, `src/quality/validar.py`,
  `infra/radar-etl/disparador.py`, `n8n/*.json` (6 workflows), `n8n/README.md`, este registro.

## Objetivo
Implementar em sequência as cinco tarefas da revisão consolidada (`docs/designs/revisao-spec-egm/consolidated_review_report.md`)
e a extensão aprovada do design `docs/designs/especificacao_sinal_persistente_transitorio.md`, atualizando `prd.md` e
`spec.md` junto de cada mudança de regra.

## Contexto fornecido
`prd.md` v0.7, `spec.md` v0.14, `agents.md`, os relatórios da revisão EGM e o design de persistência × transitoriedade
(a implementação foi pedida pelo usuário = aprovação da proposta).

## Entrada (prompt)
"verifique onde parou e continue: implementar em sequência: 1. T1 — atualizações prd §7 e spec §5.1/§7/§8.3 (job diário BCB);
2. T2 — alerta de falha + sentinela de idade; 3. T3 — trava com heartbeat / disparo assíncrono; 4. T4 — tolerância IPCA
IBGE×BCB; 5. T5 — lacuna sem winsorização; 6. Extensão — Persistência × Transitório."

## Saída esperada
Cada tarefa com spec/prd atualizados antes do código, DDL idempotente, workflows exportados sem credenciais,
testes de qualidade novos, e verificação local observável (sem acesso ao banco do squad).

## O que a IA entregou
- **T1:** workflow `radar-expansao-cenario-a-diario.json` (05:00, BCB 432/10813 ~35 dias + 433 mensal, síncrono) +
  transformação completa; spec §5.1/§7/§8 descrevem as duas cadências.
- **T2:** error workflows dos cenários A e B com notificação por webhook (`<URL_DO_WEBHOOK_DE_ALERTA>` configurado só
  dentro do n8n); parâmetro `idade_maxima_gold_dias` (3) e aviso de idade nos dois caminhos do app (API e cópia).
- **T3:** trava documentada como lease (`desde` = última renovação; heartbeat de 60 s no Python, renovação por chamada
  no cenário B); `POST /rodar/cenario-a` assíncrono (`202` + `job_id`, registro em memória dos últimos 50 jobs,
  `GET /job/<id>`); workflow semanal com laço de polling de 30 s até ~60 min.
- **T4:** `silver.vw_ipca_divergencias` (tolerância 0,05 p.p. ou carência de 2 meses); teste 12 só reprova fora da
  tolerância; divergências toleradas viram aviso no log do `executar.py`.
- **T5:** lacuna com densidade atual bruta (winsorização P5–P95 fica só na nota de espaço competitivo); teste 26
  confere a fórmula exata a partir das colunas publicadas.
- **Extensão:** `gold.direcao_var()` + `gold.persistencia()`, 15 colunas por tabela (`contexto_macro`/`momento_atual`),
  7 parâmetros `persistencia_*`, testes 27 a 31, validação condicional no `validar.py` (snapshots antigos seguem válidos).
- **Defeito pré-existente corrigido:** `ALTER TABLE` antes do `CREATE TABLE IF NOT EXISTS` em `sql/gold/01_tabelas.sql`
  (quebraria banco novo); busca por gêmeos no restante de `sql/` não achou outro caso.

## O que foi ajustado
Desvios do design, documentados no spec §5.5: (a) "dados_insuficientes sse cobertura < 80%" virou implicação — falta
de janela anterior no início da série também é insuficiência; (b) célula faltante da tabela de classificação (longa em
movimento + curta estável) resolvida como `persistente_<longa>`; (c) variação relativa instável perto de zero (IPCA)
usa diferença absoluta em p.p.; (d) dias úteis do dólar aproximados por dias sem fim de semana (~97% de cobertura máxima).
Aplicação no servidor (import dos workflows, rebuild do container, webhook) fica pendente do squad.

## Lições
Atualizar o spec antes do código expôs dois fósseis (ALTER antes de CREATE; contagem de testes) que a implementação
cega teria herdado. Regras de DQ do tipo "se e somente se" precisam ser testadas contra o início legítimo das séries
antes de virar teste automatizado.
