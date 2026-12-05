# Especificação (RASCUNHO) — Sinal persistente × transitório ("elephant × goldfish")

> **Status: PROPOSTA — aguarda aprovação do squad.** Nada foi implementado; `spec.md`, `prd.md`,
> `src/`, `sql/`, `output/` e `requirements.txt` permanecem intactos.
> Data: 05/12/2026 · Autor: assistente de IA do squad · Revisão: pendiente (squad).
>
> **Origem e honestidade de fonte:** esta proposta é de **autoria própria do squad assistido por IA**.
> Ela aplica a *metáfora* elefante (memória longa / sinal persistente) × peixe-dourado (memória curta /
> pico transitório) ao domínio do Radar. **Não deriva do repositório `google/elephant-goldfish-model`**
> (que é um plugin de processo de desenvolvimento, não um modelo de dados — ver
> `docs/designs/revisao-spec-egm/` e o relatório da Etapa 1 em `D:\lab\_ref`).

---

## 1. Problema e motivação

O "fator quando" (prd §5, P6/P7) já distingue, na prática, sinais persistentes de movimentos curtos:

- **Persistente ("elephant"):** CAGR de 5 anos do PIB per capita (prd §4, riqueza local); variação em
  12 meses de Selic, IPCA e dólar (prd §5).
- **Transitório ("goldfish"):** janela móvel de 30 dias do câmbio e o alerta de alta de curto prazo
  (prd §5.1, regra v0.6).

A regra v0.6 existe porque um único mês fechado escondia uma alta recente do dólar. O mesmo risco
vale para os outros sinais: uma queda de 12 meses pode mascarar uma reversão nas últimas semanas, e
um pico de 30 dias pode ser ruído sem tendência de fundo. **Falta uma classificação explícita e
padronizada, por sinal, de "movimento persistente" vs "movimento transitório"**, com um escore
auditável de persistência — sem mudar os pesos do ranking nem as regras de decisão do semáforo.

## 2. Escopo

**Dentro (v1 — somente "fator quando", séries macro):**
- Classificação e escore de persistência para **Selic (BCB 432)**, **dólar (BCB 10813)** e
  **IPCA (IBGE 7060, variação mensal)**, calculados na gold a partir da silver.
- Colunas informativas novas em `gold.contexto_macro` e `gold.momento_atual` (decisão do semáforo
  **inalterada** nesta versão).

**Fora (v1):**
- Qualquer mudança de critério, peso ou trava do ranking (exigiria revisão do prd §4).
- Qualquer mudança nas regras de cor do semáforo (prd §5.1) — a classificação é camada descritiva.
- Previsão econômica (proibida pelo prd §7): tudo olha o passado recente.
- Indicadores municipais anuais (fase 2 opcional, §8): histórico curto demais na maioria das fontes.

## 3. Fontes e janelas (volume mínimo de histórico)

| Sinal | Fonte (já ingerida) | Granularidade | Histórico disponível | Janela longa | Janela curta |
|---|---|---|---|---|---|
| Selic | BCB SGS 432 | diária | longa (anos) | 365 dias | 30 dias |
| Dólar | BCB SGS 10813 | diária | longa (anos) | 365 dias | 30 dias |
| IPCA | IBGE 7060, var. 63 | mensal | 202001 em diante (~82 pontos) | 12 meses | 3 meses |

Regra de suficiência: sem **≥ 80% de cobertura de observações** na janela longa, o sinal recebe
`classificacao_sinal = 'dados_insuficientes'` e escore nulo (nunca nota neutra — coerente com a
filosofia de dado faltante do prd §4.1).

## 4. Método (determinístico, sem ML, explicável em 30 segundos)

Para cada sinal, sobre a série já tratada na silver (`"-"`, `"..."`, `"X"`, `".."` = nulo + flag):

1. **Média móvel curta (MMC)** e **média móvel longa (MML)** simples (não exponencial — ver §7):
   - diárias: MMC = média dos últimos 30 dias até o último fechamento; MML = média dos 365 dias;
   - IPCA mensal: MMC = média das últimas 3 variações mensais; MML = média das últimas 12.
2. **Direção longa:** sinal de `MML(t) − MML(t − janela longa)` (alta, queda, estável).
3. **Direção curta:** sinal de `MMC(t) − MMC(t − janela curta)`.
4. **Escore de persistência (0–100):** percentual das `k` sub-janelas móveis dentro da janela longa
   (k = 12 para diárias: blocos de ~30 dias; k = 12 para IPCA: meses) cuja direção de variação
   **concorda com a direção longa**. 100 = todos os blocos empurram para o mesmo lado (elefante);
   ~50 = metade contra (peixe-dourado / ruído).
5. **Classificação** (limiar `LIMIAR_TRANSITORIO_PCT`, proposto = 5%, o mesmo do alerta v0.6):

| Direção longa | Direção curta | Magnitude curta | `classificacao_sinal` |
|---|---|---|---|
| alta/queda | mesma | qualquer | `persistente_alta` / `persistente_queda` |
| alta/queda | oposta | ≥ limiar | `reversao_curta` (transitório contra a tendência) |
| estável | alta/queda | ≥ limiar | `pico_transitorio` |
| estável | qualquer | < limiar | `estavel` |
| — | — | cobertura < 80% | `dados_insuficientes` |

**Premissas declaradas:** médias simples são robustas a um dia fora da curva (mesma razão do prd
v0.6); a persistência mede *consistência de direção*, não magnitude; o escore não é probabilidade.

## 5. Modelo de dados proposto (somente gold; silver e bronze intactas)

`gold.contexto_macro` e `gold.momento_atual` ganham (por sinal):

| Coluna | Tipo | Regra |
|---|---|---|
| `classificacao_sinal` | text | domínio da tabela §4; obrigatória |
| `escore_persistencia` | numeric(5,1) | 0–100; nulo sse `dados_insuficientes` |
| `direcao_longa` / `direcao_curta` | text | `alta`/`queda`/`estavel` |
| `cobertura_janela_pct` | numeric(5,1) | 0–100; base da regra de suficiência |

Parâmetros novos em `gold.parametro_ranking` (fonte única, como manda a casa):
`JANELA_CURTA_DIAS=30`, `JANELA_LONGA_DIAS=365`, `JANELA_CURTA_MESES=3`, `JANELA_LONGA_MESES=12`,
`LIMIAR_TRANSITORIO_PCT=5`, `COBERTURA_MINIMA_PCT=80`, `BLOCOS_PERSISTENCIA=12`.

Rastreabilidade preservada: tudo deriva da silver, que guarda `bronze_id`; nenhum dado novo é
ingerido; a bronze não muda.

## 6. Integração no pipeline e requisitos FT03

- **Onde:** `sql/gold/02_atualizar_gold.sql` (recálculo completo da gold — padrão atual). Médias e
  direções são funções de janela padrão do Postgres: **SQL determinístico, sem dependência nova**.
  Nada de DuckDB (não está na stack) e nada de `src/models/`.
- **Idempotência:** mantida pelo recálculo completo da gold + `UPSERT` existente; rodar duas vezes
  produz o mesmo resultado (janelas ancoradas na data de referência do dado, não no relógio).
- **Particionamento `ano/mes`:** inalterado — as colunas novas fluem pelo exportador existente
  (`src/exportacao/exportar_site.py`) para `output/parquet/ano=.../mes=.../dados.parquet`.
- **`requirements.txt`:** nenhuma dependência nova (SQL puro; pandas/pyarrow já presentes).
- **Tempo de execução:** desprezível (séries diárias de poucos milhares de linhas; funções de
  janela). Sem impacto no orquestrador `python -m src.pipeline.run`.
- **Dashboard (opcional, fase 2):** selo "persistente/transitório" por sinal na página de contexto
  macro, com a data de referência — sem alterar o semáforo.

## 7. Alternativas consideradas

| Alternativa | Por que não na v1 |
|---|---|
| EWMA curta/longa (pandas `ewm`) | Exige recursão no Postgres ou módulo Python novo na transformação; ganho marginal sobre MMC/MML para janelas de 30/365 dias; complexidade extra sem necessidade (YAGNI) |
| Escore por estabilidade de sinal em k anos (municipais) | CNAE/salário têm só 2022–2024 (3 pontos); estimativas de população têm lacunas; v1 fica só no macro |
| Mudar o semáforo para usar a classificação | Altera regra de decisão do prd §5.1 — exige aprovação explícita do squad e nova versão do prd |

**Alternativa simplificada (se o squad quiser o mínimo):** apenas generalizar a regra dos 30 dias
que já existe para o dólar (prd v0.6) à Selic, e acrescentar só `classificacao_sinal` (sem escore).
Custo quase zero; perde a granularidade do escore de persistência.

## 8. Fase 2 opcional (municipais, só se aprovado depois)

Para PIB per capita (22 pontos anuais) e população (com lacunas): `estabilidade_tendencia` =
percentual de anos da janela de 5 anos do CAGR cuja variação concorda com o CAGR. Exigiria coluna
nova em `gold.indicadores_municipio` e atualização do spec §3.3/§5.2. Não entra na v1.

## 9. Novas regras de Data Quality (propostas)

Em `sql/gold/03_testes_qualidade.sql` e no contrato de `src/quality/validar.py`
(relatório `output/qualidade.json` / `qualidade-ci.json`):

1. `escore_persistencia` entre 0 e 100 (ou nulo sse `dados_insuficientes`).
2. `classificacao_sinal` dentro do domínio fechado (§4).
3. Consistência: `persistente_*` exige `direcao_longa = direcao_curta`; `reversao_curta` exige
   direções opostas; `pico_transitorio` exige `direcao_longa = 'estavel'`.
4. `cobertura_janela_pct` entre 0 e 100; `dados_insuficientes` sse cobertura < 80.
5. Null ratio das colunas novas ≤ 5% por sinal com histórico suficiente (IPCA pode ter mais nulos
   no início da série — limite por sinal, não global).
6. Soma/contagem: todo sinal de `contexto_macro` tem exatamente uma classificação por data de
   referência (unicidade por sinal + data).

## 10. Riscos e limitações

- **Sensibilidade a limiares:** 5% e 80% são herdados/propustos; devem viver em `parametro_ranking`
  e ser testados com o histórico real antes de fixar (chamada real com volume pequeno, como manda
  o agents.md §5).
- **Atraso da MML:** média de 365 dias reage devagar; a classificação curta captura a reversão, mas
  o escore pode levar semanas para cair — documentar no dashboard.
- **IPCA mensal:** 12 pontos é o mínimo para o escore; no início da série (2020) a janela longa
  pode estar incompleta → `dados_insuficientes` correto, não erro.
- **Não é previsão:** o escore descreve o passado; qualquer leitura de futuro é do diretor.

## 11. Checklist de aprovação (antes de qualquer código)

- [ ] Squad aprova escopo v1 (só macro, sem mudar semáforo nem pesos).
- [ ] `prd.md` §5 atualizado (colunas informativas; sem nova pergunta de negócio — responde P6/P7).
- [ ] `spec.md` §3.3 e §5.1 atualizados com DDL e regras **no mesmo commit** do código.
- [ ] Limiares validados contra o histórico real (teste com volume pequeno).
- [ ] Testes de qualidade §9 adicionados junto com a implementação.
- [ ] Registro em `prompts/` e `README.md` atualizado na conclusão da etapa.
