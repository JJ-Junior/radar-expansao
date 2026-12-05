# Estágio 6 — Teste de Compreensão · spec.md (EGM Goldfish)

Revisor: `egm-comprehension` (leitor ingênuo) · SEM contexto externo, SEM standard (teste de autossuficiência).
FeatureRange 1..808 · DetailedRange 809..902.

## O que isto propõe

O documento especifica o "Radar de Expansão": um lakehouse em três camadas (bronze → silver → gold) num único Postgres (Supabase autohospedado via Docker), que ingere dados públicos do IBGE e do BCB, calcula indicadores municipais e um ranking de cidades brasileiras (≥ 50 mil habitantes) para expansão de academias, com pesos percentílicos, cinco cidades recomendadas e um "semáforo" macroeconômico (juros, inflação, câmbio). A ingestão está especificada em dois cenários alternativos — A (container Python disparado pelo n8n) e B (o próprio n8n chama as APIs) — que gravam no mesmo contrato da bronze, compartilham uma única transformação SQL e serão comparados antes de o squad escolher um. O consumo se dá por um dashboard Streamlit de 6 páginas (que só lê e apresenta a gold via API REST, com fallback em snapshot JSON versionado) e um site estático de apoio; há ainda um estudo experimental de ranking por bairros, isolado na branch `bairros`. As seções 10–12 detalham stack, conexões, roteiro de execução, pendências de decisão e o pipeline experimental de bairros.

## Como o sistema existente funciona, segundo este documento

Segundo o documento, o sistema já está implementado até a gold e o dashboard: a bronze guarda cada resposta de API intacta (somente INSERT, com hash md5 para idempotência), tabelas de controle logam cada rodada e uma trava de linha única impede cargas simultâneas; a carga incremental semanal compara períodos e datas de modificação das fontes com o que já foi salvo. A silver achata o JSON em modelo estrela (dimensões de geografia/calendário/indicador + fatos municipal e macro), tratando símbolos do IBGE como nulo com flag e mantendo `bronze_id` em toda linha; a gold é recalculada inteira a cada execução, produzindo indicadores por município, notas percentílicas por critério com redistribuição de peso para dados faltantes, contexto macro mensal e o semáforo corrente com janela móvel de 30 dias. O dashboard publicado no Streamlit Cloud lê a gold pela API REST com papel somente leitura (`web_leitor` + chave anônima + RLS), pagina de 1000 em 1000, cacheia por 10 minutos e, na falha, usa os JSON de `site/dados/`, exibindo aviso de contingência; o site estático é atualizado da branch `junior` a cada 10 minutos. Apenas o site e a API de leitura têm endereço público; administração passa por túnel SSH.

---

## Findings (5 Major, 8 Nit)

**F1 [Major]** §3.3 (L354, 363–371), §9.1 (L735–740) — `P1`…`P9` e `prd.md`: a gold inteira se justifica por perguntas P1–P9 nunca enunciadas no spec; `prd.md` citado sem link nem resumo. O leitor não verifica "cada tabela responde a uma pergunta" nem entende P7/P9.

**F2 [Major]** §5.3 (L502–509), §3.3 (`ranking_criterio`, L367) — mapeamento critério→indicador e `sentido`: "mercado", "poder de compra" e "mercado formal" não têm indicador de origem declarado; o `sentido` de cada critério não é definido (só espaço competitivo é dedutível). O ranking não é reproduzível/auditável só com este documento.

**F3 [Major]** §9.1 (L751–754, 761–762), §9.2 (L782), §9.3 (L794) — snapshot de fallback: não diz quem executa `exportar_site.py`, com que frequência nem em que etapa; não explica `territorio.json`/`malha/ufs.topo.json`; "validam schema e idade" sem limite nem local da validação.

**F4 [Major]** §8.2 (L651–652), §5.2 (L494–496), §10 (L864), §11 (L880) — histórico do cenário B: B ingere só a partir de 2022, mas a tendência exige PIB 2019→2023; o roteiro apresenta o gatilho manual do B como substituto da carga inicial do A. Se B for escolhido, como vem o histórico pré-2022? Literalmente, B sozinho produziria tendência nula.

**F5 [Major]** §12 (L891–892, 897–902) — `CNEFE` nunca expandido/linkado; "setores 2022 (WFS)" e "agregados por setor" sem identificar agregados/endpoints (nenhum de §2.2 é por setor). As duas fontes centrais do experimento ficam indefinidas.

**F6 [Nit]** Cabeçalho (L3–4) vs §11 (L881): rótulo "v0.13" com changelog v0.14; limiares marcados ⏳ em §11 mas numéricos sem marca em §5.1/`parametro_ranking` — provisórios ou aprovados?

**F7 [Nit]** §9.2 (L781) vs §8.1 (L595–605): segurança afirma rate limit/429 no disparador, mas a especificação do componente lista só 200/409/500/401.

**F8 [Nit]** §2.4 (L158) vs §4 (L456): série BCB 433 "opcional", mas teste obrigatório exige IPCA IBGE = BCB em todos os meses; comportamento sem a série opcional não declarado.

**F9 [Nit]** §9.1 (L733) vs §3.3 (L363–371): "6 tabelas da gold" vs 7 listadas; a conta nunca fecha explicitamente (presumivelmente `momento_atual` é a opcional).

**F10 [Nit]** §3.2 (L342) vs §2.2/§6: indicadores `vab_*`/`impostos_liquidos` ("até 2021") no catálogo sem endpoint/lote correspondente; ingestão e incremental indefinidos.

**F11 [Nit]** §3.3 (L368): grão de `parametro_ranking` ambíguo — "1 linha por parâmetro" vs apresentação como colunas com valores.

**F12 [Nit]** §8 (L580), §8.4 (L695), §9.1/§9.3 (L727, 793): "curso", "trilha de desenvolvimento" e papel da branch `junior` pressupostos, não definidos/linkados.

**F13 [Nit]** §12 (L895, 897–898): formato "quadra-casa" sem descrição; "massa de renda por km²" (15%) sem fórmula, ao contrário dos demais critérios.
