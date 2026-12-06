# Revisão Goldfish consolidada — spec.md v0.14 · 05/12/2026

Método: EGM (`egm-review`), fluxo ininterrupto, revisores em contexto fresco (`fork_context: false`), read-only.
Alvo: `spec.md` (902 linhas; FeatureRange 1–808, DetailedRange 809–902). Contexto: `prd.md`, `agents.md`, `docs/instalacao.md`, `n8n/README.md`.

**Status dos estágios:** 5 ✅ (zoom_out_report.md) · 6 ✅ (comprehension_report.md) · 7 ✅ (critic_report.md) · **8 e 9 ⏸ não executados** (limite de orçamento da sessão; retomáveis — são reauditoria e prontidão de implementação do roteiro §10–12).
**Total: 48 findings — 0 Blocker, 23 Major, 25 Nit.** Nenhum finding foi aplicado ao spec.md; tudo aguarda decisão do squad.

## Tarefas priorizadas

### 🔴 Prioridade 1 — Corrigir antes da entrega (20/12): confiabilidade operacional
| # | Ação | Origem |
|---|---|---|
| T1 | Job diário leve BCB (Selic/dólar) + gold.atualizar(); semanal IBGE — elimina o congelamento da janela de 30 dias (contradição com a motivação da v0.6). Atualizar prd §7 junto. | Catalyst F1 |
| T2 | Alerta ativo de falha (error workflow notifica) + sentinela de idade da gold no caminho ao vivo do dashboard. | Catalyst F5, Design 5 |
| T3 | Trava com heartbeat/lease (TTL fixo de 2 h rouba trava de carga inicial longa) e disparo assíncrono ou jobs por recurso (timeout HTTP de 15 min). | Catalyst F2, F3 |
| T4 | Teste IPCA IBGE×BCB com tolerância (lag de revisão não pode abortar a gold inteira); declarar comportamento sem a série 433 opcional. | Design 8, Comp F8 |

### 🟡 Prioridade 2 — Correção analítica e de contrato
| # | Ação | Origem |
|---|---|---|
| T5 | Lacuna de academias: remover winsorização da estimativa física (ou documentar viés) — hoje subestima a oportunidade de cidade com 0 academias. | Design 2 |
| T6 | Precedência de lotes A/B sobrepostos no spec; restringir modo 'qualquer' à comparação; validar md5 entre Python/n8n com floats reais. | Design 1, 6 |
| T7 | Registrar decisão A/B (operação já usa A; B = demonstração) e resolver dependência do histórico pré-2022 do B. | ZoomOut 2, Comp F4, Catalyst F4 |
| T8 | Mapeamento critério→indicador→sentido no spec (ranking reproduzível sem o prd); linkar P1–P9. | Comp F1, F2 |

### 🟡 Prioridade 3 — Governança documental (spec = fonte da verdade)
| # | Ação | Origem |
|---|---|---|
| T9 | Documentar módulos ETAPA 7 (pipeline, quality, Parquet, prévia, território, ações, mapas) e o consumidor do Parquet (requisito FT03) ou removê-lo. | ZoomOut 3, 4 |
| T10 | Decidir escopo "bairros": promover ao oficial (prd+spec) ou desacoplar do app (7 páginas + escrita RPC contradizem "só lê", 6 páginas e prd §7). | ZoomOut 1, Comp F5 |
| T11 | Alinhar §9.2 com a realidade: espelho radar-app público + nginx rate limit; seção consolidada de riscos (servidor único, RTO/RPO) e alternativas das decisões centrais. | ZoomOut 5, Design 3, 4, Structural 1–3 |
| T12 | Produtor automatizado do snapshot de fallback + limite de idade declarado; corrigir "14 testes"→25; DDL canônico em sql/ (spec mantém contrato). | Catalyst F7, Comp F3, ZoomOut 6 |

### 🟢 Prioridade 4 — Editorial e nits
| # | Ação | Origem |
|---|---|---|
| T13 | Versão vigente v0.14 datada; changelog para seção própria; termo único "snapshot da gold"; tabelas §3.3/§9.1 quebradas em listas; voz impessoal; referências cruzadas (seção 7); separadores; grão de parametro_ranking; "6 vs 7 tabelas"; vab_* sem lote; CNEFE/quadra-casa/massa de renda definidos; curso/branch junior explicados; duplicação haversine declarada intencional; detalhes de código (TTL, hex, fórmula) para os módulos. | Style 1–6, Structural 4–6, Comp F6,F9–F13, ZoomOut 7, 8, Catalyst F6 |

## Matriz de rastreabilidade
T1←Cat1 · T2←Cat5+Des5 · T3←Cat2,3 · T4←Des8+Comp8 · T5←Des2 · T6←Des1,6 · T7←ZO2+Comp4+Cat4 · T8←Comp1,2 · T9←ZO3,4 · T10←ZO1+Comp5 · T11←ZO5+Des3,4+Str1–3 · T12←Cat7+Comp3+ZO6 · T13←demais nits.
 ZO=zoom_out_report · Cat/Comp/Des/Str/Style conforme arquivos dos estágios.

## Recomendação do orquestrador
1. Atacar T1–T4 (confiabilidade) e T5 (viés da lacuna) antes de 20/12 — são os únicos com efeito sobre a decisão do diretor.
2. T9–T12 em um único commit de atualização do spec (regra da casa: spec no mesmo commit), com revisão do squad.
3. A proposta `docs/designs/especificacao_sinal_persistente_transitorio.md` permanece em rascunho; implementar só após aprovação e após T1 (a classificação de 30 dias depende de dado diário fresco).
4. Retomar estágios 8–9 do EGM em nova sessão, se o squad quiser a reauditoria completa.
