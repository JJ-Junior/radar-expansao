# prompts/ — Registro do processo com IA

Esta pasta registra os principais pedidos feitos ao assistente de IA em cada etapa do projeto: o que foi pedido, o que a IA entregou
e o que o squad precisou revisar ou corrigir. O objetivo é mostrar um processo auditável, não guardar conversas inteiras.

## Organização

```
prompts/
├── README.md                      (este arquivo: modelo + índice)
├── etapa-1-planejamento/
├── etapa-2-exploracao-apis/
├── etapa-3-bronze/
├── etapa-4-silver/
├── etapa-5-gold/
├── etapa-6-n8n/
├── etapa-7-streamlit/
├── etapa-8-github-readme/
├── extra-revisao-spec/            (revisão independente do spec + persistência × transitório)
└── extra-site-de-apoio/           (site estático; fica fora do repositório de entrega)
```

Cada registro é um arquivo `NN-assunto-curto.md` dentro da pasta da etapa (ex.: `etapa-3-bronze/02-lotes-ibge.md`).

> **Caminhos citados nos registros** refletem a estrutura do repositório **na data de cada registro**. Na versão de
> entrega (20/12/2026), o SQL das camadas passou de `sql/` para `src/transformacao/sql/`, a cópia de contingência do
> dashboard de `site/dados/` para `src/app/dados_snapshot/`, o contrato de qualidade para `src/transformacao/qualidade.py`
> e o disparador do n8n de `infra/radar-etl/` para `n8n/disparador/` (estrutura final no `README.md`, seção 7).

## Modelo de registro

Copie o bloco abaixo para um novo arquivo e preencha.

```markdown
# <Etapa> · <Assunto>

- **Data:** dd/mm/aaaa
- **Responsável:** <membro do squad>
- **Arquivos afetados:** <caminhos>

## Objetivo
O que se queria obter com o pedido, em uma ou duas frases.

## Contexto fornecido
Quais documentos e informações a IA recebeu (ex.: prd.md, spec.md seção X, resposta de exemplo da API).

## Entrada (prompt)
O pedido, escrito de forma estruturada: tarefa, restrições, formato de saída.
Sem credenciais, sem dados pessoais.

## Saída esperada
Como seria uma boa resposta (critério de aceite).

## O que a IA entregou
Resumo do que veio: arquivos, decisões, trechos relevantes.

## O que foi ajustado
O que o squad revisou, corrigiu ou rejeitou — e por quê. Esta é a parte mais importante.

## Lições
O que muda no próximo pedido (e, se for regra, o que entrou no agents.md).
```

## Índice

| Etapa | Registro | Assunto |
|---|---|---|
| 1 | [01-rascunho-prd.md](etapa-1-planejamento/01-rascunho-prd.md) | Rascunho do prd.md para a rede de academias |
| 1 | [02-validacao-cnae-academias.md](etapa-1-planejamento/02-validacao-cnae-academias.md) | Validação do código CNAE 93.13-1 na API do IBGE |
| 1 | [03-infraestrutura-e-cenarios-de-ingestao.md](etapa-1-planejamento/03-infraestrutura-e-cenarios-de-ingestao.md) | Supabase e n8n autohospedados, acesso à gold e cenários de ingestão |
| 1 | [04-ajustes-prd-v03.md](etapa-1-planejamento/04-ajustes-prd-v03.md) | Ajustes nas regras do ranking (prd v0.3) |
| 2 | [01-exploracao-ibge-bcb.md](etapa-2-exploracao-apis/01-exploracao-ibge-bcb.md) | Exploração das APIs: períodos reais, limite do IBGE, armadilhas do BCB e estratégia de lotes |
| 3 | [01-ingestao-python.md](etapa-3-bronze/01-ingestao-python.md) | Camada bronze e ingestão em Python (cenário A) |
| 4 | [01-modelo-estrela.md](etapa-4-silver/01-modelo-estrela.md) | Camada silver: modelo estrela, transformação única e testes de qualidade |
| 5 | [01-ranking-e-semaforo.md](etapa-5-gold/01-ranking-e-semaforo.md) | Camada gold: ranking, recomendação das 5 unidades e semáforo |
| 5 | [02-trava-renda-minima.md](etapa-5-gold/02-trava-renda-minima.md) | Trava de renda mínima nas unidades recomendadas |
| 5 | [03-simulador-de-regiao.md](etapa-5-gold/03-simulador-de-regiao.md) | Coordenadas e estimativas para o simulador de região (P9) |
| 5 | [04-semaforo-janela-movel.md](etapa-5-gold/04-semaforo-janela-movel.md) | Semáforo com janela móvel e alerta de curto prazo no câmbio |
| 6 | [01-cenarios-a-e-b.md](etapa-6-n8n/01-cenarios-a-e-b.md) | Workflows do n8n: cenário A (dispara o Python) e cenário B (ingestão no n8n) |
| 7 | [01-dashboard.md](etapa-7-streamlit/01-dashboard.md) | Dashboard Streamlit lendo a camada gold, com cópia de contingência |
| 7 | [02-simulador-e-dolar.md](etapa-7-streamlit/02-simulador-e-dolar.md) | Simulador de região, simulador de pesos, dólar do mês parcial e semáforo de hoje |
| extra | [01-site-estatico.md](extra-site-de-apoio/01-site-estatico.md) | Site de apoio estático (extra; fora do repositório de entrega) |
| extra | [01-revisao-do-spec-e-proposta.md](extra-revisao-spec/01-revisao-do-spec-e-proposta.md) | Revisão do spec por revisores de contexto limpo e proposta persistência × transitório |
| extra | [02-implementacao-revisao-v015.md](extra-revisao-spec/02-implementacao-revisao-v015.md) | Implementação da revisão v0.15 (T1–T5) + persistência × transitório |
| 8 | [01-profissionalizacao-github.md](etapa-8-github-readme/01-profissionalizacao-github.md) | Profissionalização do GitHub: licença, lint no CI, Makefile/run, badges e dicionário de dados |
| 8 | [02-consolidacao-da-entrega.md](etapa-8-github-readme/02-consolidacao-da-entrega.md) | Consolidação da entrega: estrutura do enunciado, auditoria contra as 6 dimensões e README final |
