# Estágio 5 — Initial Zoom Out Review · spec.md (EGM Goldfish)

Alvo: `spec.md` v0.14 (902 linhas) · Contexto: `prd.md`, `agents.md`, `docs/instalacao.md`, `n8n/README.md`
Revisores: `egm-zoom-out` (Skeptical Architect) + `egm-inventive-catalyst` · contextos frescos, read-only.

---

## Parte A — Zoom-Out (Skeptical Architect)

**Pré-requisito (§0 Context Sufficiency): APROVADO.** O objetivo está claro (spec §1, L26–34; prd §3, P1–P9): lakehouse bronze→silver→gold em Postgres/Supabase, APIs IBGE/BCB, atualização semanal via n8n, dashboard Streamlit.

Buscas de reuso executadas em `src/`, `sql/`, `site/`, `infra/`.

### 1. [Major] Escopo experimental "bairros" contradiz o próprio spec e o PRD — e já acoplou o app oficial
**Escopo:** spec §12 (L884–902, "experimental, só na branch `bairros`"), §9.1 (L728 "O app **só lê e apresenta**"; L732 "6 páginas"), §9.2 (L781 cita "RPC de bairros"); prd §7 ("Escolha do bairro… **Fora**").
**Rationale:** O código está na árvore principal: `src/app/app.py` (L70–78) registra **7 páginas**, incluindo `st.Page("paginas/bairros.py")`; `src/app/paginas/bairros.py:200` faz `POST /rest/v1/rpc/pedir_bairros` — uma **escrita** com o token de leitura, contradizendo "só lê e apresenta" (L728) e "Escrita → 403" (L780). Existem `src/bairros/` (8 módulos), `sql/bairros/`, `infra/radar-bairros/` e `src/app/acoes.py`. Ou o §12 promove o recurso ao escopo oficial (com decisão no prd, que hoje o exclui), ou o app oficial volta a 6 páginas e o acoplamento sai. Scope creep documentado como isolamento.

### 2. [Major] Decisão A/B obsoleta: o spec mantém dois caminhos vivos, mas a operação já escolheu o A
**Escopo:** spec §1 (L31–34), §4 regra 1 (L429–431), §3.1 (L207, L232–239), §6 item 4 (L549–550), §7 (L569), §8 inteiro (L577–722), §11 (L880, ⏳ desde a v0.2).
**Rationale:** `n8n/README.md` ("Estado no servidor") já declara o Cenário A "**ativo — rotina oficial**" e o B "**inativo — demonstração e comparação, roda manual**". O spec trata a escolha como pendente e preserva maquinaria de comparação (`ORIGEM_CARGA_SILVER`, unicidade/view por origem, lotes divergentes, sub-workflow, roteiro §8.5). Com entrega em 20/12, manter dois contratos "co-iguais" é YAGNI: registrar a decisão no §11 e rebaixar o B a apêndice de demonstração. Major (não Blocker) pelo fim didático da comparação.

### 3. [Major] Módulos implementados ausentes do spec — a "fonte da verdade" está atrasada
**Escopo:** spec §9.3 (L788–795), §10 (L809–872).
**Rationale:** Busca real no spec por `pipeline|quality|parquet|gerar_previa|baixar_territorio|acoes|mapas|radar-app` → **zero ocorrências**. Existem: `src/pipeline/run.py`, `src/quality/validar.py`, `src/exportacao/gerar_previa.py`, `src/exportacao/baixar_territorio.py`, `src/app/acoes.py`, `src/app/mapas.py`. O agents.md §5 exige spec atualizado no mesmo commit; um leitor fresco não descobre pelo spec como o pipeline roda ponta a ponta nem que há camada de qualidade paralela às views SQL.

### 4. [Major] Parquet particionado sem consumidor — otimização prematura fora do spec
**Escopo:** spec §9.3 (L793), §10 (stack L811–819, sem `pyarrow`); código: `src/exportacao/exportar_site.py:72,91,220–249`, `requirements.txt` (`pyarrow==26.0.1`).
**Rationale:** `exportar_parquet()` grava `output/parquet/<tabela>/ano=<ano>/mes=<mes>/dados.parquet` (Snappy). Busca por consumidores em `site/` e `src/app/` → **zero**. Tabelas de 5.571/687 linhas; site lê JSON, app lê API/JSON. Particionamento para esse volume é complexidade especulativa; `pyarrow` instalado até no Streamlit Cloud, que nunca usa Parquet. Documentar um consumidor real que justifique o formato (ex.: requisito do desafio FT03) ou tirar do caminho oficial.

### 5. [Major] Espelho `radar-app` e proxy nginx não constam no spec — postura de segurança documentada diverge da instalada
**Escopo:** spec §9.1 (L727, só Streamlit Cloud), §9.2 (L770 "Só duas coisas têm endereço público"; L771 "Não há proxy de acesso na frente da API"; L781 atribui 429 só ao disparador ETL).
**Rationale:** `infra/radar-app/` existe e `docs/instalacao.md` §4.2 publica o espelho do dashboard por Public Hostname no túnel Cloudflare — um **terceiro** endereço público. A §5.2 do guia instala nginx com rate limit 10 req/s e 429; o spec diz não haver proxy e credita a limitação ao disparador ETL (interno — `infra/radar-etl/disparador.py:46–47,326`). Alinhar §9.1/§9.2 com o guia (ou remover o espelho do guia).

### 6. [Nit] Duplicação de DDL/SQL no spec já produziu drift interno
**Escopo:** spec §3.3 (L360 "**14 testes**") vs §5.1 (L485, "testes 20 a 25") e §5.4 (L537, "testes 15 a 19"); blocos SQL em §3.1, §3.2, §3.4, §8.3, §8.5.
**Rationale:** `sql/gold/03_testes_qualidade.sql` tem **25 testes** (24 `UNION ALL`, L73–183). O "14" é fóssil da v0.8. O spec deveria manter contrato/grão/chaves/regras e apontar `sql/` como DDL canônico.

### 7. [Nit] Altitude: detalhes de implementação em seções de arquitetura
**Escopo:** spec §9.4 (L800–802, fórmula haversine), §9.1 (L742–744 headers/paginação; ~L751 `st.cache_data(ttl=600)`; ~L763 hex `#c4f03b`), §6 (L561, esperas 2 s/4 s/8 s).
**Rationale:** Decisões de código, não de arquitetura; pertencem aos módulos/README. Mais pontos de drift sem ganho de decisão.

### 8. [Nit] Haversine: duplicação aceitável, mas não declarada
**Escopo:** spec §9.4 (L800–803).
**Rationale:** Três implementações — `src/app/paginas/simulador.py:47,70–75` (numpy vetorizado), `src/bairros/geo.py:39,91–95` (escalar), `site/js/simulador.js:29–34` (JS). Reusar `geo.py` acoplaria o app oficial ao pacote experimental. Duplicação de ~5 linhas é aceitável (YAGNI); registrar no spec que é intencional.

**Vetores sem finding:** Root Problem Focus (gold rastreia P1–P9 e pesos do prd §4); Premature Optimization no resto (cache/snapshot reaproveitam JSON; gold ~2 s); Dead-Ends (contrato único da bronze é fronteira limpa).

**No false compromise detected** — as trocas declaradas (não guardar ~15,5 M de pares, lotes ano × UF, recálculo completo) são justificadas com evidência.

**Resumo:** 5 Major, 3 Nit, 0 Blocker. Risco concentrado em **governança do documento**: o spec deixou de ser a fonte da verdade que promete ser.

---

## Parte B — Inventive Catalyst

7 findings (5 Major, 2 Nit) — contradições técnicas genuínas.

### Finding 1 — Cadência semanal contradiz a regra de frescor que motivou a v0.6 [Major]
**Escopo:** §5.1 (L477–484), §7 (L566–575), §8 (L579), §8.3 (L664, agenda única segunda 06:00).
**False Compromise:** "atualização semanal" como lei para todas as fontes, mas a v0.6 mudou exatamente porque dado defasado "engana o diretor". Com ingestão só na segunda, a janela de 30 dias congela: na sexta, `ref_cambio` tem até 6 dias de atraso — a mesma classe de erro que a v0.6 corrigiu, reintroduzida pela agenda.
**Resolução (Segmentation + Dynamics):** job diário leve só BCB (432/10813, ~35 dias, 2 chamadas) + `gold.atualizar()` (2 s); semanal completo para IBGE. A trava (§8.3) já serializa. Exige atualizar prd §7 no mesmo commit.
**Passivos secundários:** mais execuções/logs; mais `ignorada_trava`; chamadas BCB ~7× (trivial); escopo operacional maior.

### Finding 2 — Disparo síncrono com teto de 15 min tratado como limite inevitável [Major]
**Escopo:** §8.1 (L595–605 resposta síncrona; L622–623 carga inicial manual).
**False Compromise:** "simplicidade síncrona" vs "duração arbitrária do job". Semana com revisão de vários anos do PIB (L123) ou retry do 9418 (11–22 s/chamada, L136) pode estourar o timeout HTTP: n8n marca erro enquanto o job continua; trava órfã até expirar.
**Resolução (Inversion + Intermediary):** contrato assíncrono — `POST /rodar/*` devolve 202 + `job_id`; polling `GET /job/{id}` ou callback. Alternativa (Segmentation): jobs por recurso, POSTs curtos orquestrados pelo workflow.
**Passivos:** estado de job no disparador; polling/timeout no workflow; mais indireção.

### Finding 3 — Trava com TTL fixo de 2 h vs cargas legitimamente longas [Major]
**Escopo:** §8.3 (L665–688, esp. L682 `desde < now() - interval '2 hours'`), §8.2 (L657–658).
**False Compromise:** "recuperação automática de processo morto" vs "exclusão mútua de jobs longos". Carga inicial pode passar de 2 h legitimamente; a agenda rouba a trava de processo vivo e duas cargas escrevem concorrentemente. TTL estático como detecção de morte é o falso compromisso.
**Resolução (Self-Service):** lease com heartbeat (dono renova `desde` a cada N min; expira só se heartbeat parar). Alternativa cenário A: advisory lock de sessão (inviável no B — nós Postgres não seguram conexão entre passos; declarar assimetria).
**Passivos:** heartbeat morto com job vivo reintroduz roubo; advisory lock exige conexão dedicada; mais testes de concorrência.

### Finding 4 — Cenário B acoplado ao container do A; tabela de prós/contras distorce a decisão [Major]
**Escopo:** §8 (L586–588), §8.2 (L651–652, L659), §8.4 (L696 "um container a menos"), §4 (L443–444), §5.3 (L522), §3.1 (L239).
**False Compromise:** B vendido como mais leve, mas depende do `radar-etl` via `POST /rodar/transformar` (L659) com coreografia de trava distribuída; histórico longo "fica com o A" (L652); view incremental filtrada por origem (L239). Escolher B não elimina o A — elimina só a aparência.
**Resolução (Extraction):** transformação já é SQL puro; mover testes/registro para funções SQL (ou wrapper) permite ao B executá-la no nó Postgres na sessão que segura a trava. Container só para o A. Corrigir a coluna "Prós" do B de qualquer forma.
**Passivos:** orquestração de `executar.py` replicada/movida para SQL; mais lógica no banco; perde ponto único de logging.

### Finding 5 — Falha como registro passivo; nenhum sinal ativo de pipeline parado ou gold velha [Major]
**Escopo:** §8.1 (L613–617), §8.2 (L628–629, L656–658 error workflow só solta trava), §9.1 (L751–756 aviso de idade só no fallback).
**False Compromise:** "automação sem intervenção" (prd §7/§9) vs "falha visível só nos logs". Pipeline parado continua servindo semáforo/ranking antigos sem alerta; datas de referência (L758) mitigam mas exigem interpretação.
**Resolução (Blessing in Disguise + Self-Service):** (a) error workflow também notifica (e-mail/webhook/Slack); (b) sentinela de frescor no app: comparar `calculado_em`/`gerado_em` com limiar (ex.: 10 dias, em `parametro_ranking`) e faixa de alerta mesmo com API viva.
**Passivos:** canal de notificação = mais credencial/serviço; falsos positivos em `sem_novidade` legítimo (usar `bronze.execucao`); mais parâmetro/teste.

### Finding 6 — Estado derivado recalculado por varredura total do cofre imutável [Nit]
**Escopo:** §3.1 (L226–235 `vw_ultimo_periodo` com `jsonb_array_elements` sobre todos os payloads BCB), §4 (L429, L446), §7 (L569).
**False Compromise:** "bronze só INSERT" (correto) estendido a "todo derivado recomputado varrendo o cofre inteiro". Custo pequeno hoje (Nit), mas cresce monotonicamente com o histórico append-only.
**Resolução (Preliminary Action):** tabela de controle `bronze.periodo_salvo` alimentada no INSERT, ou view materializada com refresh ao fim da ingestão; marca d'água para filtrar recursos com resposta nova.
**Passivos:** mais objeto de controle idempotente; risco de divergência em backfill manual; regra "só controle é atualizado" precisa cobri-lo.

### Finding 7 — Snapshot de contingência com regeneração manual e não especificada [Nit]
**Escopo:** §9.1 (L751–754), §9.3 (L792–794), §1 (L37, L69).
**False Compromise:** "fallback sem infra extra" vs "frescor da contingência". O spec define quando o snapshot é lido, não quando é regenerado; depende de alguém rodar `exportar_site.py` e commitar. Idade pode chegar a meses.
**Resolução (Self-Service):** exportação do snapshot como passo final do job (só com dado novo) + PR automático para revisão (agents.md §7: sem commit direto). Contrato de idade máxima já existe no frontend (L782); falta o produtor automatizado.
**Passivos:** PRs semanais = ruído; nova credencial git no servidor; alternativa barata (alerta de idade no CI) só detecta.

**Compromissos equilibrados (sem transformação):** recálculo integral da gold (2 s); haversine no cliente; margem de 50.000 valores/chamada (fronteira externa); fallback por snapshot contra falha correlacionada (gap é só a regeneração).
